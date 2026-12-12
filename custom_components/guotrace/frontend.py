"""Serve and best-effort register the bundled GuoTrace dashboard card."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.dashboard import (
    DashboardsCollection,
    LovelaceStorage,
)
from homeassistant.components.lovelace.const import ConfigNotFound
from homeassistant.core import HomeAssistant

from .const import (
    CARD_URL,
    DASHBOARD_TITLE,
    DASHBOARD_URL_PATH,
    STATIC_URL,
)

_LOGGER = logging.getLogger(__name__)


async def async_register_frontend(hass: HomeAssistant) -> None:
    """Expose card assets and add a storage-mode Lovelace resource when possible."""

    frontend_path = Path(__file__).parent / "frontend"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(STATIC_URL, str(frontend_path), False)]
    )
    await _async_register_resource(hass)
    await _async_register_dashboard(hass)


async def _async_register_resource(hass: HomeAssistant) -> None:
    """Use feature detection because Lovelace YAML mode has no storage collection."""

    try:
        lovelace_data: Any = hass.data.get("lovelace")
        resources: Any = getattr(lovelace_data, "resources", None)
        if resources is None and isinstance(lovelace_data, dict):
            resources = lovelace_data.get("resources")
        if resources is None:
            return
        load = getattr(resources, "async_load", None)
        if load is not None:
            await load()
        items_method = getattr(resources, "async_items", None)
        items = items_method() if items_method is not None else []
        card_path = CARD_URL.split("?", 1)[0]
        existing = next(
            (
                item
                for item in items
                if str(item.get("url", "")).split("?", 1)[0] == card_path
            ),
            None,
        )
        if existing is not None:
            if str(existing.get("url", "")) != CARD_URL:
                update = getattr(resources, "async_update_item", None)
                if update is not None and existing.get("id"):
                    await update(existing["id"], {"url": CARD_URL})
            return
        create = getattr(resources, "async_create_item", None)
        if create is not None:
            await create({"res_type": "module", "url": CARD_URL})
    except Exception as err:  # manual registration remains a documented fallback
        _LOGGER.debug("Could not auto-register GuoTrace Lovelace resource: %s", err)


async def _async_register_dashboard(hass: HomeAssistant) -> None:
    """Create a dedicated storage dashboard without modifying existing dashboards."""

    try:
        lovelace_data: Any = hass.data.get(LOVELACE_DATA)
        dashboards: Any = getattr(lovelace_data, "dashboards", None)
        if not isinstance(dashboards, dict):
            return

        dashboard_config = dashboards.get(DASHBOARD_URL_PATH)
        item: dict[str, Any] | None = None
        if dashboard_config is None:
            collection = DashboardsCollection(hass)
            await collection.async_load()
            item = next(
                (
                    candidate
                    for candidate in collection.async_items()
                    if candidate.get("url_path") == DASHBOARD_URL_PATH
                ),
                None,
            )
            if item is None:
                item = await collection.async_create_item(
                    {
                        "title": DASHBOARD_TITLE,
                        "icon": "mdi:package-variant-closed",
                        "show_in_sidebar": True,
                        "require_admin": False,
                        "url_path": DASHBOARD_URL_PATH,
                    }
                )
            dashboard_config = LovelaceStorage(hass, item)
            dashboards[DASHBOARD_URL_PATH] = dashboard_config
            try:
                frontend.async_register_built_in_panel(
                    hass,
                    "lovelace",
                    frontend_url_path=DASHBOARD_URL_PATH,
                    require_admin=False,
                    config={"mode": "storage"},
                    sidebar_title=DASHBOARD_TITLE,
                    sidebar_icon="mdi:package-variant-closed",
                )
            except ValueError:
                # The panel can already exist when another collection instance loaded it.
                pass

        try:
            config = await dashboard_config.async_load(False)
        except ConfigNotFound:
            config = {"views": []}

        views = list(config.get("views", []))
        has_card = False
        changed = False
        for view in views:
            if not isinstance(view, dict):
                continue
            cards = [card for card in view.get("cards", []) if isinstance(card, dict)]
            guotrace_cards = [
                card for card in cards if card.get("type") == "custom:guotrace-card"
            ]
            if not guotrace_cards:
                continue
            has_card = True
            if len(cards) == 1 and view.get("path") == "packages" and not view.get("panel"):
                view["panel"] = True
                changed = True
            defaults = {
                "layout": "auto",
                "columns": 0,
                "min_item_width": 320,
                "max_item_width": 680,
                "content_max_width": 1800,
                "title_lines": 2,
                "event_lines": 3,
                "status_filter_style": "wrap",
            }
            for card in guotrace_cards:
                for key, value in defaults.items():
                    if key not in card:
                        card[key] = value
                        changed = True
        if has_card and changed:
            await dashboard_config.async_save({**config, "views": views})
        if has_card:
            return

        views.append(
            {
                "title": "包裹",
                "path": "packages",
                "icon": "mdi:package-variant-closed",
                "badges": [],
                "cards": [
                    {
                        "type": "custom:guotrace-card",
                        "title": "我家的包裹",
                        "group_by": "status",
                        "sort_by": "updated",
                        "max_items": 0,
                        "completed_days": 0,
                        "layout": "auto",
                        "columns": 0,
                        "min_item_width": 320,
                        "max_item_width": 680,
                        "content_max_width": 1800,
                        "title_lines": 2,
                        "event_lines": 3,
                        "status_filter_style": "wrap",
                        "show_images": True,
                        "show_timeline": True,
                        "show_account": True,
                    }
                ],
                "panel": True,
            }
        )
        await dashboard_config.async_save({**config, "views": views})
    except Exception as err:  # defensive across HA releases
        _LOGGER.warning("Could not create the GuoTrace dashboard: %s", err)
