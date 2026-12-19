"""Authenticated WebSocket API for rich parcel data used by the card."""

from __future__ import annotations

import asyncio
import re
from time import time
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .const import DATA_COORDINATORS, DATA_COURIER, DOMAIN, PROVIDERS, VERSION, WS_TYPE_PACKAGES, WS_TYPE_TIMELINE
from .api import ROUTE_FIELDS, cookie_identity, parse_cookie_header
from .coordinator import GuoTraceCoordinator
from .courier import CARRIERS, SERVICES
from .follows import DATA_FOLLOWS, EVENT_FOLLOWS, can_follow
from .login_history import DATA_LOGIN_HISTORY
from .organizer import DATA_ORGANIZER, projected
from .models import ParcelStatus, PROBLEM_STATUSES, _parse_event_time, count_statuses, mask_tracking_number
from .notes import DATA_NOTES, NOTE_LIMIT, NOTE_MODES
from .visibility import DATA_VISIBILITY, EVENT_VISIBILITY, shipment_key, sync_hidden_links
from .visibility import hidden_orders as _hidden_orders


def _completeness(package: dict[str, Any]) -> tuple[int, bool, int, int]:
    status_weight = {
        "picked_up": 9,
        "delivered": 8,
        "returned": 8,
        "cancelled": 8,
        "exception": 7,
        "ready_for_pickup": 6,
        "out_for_delivery": 5,
        "in_transit": 4,
        "pending_shipment": 3,
        "unknown": 0,
    }.get(str(package.get("canonical_status")), 0)
    return (
        status_weight,
        package.get("canonical_status") == "ready_for_pickup" and bool(package.get("pickup_code")),
        len(package.get("timeline") or []),
        sum(
            bool(package.get(key))
            for key in (
                "title",
                "carrier",
                "image_url",
                "latest_event",
                "latest_time",
                "pickup_code",
                "estimated_delivery",
            )
        ),
    )


def _prefer_row(incoming: dict[str, Any], previous: dict[str, Any]) -> bool:
    # A dated station scan can follow an earlier carrier signature. Do not
    # override a real collection, or compare timestamps from order creation.
    if {incoming.get("canonical_status"), previous.get("canonical_status")} == {"ready_for_pickup", "delivered"}:
        def time(row):
            return _parse_event_time(str(row.get("latest_time") or row.get("signed_time") or ""))
        new, old = time(incoming), time(previous)
        if new and old and new != old:
            return new > old
    return _completeness(incoming) > _completeness(previous)


def _deduplicate(packages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Deduplicate cross-account copies while retaining every linked account."""

    merged: dict[str, dict[str, Any]] = {}
    for source in packages:
        tracking = re.sub(r"[^A-Z0-9]", "", str(source.get("tracking_number") or "").upper())
        key = tracking or str(source.get("parcel_id"))
        entry_id = source.pop("_entry_id", "")
        source["entry_id"] = entry_id
        link = {
            "entry_id": entry_id,
            "account_id": source.get("account_id", ""),
            "account_name": source.get("account_name", ""),
            "platform": source.get("source", ""),
            **source.pop("_follow", {}),
        }
        if key not in merged:
            target = dict(source)
            target["linked_accounts"] = [link]
            target["linked_account_names"] = [link["account_name"]]
            merged[key] = target
            continue
        target = merged[key]
        if link not in target["linked_accounts"]:
            target["linked_accounts"].append(link)
        if link["account_name"] and link["account_name"] not in target["linked_account_names"]:
            target["linked_account_names"].append(link["account_name"])
        if _prefer_row(source, target):
            preserved_links = target["linked_accounts"]
            preserved_names = target["linked_account_names"]
            replacement = dict(source)
            # A stronger status can come from a provider without a map.
            for field in ("image_url", "carrier", "carrier_code", "signed_time", "order_time", *ROUTE_FIELDS):
                if not replacement.get(field) and target.get(field):
                    replacement[field] = target[field]
            replacement["linked_accounts"] = preserved_links
            replacement["linked_account_names"] = preserved_names
            merged[key] = target = replacement
        else:
            for field, value in source.items():
                if field not in {"pickup_code", "pickup_station", "pickup_source", "manual_collection_at"} and not target.get(field) and value:
                    target[field] = value
    return list(merged.values())


_LOGIN_HELP = {
    "token_refresh": "临时令牌更新未完成，请等待下次自动同步。无需立即更换登录信息。",
    "auth": "登录已失效，请在原账号重新认证。",
    "verify": "平台要求安全验证，请先在官方应用或网页完成验证。",
    "network": "连接失败，稍后重试。暂时不需要更换登录。",
    "limited": "平台暂时限流，请等待下次自动同步。",
}


def _login_status(entry_id, entry, domain):
    """Return only fixed categories, times and flags. Never return credentials."""
    status, checked = domain.get("login_health", {}).get(entry_id, ("unknown", ""))
    info = {"state": status, "checked": checked, "version": VERSION}
    if entry.data.get("platform", "cainiao") in ("cainiao", "taobao"):
        stamp = entry.data.get("cainiao_last_rotation")
        if isinstance(stamp, str) and (when := _parse_event_time(stamp)):
            info["cainiao_last_rotation"] = when.isoformat()
    if entry.data.get("platform") == "jd":
        values = parse_cookie_header(entry.data.get("cookie") or "")
        info.update(kind="mobile" if values.get("pt_key") and values.get("pt_pin") else "desktop",
                    standby=bool(entry.data.get("jd_backup_cookie")))
        for key in ("jd_last_rotation", "jd_last_switch"):
            stamp = entry.data.get(key)
            if isinstance(stamp, str) and (when := _parse_event_time(stamp)):
                info[key] = when.isoformat()
    return info


def _attach_logins(hass, rows, restrict, revision_parts):
    """Add admin recovery hints, including entries HA unloaded before the first sync."""
    manager = getattr(hass, "config_entries", None)
    if manager is None:
        return
    entries = getattr(manager, "async_entries", None)
    progress = getattr(getattr(manager, "flow", None), "async_progress_by_handler", None)
    pending = set()
    for flow in progress(DOMAIN) if progress else ():
        context = flow.get("context") or {}
        key = context.get("entry_id")
        if context.get("source") == "reauth" and key and (not restrict or key in restrict):
            pending.add(key)
    by_id = {
        entry.entry_id: entry for entry in (entries(DOMAIN) if entries else ())
        if not restrict or entry.entry_id in restrict
    }
    # Some registries omit failed entries from their loaded-account list.
    lookup = getattr(manager, "async_get_entry", None)
    if lookup:
        for key in sorted(pending - by_id.keys()):
            entry = lookup(key)
            if entry is not None and entry.domain == DOMAIN:
                by_id[key] = entry

    accounts = {row["entry_id"]: row for row in rows}
    for key, entry in by_id.items():
        if getattr(entry, "disabled_by", None):
            continue
        platform = entry.data.get("platform", "cainiao")
        if platform not in PROVIDERS:
            continue
        info = _login_status(key, entry, hass.data[DOMAIN])
        history = hass.data[DOMAIN].get(DATA_LOGIN_HISTORY)
        if history is not None and (recent := history.summary(key)):
            info["history"] = recent
            revision_parts.append(f"{key}:login:{info.get('checked', '')}:{sum(recent['totals'].values())}")
        row = accounts.get(key)
        if row is None:
            options = getattr(entry, "options", {}) or {}
            row = {
                "entry_id": key, "account_name": options.get("account_name") or entry.title,
                "platform": platform, "platform_name": PROVIDERS[platform]["name"],
                "stale": True, "unavailable": True, "warning": "等待首次成功同步，请检查账号状态。",
                "counts": count_statuses([]), "untracked_orders": [], "retry_after": 0,
            }
            rows.append(row)
        if key in pending:
            revision_parts.append(f"{key}:reauth")
            row["stale"] = True
            if info["state"] != "verify":
                info["state"] = "auth"
        coordinator = hass.data[DOMAIN].get(DATA_COORDINATORS, {}).get(key)
        pause = getattr(coordinator, "extra_pause", "")
        if platform in ("cainiao", "taobao") and pause in ("verify", "limited"):
            info["extra_pause"] = pause
            revision_parts.append(f"{key}:pause:{pause}")
        order_state = getattr(getattr(coordinator, "data", None), "jd_order_state", None)
        if platform == "jd" and getattr(entry, "options", {}).get("jd_browser_profile"):
            profile = getattr(getattr(coordinator, "client", None), "profile_state", "off")
            info["browser_profile"] = profile if profile in ("active", "unavailable") else "off"
        if platform == "jd" and entry.data.get("jd_hk_cookie"):
            info["hk_list"] = True
            if entry.data.get("jd_details_only") is True:
                info["details_only"] = True
        if platform == "jd" and order_state in (
            "international_redirect", "list_incomplete", "renderer_unavailable", "page_unreadable", "mobile_no_waybill",
            "no_waybill", "orders", "empty", "partial", "verification", "hk_incomplete", "hk_detail_redirect", "hk_no_waybill",
        ):
            info["order_state"] = order_state
        source = getattr(getattr(coordinator, "data", None), "jd_read_source", None)
        if platform == "jd" and source in ("desktop", "mobile", "desktop_backup", "mobile_backup", "hk_desktop"):
            info["read_source"] = source
        paused = entry.data.get("jd_paused") if platform == "jd" else None
        if paused in ("verify", "auth"):
            info["state"] = paused
        elif platform == "jd" and (entry.data.get("jd_retry_after") or 0) > time() and key not in pending:
            info["state"] = "limited"
        page_reason = entry.data.get("jd_pause_page") if paused == "auth" and info.get("hk_list") else None
        if page_reason in ("hk_list_login", "hk_detail_login"):
            info["order_state"] = page_reason
        row["login"] = info
        state = info["state"]
        if state in _LOGIN_HELP:
            row["warning"] = (
                "京东已暂停同步。请先在官网确认账号恢复，再在原条目重新认证，请勿反复登录。"
                if paused in ("verify", "auth") else _LOGIN_HELP[state]
            )
            row["reauth"] = state in ("auth", "verify")
            if state == "auth" and platform == "pdd":
                row["warning"] = "拼多多登录未获接受。请先确认本人订单可见，再在原账号重新认证。"
            if state == "auth" and platform == "cainiao" and entry.data.get("account_id"):
                cookie = entry.data.get("cookie") or ""
                fields = parse_cookie_header(cookie)
                if fields and not fields.get("unb") and cookie_identity(cookie)[0] != entry.data["account_id"]:
                    row["warning"] = (
                        "菜鸟登录失效，现有信息也无法核对原账号。请切换到对应的淘宝账号，"
                        "在原条目重新认证，使用本人物流页含 unb 的完整 Cookie。"
                    )
            if page_reason == "hk_list_login":
                row["warning"] = "香港站列表仍停在登录页，尚未读取国内详情。同步已暂停。官网正常时请勿反复登录，可在「我的运单」补录。"
            elif page_reason == "hk_detail_login":
                row["warning"] = "香港站列表已识别订单，国内详情仍要求登录。同步已暂停，请在官网核对详情。"


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_PACKAGES,
        vol.Optional("entry_ids"): [str],
        vol.Optional("account_scope"): vol.In(["direct", "linked", "uncertain"]),
        vol.Optional("statuses"): [str],
        vol.Optional("refresh", default=False): bool,
        vol.Optional("refresh_entry_id"): str,
        vol.Optional("summary_only", default=False): bool,
        vol.Optional("include_notes", default=False): bool,
    }
)
@websocket_api.async_response
async def websocket_packages(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return full current data without writing large attributes to Recorder."""

    coordinators: dict[str, GuoTraceCoordinator] = hass.data.get(DOMAIN, {}).get(
        DATA_COORDINATORS, {}
    )
    requested = set(msg.get("entry_ids") or coordinators)
    refresh_results: dict[str, int | BaseException] = {}
    if msg.get("refresh"):
        selected = msg.get("refresh_entry_id")
        targets = sorted(
            key for key in requested if key in coordinators and (not selected or key == selected)
        )
        results = await asyncio.gather(
            *(coordinators[key].async_refresh_from_card() for key in targets),
            return_exceptions=True,
        )
        refresh_results = dict(zip(targets, results, strict=True))
    statuses = set(msg.get("statuses") or [])
    notes = None
    if msg.get("include_notes") and not msg.get("summary_only"):
        notes = hass.data.get(DOMAIN, {}).get(DATA_NOTES)
    visibility = hass.data.get(DOMAIN, {}).get(DATA_VISIBILITY)
    hidden = visibility.hidden if visibility else frozenset()
    manage = bool(visibility and connection.user.is_admin and not msg.get("summary_only"))
    follows = hass.data[DOMAIN].get(DATA_FOLLOWS) if manage else None
    hidden_items = {}
    hidden_orders = _hidden_orders(coordinators, hidden)
    shipped = {
        parcel.order_key
        for entry_id, coordinator in coordinators.items()
        if entry_id in requested and coordinator.data
        for parcel in coordinator.data.parcels
        if parcel.order_key
    }
    pending_seen: set[str] = set()
    seen_orders: set[str] = set()
    summary_only = msg.get("summary_only", False)
    account_rows: list[dict[str, Any]] = []
    package_rows: list[dict[str, Any]] = []
    revision_parts: list[str] = []
    scope_counts: dict[str, int] = {}
    scope_orders: dict[str, int] = {}
    scope = msg.get("account_scope", "direct")
    for entry_id in sorted(requested):
        coordinator = coordinators.get(entry_id)
        if coordinator is None or coordinator.data is None:
            continue
        snapshot = projected(coordinator.data, hass.data[DOMAIN].get(DATA_ORGANIZER))
        scoped = len(requested) == 1 and (
            any(p.account_scope for p in snapshot.parcels)
            or any(order.get("account_scope") for order in snapshot.untracked_orders)
        )
        if scoped:
            scope_counts = dict.fromkeys(("direct", "linked", "uncertain"), 0)
            scope_orders = scope_counts.copy()
        result = refresh_results.get(entry_id, 0)
        stale = snapshot.stale or not coordinator.last_update_success or isinstance(result, BaseException)
        warning = snapshot.warning
        if stale and not snapshot.stale:
            warning = "同步失败，保留上次结果。请在设备与服务中检查账号。"
        visible = []
        for parcel in snapshot.parcels:
            category = parcel.account_scope or "direct"
            key = shipment_key(parcel)
            key = hidden_orders.get(key, key)
            if key in hidden:
                if manage and (not scoped or category == scope):
                    hidden_items.setdefault(
                        key,
                        {
                            "visibility_id": key,
                            "source": snapshot.platform,
                            "masked_tracking_number": mask_tracking_number(parcel.tracking_number),
                        },
                    )
                continue
            if scoped:
                scope_counts[category] += 1
                if category != scope:
                    continue
            visible.append(parcel)
        orders = []
        for order in snapshot.untracked_orders:
            category = order.get("account_scope") or "direct"
            order_key = order.get("order_key")
            if not order_key:
                if not summary_only:
                    orders.append(order)
                continue
            if order_key in shipped or order_key in seen_orders:
                continue
            if order_key in hidden:
                if manage and (not scoped or category == scope):
                    hidden_items.setdefault(order_key, {
                        "visibility_id": order_key,
                        "source": order.get("source", snapshot.platform),
                        "masked_tracking_number": (
                            ("订单 " if order.get("kind") == "order" else "待发货订单 ")
                            + order.get("date", "")[:10]
                        ).strip(),
                    })
                continue
            if scoped:
                scope_orders[category] += 1
                if category != scope:
                    continue
            seen_orders.add(order_key)
            if order.get("kind", "pending_shipment") == "pending_shipment":
                pending_seen.add(order_key)
            if not summary_only:
                info = {k: v for k, v in order.items() if k != "order_key"}
                if manage:
                    info["visibility_id"] = order_key
                orders.append(info)
        health = {
            "partial": snapshot.partial,
            "stale": stale,
            "retry_after": result if isinstance(result, int) else 0,
        }
        if summary_only:
            # Status priority determines the winning state for duplicate waybills.
            # Avoid building timelines, account labels and order data for counters.
            account_rows.append({**health, "warning": bool(warning)})
            package_rows.extend(
                {
                    "tracking_number": parcel.tracking_number,
                    "parcel_id": parcel.parcel_id,
                    "canonical_status": parcel.canonical_status.value,
                    "latest_time": parcel.latest_time,
                    "signed_time": parcel.signed_time,
                    **({"manual_collection_at": parcel.manual_collection_at} if parcel.manual_collection_at else {}),
                }
                for parcel in visible
            )
            continue
        if snapshot.platform == "pdd" and not stale:
            if snapshot.pdd_recent_state in ("success", "partial", "station_only"):
                health["pdd_recent_state"] = snapshot.pdd_recent_state
            if snapshot.pdd_history_state in ("running", "complete", "retry", "unsupported", "verify", "skipped"):
                health["pdd_history_state"] = snapshot.pdd_history_state
        account_rows.append(
            {
                **health,
                "entry_id": entry_id,
                **({"follow_all": follows.enabled(entry_id)} if follows else {}),
                "account_id": snapshot.account_id,
                "account_name": snapshot.account_name,
                "platform": snapshot.platform,
                "platform_name": PROVIDERS.get(snapshot.platform, {}).get(
                    "name", snapshot.platform
                ),
                "updated_at": snapshot.updated_at,
                "warning": warning,
                "counts": count_statuses(visible),
                **({"sync_log": list(getattr(coordinator, "sync_log", []))} if manage else {}),
                "order_summary": (
                    {**snapshot.order_summary, "without_tracking": len(orders),
                     **({"pending": sum(o.get("kind") == "pending_shipment" for o in orders)}
                        if "pending" in snapshot.order_summary else {})}
                    if snapshot.untracked_orders else snapshot.order_summary
                ),
                "untracked_orders": orders,
            }
        )
        revision_parts.append(f"{entry_id}:{snapshot.revision}")
        for parcel in visible:
            row = parcel.as_dict(include_sensitive=True)
            if notes:
                row.update(notes.fields(connection.user.id, parcel))
            courier = hass.data[DOMAIN].get(DATA_COURIER)
            if courier and courier.service != "off" and not row["timeline"]:
                extra = courier.cached(parcel)
                if extra and extra.get("timeline"):
                    row["timeline"] = extra["timeline"]
                    row["timeline_source"] = extra["timeline_source"]
                    row["carrier"] = row["carrier"] or extra["carrier"]
            if manage:
                row["visibility_id"] = shipment_key(parcel)
            if follows and can_follow(parcel):
                row["_follow"] = follows.fields(entry_id, parcel.parcel_id)
            row["_entry_id"] = entry_id
            package_rows.append(row)
    package_rows = _deduplicate(package_rows)
    if statuses:
        package_rows = [
            package for package in package_rows if package.get("canonical_status") in statuses
        ]
    if summary_only:
        # Keep the same shipment deduplication as the full card. Never include
        # account identifiers, provider messages or individual shipment fields.
        connection.send_result(
            msg["id"],
            {
                "summary_only": True,
                "counts": count_statuses(package_rows),
                "account_count": len(account_rows),
                "pending_orders": len(pending_seen),
                "attention": len(requested)
                - len(account_rows)
                + sum(
                    bool(row["stale"] or row["partial"] or row["warning"]) for row in account_rows
                ),
                "retry_after": max((row["retry_after"] for row in account_rows), default=0),
            },
        )
        return
    if getattr(getattr(connection, "user", None), "is_admin", False):
        _attach_logins(hass, account_rows, set(msg.get("entry_ids") or []), revision_parts)
    connection.send_result(
        msg["id"],
        {
            "revision": "|".join(revision_parts),
            "accounts": account_rows,
            "counts": count_statuses(package_rows),
            "packages": package_rows,
            **({"scope_counts": scope_counts, "scope_orders": scope_orders} if scope_counts else {}),
            **({"hidden_items": list(hidden_items.values())} if manage else {}),
            **({"organizer": True} if DATA_ORGANIZER in hass.data[DOMAIN] else {}),
            **({"station_aliases": hass.data[DOMAIN][DATA_ORGANIZER].personal(connection.user.id)["aliases"]}
               if not summary_only and DATA_ORGANIZER in hass.data[DOMAIN] else {}),
        },
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/set_note",
        vol.Required("entry_id"): str,
        vol.Required("parcel_id"): str,
        vol.Required("note"): vol.All(str, vol.Length(max=NOTE_LIMIT)),
        vol.Required("note_revision"): vol.All(str, vol.Length(max=64)),
        vol.Optional("note_mode"): vol.In(NOTE_MODES),
    }
)
@websocket_api.async_response
async def websocket_set_note(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Resolve the parcel and the authenticated HA user exclusively on this server."""
    domain = hass.data[DOMAIN]
    coordinators = domain.get(DATA_COORDINATORS, {})
    coordinator = coordinators.get(msg["entry_id"])
    snapshot = coordinator.data if coordinator else None
    parcels = snapshot.parcels if snapshot else ()
    parcel = next((p for p in parcels if p.parcel_id == msg["parcel_id"]), None)
    visibility = domain.get(DATA_VISIBILITY)
    hidden = visibility.hidden if visibility else frozenset()
    key = shipment_key(parcel) if parcel else None
    if not parcel or key in hidden or key in _hidden_orders(coordinators, hidden):
        connection.send_error(msg["id"], "missing", "包裹已变更，请重新打开列表")
        return
    try:
        fields = await domain[DATA_NOTES].async_set(
            connection.user.id, parcel, msg["note"], msg["note_revision"], msg.get("note_mode")
        )
    except ValueError:
        connection.send_error(msg["id"], "invalid_note", "请检查运单或备注内容")
        return
    except (OSError, HomeAssistantError):
        connection.send_error(msg["id"], "save_failed", "无法保存备注，请检查本地存储")
        return
    if fields is None:
        connection.send_error(msg["id"], "note_conflict", "备注已变更，请重新打开包裹")
        return
    connection.send_result(msg["id"], fields)


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_TIMELINE,
        vol.Required("entry_id"): str,
        vol.Required("parcel_id"): str,
        vol.Optional("provider"): vol.In(list(SERVICES)),
        vol.Optional("carrier_id"): vol.In(list(CARRIERS)),
    }
)
@websocket_api.async_response
async def websocket_timeline(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Resolve opaque parcel IDs locally. Never accept a caller-supplied waybill."""
    coordinators = hass.data.get(DOMAIN, {}).get(DATA_COORDINATORS, {})
    coordinator = coordinators.get(msg["entry_id"])
    result = {"state": "missing"}
    if coordinator is not None:
        visibility = hass.data[DOMAIN].get(DATA_VISIBILITY)
        parcel = (
            next((p for p in coordinator.data.parcels if p.parcel_id == msg["parcel_id"]), None)
            if coordinator.data
            else None
        )
        def is_hidden() -> bool:
            if not visibility or not parcel:
                return False
            key = shipment_key(parcel)
            return key in visibility.hidden or key in _hidden_orders(coordinators, visibility.hidden)

        if parcel and not is_hidden():
            courier = hass.data[DOMAIN].get(DATA_COURIER)
            if msg.get("provider") and not connection.user.is_admin:
                connection.send_error(msg["id"], "unauthorized", "需要管理员权限")
                return
            if courier and courier.service != "off" and not parcel.timeline:
                result = await courier.resolve(parcel, msg.get("provider", ""), msg.get("carrier_id", ""))
                if result.get("state") == "api_offer" and not connection.user.is_admin:
                    result = {"state": "empty"}
            else:
                result = await coordinator.async_timeline(msg["parcel_id"])
        if coordinators.get(msg["entry_id"]) is not coordinator or is_hidden():
            result = {"state": "missing"}
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/visibility",
        vol.Required("action"): vol.In(["hide", "restore", "hide_exceptions"]),
        vol.Required("keys"): vol.All([str], vol.Length(min=1, max=500)),
        vol.Optional("entry_ids"): [str],
    }
)
@websocket_api.async_response
async def websocket_visibility(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change shared dashboard visibility without modifying provider or sensor data."""
    if not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "需要管理员权限")
        return
    domain = hass.data[DOMAIN]
    visibility = domain[DATA_VISIBILITY]
    coordinators = domain[DATA_COORDINATORS]
    keys = set(msg["keys"])
    valid = set()
    linked = _hidden_orders(coordinators, visibility.hidden)
    for entry_id in set(msg.get("entry_ids") or coordinators):
        coordinator = coordinators.get(entry_id)
        if not coordinator or not coordinator.data:
            continue
        if msg["action"] != "hide_exceptions":
            valid.update(
                order["order_key"] for order in coordinator.data.untracked_orders
                if order.get("order_key")
            )
        for parcel in coordinator.data.parcels:
            if (
                msg["action"] == "hide_exceptions"
                and parcel.canonical_status not in PROBLEM_STATUSES
            ):
                continue
            key = shipment_key(parcel)
            valid.add(linked.get(key, key) if msg["action"] == "restore" else key)
    if not keys or not keys <= valid:
        connection.send_error(msg["id"], "changed", "包裹已变更，请刷新列表后重试")
        return
    changed = await visibility.async_change(keys, msg["action"] != "restore")
    connection.send_result(msg["id"], {"changed": changed})
    if changed:
        sync_hidden_links(hass, explicit=True)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/follow",
        vol.Required("entry_id"): str,
        vol.Required("scope"): vol.In(("account", "parcel")),
        vol.Optional("parcel_id"): vol.Match(r"^[a-f0-9]{24}$"),
        vol.Required("action"): vol.In(("follow", "unfollow", "reset")),
    }
)
@websocket_api.async_response
async def websocket_follow(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    """Change the shared follow list without triggering a shipment notification."""
    if not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "需要管理员权限")
        return
    domain = hass.data[DOMAIN]
    coordinators = domain[DATA_COORDINATORS]
    entry_id = msg["entry_id"]
    parcel_id = msg.get("parcel_id", "")
    coord = coordinators.get(entry_id)
    if coord is None or not coord.data:
        connection.send_error(msg["id"], "missing", "请刷新账号后重试")
        return
    if msg["scope"] == "parcel":
        parcel = next((p for p in coord.data.parcels if p.parcel_id == parcel_id), None)
        hidden = domain[DATA_VISIBILITY].hidden
        if (not parcel or not can_follow(parcel) or shipment_key(parcel) in hidden
                or shipment_key(parcel) in _hidden_orders(coordinators, hidden)):
            connection.send_error(msg["id"], "missing", "包裹已变更，请刷新列表")
            return
    elif parcel_id or msg["action"] == "reset":
        connection.send_error(msg["id"], "invalid_format", "请确认关注范围")
        return
    follows = domain[DATA_FOLLOWS]
    value = {"follow": True, "unfollow": False, "reset": None}[msg["action"]]
    try:
        changed = await follows.async_change(entry_id, parcel_id, value)
    except (OSError, HomeAssistantError):
        connection.send_error(msg["id"], "save_failed", "无法保存关注设置")
        return
    result = follows.fields(entry_id, parcel_id) if parcel_id else {"follow_all": follows.enabled(entry_id)}
    connection.send_result(msg["id"], result)
    if changed:
        hass.bus.async_fire(EVENT_FOLLOWS)


@websocket_api.websocket_command({
    vol.Required("type"): "guotrace/organizer",
    vol.Required("action"): vol.In(["get", "save", "delete", "done", "undo", "alias", "unalias", "lookup"]),
    vol.Optional("provider"): str, vol.Optional("carrier"): str,
    vol.Optional("revision"): str, vol.Optional("key"): str, vol.Optional("ticket"): str,
    vol.Optional("station"): str, vol.Optional("tracking"): str, vol.Optional("keyword"): str,
    vol.Optional("label"): str,
})
@websocket_api.async_response
async def websocket_organizer(hass, connection, msg):
    """Personal items are requested explicitly and never become HA entity data."""
    desk = hass.data[DOMAIN][DATA_ORGANIZER]
    courier = hass.data[DOMAIN].get(DATA_COURIER)
    if msg["action"] == "lookup":
        if not connection.user.is_admin or not courier or courier.service == "off":
            connection.send_error(msg["id"], "not_allowed", "仅管理员可使用已配置的查询服务")
            return
        user_id = connection.user.id

        def saved_number():
            state = desk.personal(user_id)
            if state["revision"] != msg.get("revision"):
                return None
            return next((x["tracking"] for x in state["items"]
                         if x["key"] == msg.get("key") and not x["done"]), None)

        number = saved_number()
        if not number:
            connection.send_error(msg["id"], "conflict", "运单已变更，请重新打开我的补录")
            return
        reply = await courier.personal_lookup(
            number, msg.get("provider"), msg.get("carrier"), lambda: saved_number() == number
        )
        connection.send_result(msg["id"], reply)
        return
    try:
        if msg["action"] == "get":
            result = desk.personal(connection.user.id)
        else:
            result = await desk.async_change(connection.user.id, msg)
    except ValueError:
        connection.send_error(msg["id"], "invalid_item", "请检查格式、容量或是否重复添加")
        return
    except (HomeAssistantError, OSError):
        connection.send_error(msg["id"], "write_failed", "保存失败，请稍后重试")
        return
    if result is None:
        connection.send_error(msg["id"], "conflict", "其他设备已修改，请重新打开取件工具")
        return
    if connection.user.is_admin and courier and courier.service in SERVICES:
        result["courier"] = {"provider": courier.service, "carriers": {k: v[0] for k, v in CARRIERS.items()}}
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command({
    vol.Required("type"): "guotrace/collection",
    vol.Required("entry_id"): str, vol.Required("parcel_id"): str,
    vol.Required("undo"): bool, vol.Required("expected"): str,
})
@websocket_api.async_response
async def websocket_collection(hass, connection, msg):
    """An admin can correct the household's display, never the source order."""
    if not connection.user.is_admin:
        connection.send_error(msg["id"], "unauthorized", "仅管理员可更改全家的取件状态")
        return
    domain = hass.data[DOMAIN]
    coordinators = domain[DATA_COORDINATORS]
    coord = coordinators.get(msg["entry_id"])
    hidden = domain[DATA_VISIBILITY].hidden
    parcel = next((p for p in coord.data.parcels if p.parcel_id == msg["parcel_id"]), None) if coord and coord.data else None
    if (not parcel or parcel.canonical_status != ParcelStatus.READY_FOR_PICKUP
            or not re.fullmatch(r"[a-zA-Z0-9-]{8,48}", parcel.tracking_number)
            or shipment_key(parcel) in hidden or shipment_key(parcel) in _hidden_orders(coordinators, hidden)):
        connection.send_error(msg["id"], "missing", "当前包裹状态已变化，请刷新")
        return
    try:
        ok = await domain[DATA_ORGANIZER].async_collect(parcel, msg["undo"], msg["expected"])
    except (HomeAssistantError, OSError):
        connection.send_error(msg["id"], "write_failed", "未能确认保存，请刷新")
        return
    if not ok:
        connection.send_error(msg["id"], "conflict", "取件状态已变化，请刷新")
        return
    hass.bus.async_fire(EVENT_VISIBILITY)
    connection.send_result(msg["id"], {"ok": True})


def async_register_websocket(hass: HomeAssistant) -> None:
    """Register the command exactly once per Home Assistant process."""

    websocket_api.async_register_command(hass, websocket_packages)
    websocket_api.async_register_command(hass, websocket_timeline)
    websocket_api.async_register_command(hass, websocket_visibility)
    websocket_api.async_register_command(hass, websocket_set_note)
    websocket_api.async_register_command(hass, websocket_follow)
    websocket_api.async_register_command(hass, websocket_organizer)
    websocket_api.async_register_command(hass, websocket_collection)
