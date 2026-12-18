"""Aggregate diagnostics without provider-supplied text or account identifiers."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed

from .api import (
    CainiaoAuthError,
    CainiaoConnectionError,
    CainiaoRateLimitError,
    CainiaoTokenError,
    CainiaoVerificationRequired,
)
from .const import (
    CONF_DETAIL_LIMIT,
    CONF_INCLUDE_OTHER_SCOPES,
    CONF_PLATFORM,
    DEFAULT_DETAIL_LIMIT,
    DEFAULT_PLATFORM,
    MAX_DETAIL_LIMIT,
    MIN_DETAIL_LIMIT,
    PLATFORM_CAINIAO,
    PLATFORM_PDD,
    PLATFORM_JD,
    PLATFORM_TAOBAO,
    PROVIDERS,
    VERSION,
)


def _error_category(error: BaseException | None) -> str | None:
    """Classify wrapped errors without exposing URLs or provider responses."""
    if error is None:
        return None
    cause = error.__cause__ or error
    if isinstance(cause, CainiaoVerificationRequired):
        return "verification"
    if isinstance(cause, CainiaoTokenError):
        return "token_refresh"
    if isinstance(cause, CainiaoRateLimitError):
        return "rate_limit"
    if isinstance(cause, (CainiaoConnectionError, TimeoutError)):
        return "connection"
    if isinstance(error, ConfigEntryAuthFailed) or isinstance(cause, CainiaoAuthError):
        return "authentication"
    return "other"


async def async_get_config_entry_diagnostics(hass: HomeAssistant, entry: ConfigEntry) -> dict:
    """Report only known settings and counts, even if setup has failed."""
    coordinator = getattr(entry, "runtime_data", None)
    snapshot = getattr(coordinator, "data", None)
    platform = entry.data.get(CONF_PLATFORM, DEFAULT_PLATFORM)
    limit = entry.options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT)
    include = entry.options.get(CONF_INCLUDE_OTHER_SCOPES) is True
    return {
        "integration_version": VERSION,
        "entry": {
            "version": entry.version,
            "platform": platform if platform in PROVIDERS else "unknown",
            **({"sensor_scope": "all" if include else "direct"}
               if platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO) else {}),
            "detail_limit": (
                limit
                if isinstance(limit, int) and MIN_DETAIL_LIMIT <= limit <= MAX_DETAIL_LIMIT
                else None
            ),
        },
        "sync": {
            "success": getattr(coordinator, "last_update_success", None),
            "error": _error_category(getattr(coordinator, "last_exception", None)),
            **({"jd_last_rotation": entry.data.get("jd_last_rotation"),
                "jd_session_kind": "mobile" if getattr(getattr(coordinator, "client", None), "_mobile", False)
                else "desktop" if coordinator else "unknown"} if platform == PLATFORM_JD else {}),
            **({"pdd_supplement": coordinator.supplement.status()}
               if platform == PLATFORM_PDD and coordinator is not None else {}),
        },
        "snapshot": None
        if snapshot is None
        else {
            "revision": snapshot.revision,
            "partial": bool(snapshot.partial),
            "has_warning": bool(snapshot.warning),
            "counts": snapshot.sensor_counts(include),
            **snapshot.scope_summary(),
            "with_image": sum(bool(parcel.image_url) for parcel in snapshot.parcels),
            "with_pickup_code": sum(bool(parcel.pickup_code) for parcel in snapshot.parcels),
            "with_timeline": sum(bool(parcel.timeline) for parcel in snapshot.parcels),
            "untracked_orders": len(snapshot.untracked_orders),
        },
    }
