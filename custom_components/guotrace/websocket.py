"""Authenticated WebSocket API for rich parcel data used by the card."""

from __future__ import annotations

import asyncio
import re
from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant

from .const import DATA_COORDINATORS, DOMAIN, PROVIDERS, WS_TYPE_PACKAGES
from .coordinator import GuoTraceCoordinator
from .models import count_statuses


def _completeness(package: dict[str, Any]) -> tuple[int, int, int]:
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
        if _completeness(source) > _completeness(target):
            preserved_links = target["linked_accounts"]
            preserved_names = target["linked_account_names"]
            replacement = dict(source)
            for field in ("image_url", "carrier", "carrier_code", "signed_time"):
                if not replacement.get(field) and target.get(field):
                    replacement[field] = target[field]
            replacement["linked_accounts"] = preserved_links
            replacement["linked_account_names"] = preserved_names
            merged[key] = target = replacement
        else:
            for field, value in source.items():
                if not target.get(field) and value:
                    target[field] = value
    return list(merged.values())


@websocket_api.websocket_command(
    {
        vol.Required("type"): WS_TYPE_PACKAGES,
        vol.Optional("entry_ids"): [str],
        vol.Optional("statuses"): [str],
        vol.Optional("refresh", default=False): bool,
        vol.Optional("refresh_entry_id"): str,
        vol.Optional("summary_only", default=False): bool,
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
    summary_only = msg.get("summary_only", False)
    account_rows: list[dict[str, Any]] = []
    package_rows: list[dict[str, Any]] = []
    revision_parts: list[str] = []
    for entry_id in sorted(requested):
        coordinator = coordinators.get(entry_id)
        if coordinator is None or coordinator.data is None:
            continue
        snapshot = coordinator.data
        result = refresh_results.get(entry_id, 0)
        stale = not coordinator.last_update_success or isinstance(result, BaseException)
        warning = snapshot.warning
        if stale:
            warning = "同步失败，保留上次结果。请在设备与服务中检查账号。"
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
                }
                for parcel in snapshot.parcels
            )
            continue
        account_rows.append(
            {
                **health,
                "entry_id": entry_id,
                "account_id": snapshot.account_id,
                "account_name": snapshot.account_name,
                "platform": snapshot.platform,
                "platform_name": PROVIDERS.get(snapshot.platform, {}).get(
                    "name", snapshot.platform
                ),
                "updated_at": snapshot.updated_at,
                "warning": warning,
                "counts": snapshot.counts,
                "order_summary": snapshot.order_summary,
                "untracked_orders": snapshot.untracked_orders,
            }
        )
        revision_parts.append(f"{entry_id}:{snapshot.revision}")
        for parcel in snapshot.parcels:
            row = parcel.as_dict(include_sensitive=True)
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
                "attention": len(requested)
                - len(account_rows)
                + sum(
                    bool(row["stale"] or row["partial"] or row["warning"]) for row in account_rows
                ),
                "retry_after": max((row["retry_after"] for row in account_rows), default=0),
            },
        )
        return
    connection.send_result(
        msg["id"],
        {
            "revision": "|".join(revision_parts),
            "accounts": account_rows,
            "counts": count_statuses(package_rows),
            "packages": package_rows,
        },
    )


def async_register_websocket(hass: HomeAssistant) -> None:
    """Register the command exactly once per Home Assistant process."""

    websocket_api.async_register_command(hass, websocket_packages)
