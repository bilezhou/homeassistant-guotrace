"""Config and options flows for GuoTrace multi-platform accounts."""

from __future__ import annotations

from hashlib import sha256
import logging
import re
from typing import Any

from aiohttp import ClientSession, DummyCookieJar
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.helpers.aiohttp_client import async_create_clientsession, async_get_clientsession
from homeassistant.helpers.selector import (
    BooleanSelector,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    QrCodeSelector,
    QrCodeSelectorConfig,
    QrErrorCorrectionLevel,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import (
    CainiaoAuthError,
    CainiaoConnectionError,
    CainiaoRateLimitError,
    CainiaoResponseError,
    CainiaoSessionExpired,
    CainiaoTokenError,
    CainiaoVerificationRequired,
    parse_cookie_header,
)
from .const import (
    CONF_ACCESS_TOKEN,
    CONF_ACCOUNT_ID,
    CONF_ACCOUNT_NAME,
    CONF_CAINIAO_ENTRY,
    CONF_COOKIE,
    CONF_DETAIL_LIMIT,
    CONF_INCLUDE_OTHER_SCOPES,
    CONF_EXCLUDE_HIDDEN,
    CONF_PARCEL_ATTRIBUTES,
    CONF_PHONE,
    CONF_PHONE_NUMBERS,
    CONF_PLATFORM,
    CONF_SMS_CODE,
    DEFAULT_ACCOUNT_NAME,
    DEFAULT_DETAIL_LIMIT,
    DEFAULT_PLATFORM,
    DOMAIN,
    MAX_DETAIL_LIMIT,
    MIN_DETAIL_LIMIT,
    PLATFORM_FENGCHAO,
    PLATFORM_CAINIAO,
    PLATFORM_JD,
    PLATFORM_PDD,
    PLATFORM_TAOBAO,
    PLATFORM_XIAOMI,
    PROVIDERS,
)
from .const import COURIER_SERVICES as SERVICES, DATA_COURIER
from .login_history import record as record_login
from .providers import (
    FengchaoChallenge,
    FengchaoClient,
    JdInternationalRedirect,
    JdPageLoginRequired,
    StationServiceUnavailable,
    XiaomiSessionRejected,
    async_validate_provider,
    clear_jd_profile,
    web_account_id,
)
from .qr_login import QrState, TaobaoQrLogin, TaobaoQrRepeated, TaobaoQrUnavailable
from .web_login import LOGIN_PAGES, SessionImportError, import_jd_hk_pair, import_session, manual_cookie
from .xiaomi_qr import XiaomiQrLogin

_LOGGER = logging.getLogger(__name__)
_QR_PLATFORMS = {PLATFORM_CAINIAO, PLATFORM_TAOBAO, PLATFORM_XIAOMI}


def _platform_schema(
    platform: str = DEFAULT_PLATFORM,
    account_name: str = "",
) -> vol.Schema:
    return vol.Schema(
        {
            vol.Required(CONF_PLATFORM, default=platform): SelectSelector(
                SelectSelectorConfig(
                    options=[
                        {"value": key, "label": value["name"]}
                        for key, value in PROVIDERS.items()
                    ],
                    mode=SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(CONF_ACCOUNT_NAME, default=account_name): TextSelector(
                TextSelectorConfig()
            ),
        }
    )


def _backup_field(platform: str) -> dict:
    if platform != PLATFORM_JD:
        return {}
    return {vol.Optional(field): TextSelector(
        TextSelectorConfig(type=TextSelectorType.PASSWORD, multiline=True)
    ) for field in ("jd_backup_cookie", "jd_hk_request")}


def _cookie_schema(platform: str, phones: str = "") -> vol.Schema:
    fields: dict[Any, Any] = {
        vol.Optional(CONF_COOKIE): TextSelector(
            TextSelectorConfig(type=TextSelectorType.PASSWORD, multiline=True)
        )
    }
    fields.update(_backup_field(platform))
    if platform == PLATFORM_XIAOMI:
        fields[vol.Optional(CONF_PHONE_NUMBERS, default=phones)] = TextSelector(
            TextSelectorConfig()
        )
    if platform in _QR_PLATFORMS:
        fields[vol.Optional("use_experimental_qr", default=False)] = BooleanSelector()
    elif platform in LOGIN_PAGES:
        fields[vol.Optional("use_web_login", default=False)] = BooleanSelector()
    return vol.Schema(fields)


def _flow_error(error: Exception) -> str:
    if isinstance(error, AbortFlow):
        raise error
    if isinstance(error, ValueError) and str(error) == "wrong_account":
        return "wrong_account"
    if isinstance(error, StationServiceUnavailable):
        return "pdd_station_unavailable"
    if isinstance(error, JdInternationalRedirect):
        return "jd_international_redirect"
    if isinstance(error, JdPageLoginRequired):
        return "jd_" + error.reason
    if isinstance(error, CainiaoVerificationRequired):
        return "verification_required"
    if isinstance(error, SessionImportError):
        return error.code
    if isinstance(error, XiaomiSessionRejected):
        return "xiaomi_parcel_4001" if error.service_code == "4001" else "xiaomi_session_rejected"
    if isinstance(error, CainiaoAuthError):
        return "invalid_auth"
    if isinstance(error, CainiaoRateLimitError):
        return "rate_limited"
    if isinstance(error, (CainiaoConnectionError, TimeoutError)):
        return "cannot_connect"
    if isinstance(error, TaobaoQrRepeated):
        return "qr_repeated"
    if isinstance(error, TaobaoQrUnavailable):
        return "qr_unavailable"
    if isinstance(error, CainiaoResponseError):
        return "invalid_response"
    return "unknown"


def _import_error(platform: str, error: Exception) -> str:
    if platform == PLATFORM_PDD and isinstance(error, CainiaoSessionExpired):
        return "pdd_session_expired"
    if platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO) and isinstance(error, CainiaoTokenError):
        return "web_token_refresh"
    key = _flow_error(error)
    if key == "invalid_auth" and isinstance(error, CainiaoAuthError):
        if platform == PLATFORM_JD:
            return "web_jd_rejected"
        if platform in (PLATFORM_TAOBAO, PLATFORM_CAINIAO):
            return "web_taobao_rejected"
    return key


def _web_credentials(platform: str, fields: dict[str, Any]) -> dict[str, Any]:
    second = str(fields.get("jd_backup_cookie") or "").strip()
    hk = str(fields.get("jd_hk_request") or "").strip()
    if platform == PLATFORM_JD and hk:
        if second:
            raise SessionImportError("jd_hk_pair")
        return import_jd_hk_pair(str(fields.get(CONF_COOKIE, "")), hk)
    primary = import_session(platform, str(fields.get(CONF_COOKIE, "")))
    if platform == PLATFORM_JD and second:
        other = import_session(platform, second)
        if web_account_id(platform, primary) != web_account_id(platform, other):
            raise SessionImportError("web_mixed_accounts")

        def mobile(data):
            values = parse_cookie_header(data[CONF_COOKIE])
            return bool(values.get("pt_key") and values.get("pt_pin"))

        if mobile(primary) == mobile(other):
            raise SessionImportError("jd_backup_kind")
        primary["jd_backup_cookie"] = other[CONF_COOKIE]
    return primary


def _credential_data(platform: str, user_input: dict[str, Any]) -> dict[str, Any]:
    """Normalize form fields without persisting transient values."""

    raw = str(user_input.get(CONF_COOKIE, ""))
    if platform in (PLATFORM_JD, PLATFORM_TAOBAO, PLATFORM_CAINIAO):
        return _web_credentials(platform, user_input)
    if platform == PLATFORM_PDD:
        # Keep the legacy bare token path. Both forms parse browser requests identically.
        value = raw.strip()
        if value and not any(c.isspace() or c in ";:" for c in value) and "=" not in value.rstrip("="):
            return {CONF_ACCESS_TOKEN: manual_cookie(value)}
        return import_session(platform, raw)
    value = manual_cookie(raw)
    if platform == PLATFORM_XIAOMI:
        return {
            CONF_COOKIE: value,
            CONF_PHONE_NUMBERS: str(user_input.get(CONF_PHONE_NUMBERS, "")).strip(),
        }
    return {CONF_COOKIE: value}


class GuoTraceConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configure one provider account per Home Assistant config entry."""

    VERSION = 2

    def __init__(self) -> None:
        self._platform = DEFAULT_PLATFORM
        self._account_name = DEFAULT_ACCOUNT_NAME
        self._fengchao_challenge: FengchaoChallenge | None = None
        self._reauth_entry: config_entries.ConfigEntry | None = None
        self._qr_login: TaobaoQrLogin | XiaomiQrLogin | None = None
        self._qr_state: QrState | None = None
        self._shown_codes: set[bytes] = set()
        self._isolated_session: ClientSession | None = None
        self._phones = ""

    def _provider_session(self, platform: str) -> ClientSession:
        """Keep each login outside the shared HA cookie jar for these providers."""
        if platform not in _QR_PLATFORMS and platform not in (PLATFORM_PDD, PLATFORM_JD):
            return async_get_clientsession(self.hass)
        if self._isolated_session is None:
            self._isolated_session = async_create_clientsession(
                self.hass, auto_cleanup=False, cookie_jar=DummyCookieJar()
            )
        return self._isolated_session

    def _discard_qr(self) -> None:
        if isinstance(self._qr_login, XiaomiQrLogin):
            self._qr_login.close()
        self._qr_login = None
        self._qr_state = None

    @callback
    def async_remove(self) -> None:
        self._discard_qr()
        self._shown_codes.clear()
        if self._isolated_session is not None:
            self._isolated_session.detach()
            self._isolated_session = None
        super().async_remove()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._platform = str(user_input[CONF_PLATFORM])
            default_name = PROVIDERS[self._platform]["default_account"]
            name = str(user_input.get(CONF_ACCOUNT_NAME) or "").strip()
            self._account_name = name or default_name
            if self._platform == PLATFORM_FENGCHAO:
                return await self.async_step_fengchao()
            return await self.async_step_credentials()
        return self.async_show_form(step_id="user", data_schema=_platform_schema())

    def _login_help(self) -> dict[str, str]:
        """Keep the official entry and the exact request to copy on every login screen."""
        platform = self._platform
        language = getattr(getattr(getattr(self, "hass", None), "config", None), "language", "zh-Hans")
        english = str(language).startswith("en")
        taobao = (
            "本集成通过淘宝账号读取菜鸟物流。登录淘宝并确认能看到自己的包裹。选 h5api.m.taobao.com 中返回包裹列表的请求。若页面跳转，请从「我的淘宝 → 已买到的宝贝 → 查看物流」进入。",
            "Cainiao parcel access uses your Taobao account. Sign in to Taobao and check your parcels. Select the parcel list request to h5api.m.taobao.com. If redirected, go to My Taobao → Purchases → Logistics.",
        )
        hints = {
            PLATFORM_CAINIAO: taobao,
            PLATFORM_TAOBAO: taobao,
            PLATFORM_JD: (
                "确认能看到本人的京东订单。选 order.jd.com 的 list.action 文档请求，复制完整 Cookie。电脑版需同时有 thor 和 pin。也可以用[京东手机网页版](https://trade.m.jd.com/order/orderlist_jdm.shtml)的 pt_key 和 pt_pin。两端请分开填写。",
                "Check your JD orders. Select the list.action document on order.jd.com. Copy the full Cookie including thor and pin on desktop. Alternatively use pt_key and pt_pin from [JD mobile orders](https://trade.m.jd.com/order/orderlist_jdm.shtml). Keep the sessions separate.",
            ),
            PLATFORM_PDD: (
                "确认能看到本人的全部订单。选 orders.html 文档请求，复制包含 PDDAccessToken 和 pdd_user_id 或 pdduid 的完整 Cookie。仅填令牌只能查驿站。官网提供扫码时才可扫码，网页登录可能影响手机端登录。",
                "Check All Orders. Select the orders.html document. Copy the Cookie with PDDAccessToken and pdd_user_id or pdduid. A token alone only checks pickup stations. QR is available only if offered by PDD. Web login may affect the mobile session.",
            ),
            PLATFORM_XIAOMI: (
                "官网可核对小米账号，普通登录不一定有快递权限。仅从已授权的小米助手请求复制同一次登录的 cUserId 和 assistant_serviceToken 或 serviceToken。没有这些字段可尝试下方实验扫码。",
                "The site checks your Xiaomi account. For parcels, select an authorized Xiaomi Assistant request with cUserId and assistant_serviceToken or serviceToken from the same session. If unavailable, try experimental QR.",
            ),
        }
        return {
            "platform": PROVIDERS[platform]["name"],
            "account_name": self._account_name,
            "login_url": PROVIDERS[platform]["configuration_url"],
            "request_hint": hints[platform][int(english)],
            "login_site": (("Open Taobao orders for Cainiao" if english else "打开淘宝订单（菜鸟物流）")
                           if platform == PLATFORM_CAINIAO else
                           ("Open " + PROVIDERS[platform]["name"] if english else "打开" + PROVIDERS[platform]["name"] + "官网")),
        }

    async def async_step_web_login(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """User signs in on the official site and selects a request to import."""
        errors = {}
        if user_input is not None:
            try:
                credentials = _web_credentials(self._platform, user_input)
            except SessionImportError as err:
                errors["base"] = err.code
            else:
                try:
                    if self._reauth_entry is not None:
                        return await self._async_finish_reauth(credentials)
                    return await self._async_create_provider_entry(
                        self._platform, self._account_name, credentials
                    )
                except Exception as err:
                    errors["base"] = _import_error(self._platform, err)
        return self.async_show_form(
            step_id="web_login",
            data_schema=vol.Schema({
                vol.Required(CONF_COOKIE): TextSelector(
                    TextSelectorConfig(type=TextSelectorType.PASSWORD, multiline=True)
                ),
                **_backup_field(self._platform),
            }),
            errors=errors,
            description_placeholders=self._login_help(),
        )

    def _qr_schema(self) -> vol.Schema:
        if self._qr_state is None:
            return vol.Schema({vol.Optional("use_cookie", default=False): BooleanSelector()})
        fields: dict[Any, Any] = {
            vol.Optional("qr_code"): QrCodeSelector(
                QrCodeSelectorConfig(
                    data=self._qr_state.code_content,
                    scale=5,
                    error_correction_level=QrErrorCorrectionLevel.QUARTILE,
                )
            )
        }
        if self._platform == PLATFORM_XIAOMI:
            fields[vol.Optional(CONF_PHONE_NUMBERS, default=self._phones)] = TextSelector(
                TextSelectorConfig()
            )
        fields[vol.Optional("use_cookie", default=False)] = BooleanSelector()
        fields[vol.Optional("renew_qr", default=False)] = BooleanSelector()
        return vol.Schema(fields)

    async def async_step_taobao_qr(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        return await self._async_qr("taobao_qr", TaobaoQrLogin, user_input)

    async def async_step_xiaomi_qr(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        return await self._async_qr("xiaomi_qr", XiaomiQrLogin, user_input)

    async def _start_qr(self) -> QrState:
        """Count distinct Taobao codes across login helper replacements in this flow."""
        assert self._qr_login is not None
        try:
            state = await self._qr_login.async_start()
            if self._platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO):
                # Keep only in-memory fingerprints, never old login URLs.
                fingerprint = sha256(state.code_content.encode()).digest()
                if fingerprint in self._shown_codes:
                    raise TaobaoQrRepeated()
                self._shown_codes.add(fingerprint)
            return state
        except TaobaoQrRepeated:
            self._discard_qr()
            raise

    async def _async_qr(
        self, step: str, login_class: type[TaobaoQrLogin] | type[XiaomiQrLogin],
        user_input: dict[str, Any] | None,
    ) -> config_entries.ConfigFlowResult:
        """Keep each challenge bound to one account, even during reauthentication."""

        errors: dict[str, str] = {}
        if user_input and user_input.get("use_cookie"):
            # Switching login methods must not poll or renew the old challenge.
            self._discard_qr()
            self._shown_codes.clear()
            if self._platform == PLATFORM_XIAOMI:
                self._phones = str(user_input.get(CONF_PHONE_NUMBERS, self._phones)).strip()
            if self._reauth_entry is not None:
                return await self.async_step_reauth_confirm()
            return await self.async_step_credentials()
        if user_input is not None and self._platform == PLATFORM_XIAOMI:
            self._phones = str(user_input.get(CONF_PHONE_NUMBERS, self._phones)).strip()
            if self._phones and not re.fullmatch(r"1[0-9]{10}(?:[,，\s]+1[0-9]{10})*", self._phones):
                errors[CONF_PHONE_NUMBERS] = "invalid_phones"
        if user_input and user_input.get("renew_qr") and not errors:
            self._discard_qr()
        if self._qr_login is None:
            self._qr_login = login_class(self._provider_session(self._platform))
        if self._qr_state is None:
            try:
                self._qr_state = await self._start_qr()
            except Exception as err:
                errors["base"] = _flow_error(err)
                _LOGGER.warning(
                    "GuoTrace QR generation failed (%s, %s)",
                    type(err).__name__,
                    errors["base"],
                )
        elif user_input is not None and not errors:
            stage = "check"
            try:
                state = await self._qr_login.async_check()
                self._qr_state = state
                if state.status == "CONFIRMED":
                    stage = "parcel validation"
                    credentials = self._qr_login.credentials
                    if self._platform == PLATFORM_XIAOMI:
                        credentials[CONF_PHONE_NUMBERS] = self._phones
                    if self._reauth_entry is not None:
                        return await self._async_finish_reauth(credentials)
                    return await self._async_create_provider_entry(
                        self._platform, self._account_name, credentials
                    )
                if state.status in {"EXPIRED", "LOCAL_TIMEOUT"}:
                    stage = "renew"
                    self._discard_qr()
                    self._qr_login = login_class(self._provider_session(self._platform))
                    self._qr_state = await self._start_qr()
                    if step == "taobao_qr":
                        errors["base"] = (
                            "taobao_qr_timeout" if state.status == "LOCAL_TIMEOUT"
                            else "taobao_qr_expired"
                        )
                    else:
                        errors["base"] = "qr_expired"
                elif state.status == "NEW" and step == "taobao_qr":
                    errors["base"] = "taobao_qr_waiting"
                elif state.status in {"NEW", "SCANED", "SCANNED"}:
                    errors["base"] = "qr_not_confirmed"
                else:
                    self._discard_qr()
                    errors["base"] = (
                        "qr_canceled" if state.status == "CANCELED" else "qr_status_failed"
                    )
            except ValueError as err:
                errors["base"] = (
                    "wrong_account" if str(err) == "wrong_account" else "unknown"
                )
            except Exception as err:
                errors["base"] = _flow_error(err)
                _LOGGER.warning(
                    "GuoTrace QR %s failed (%s, %s)",
                    stage,
                    type(err).__name__,
                    errors["base"],
                )
                if self._platform == PLATFORM_XIAOMI and (
                    errors["base"] == "invalid_auth" or isinstance(err, XiaomiSessionRejected)
                ):
                    # A failed waiter or a rejected service session cannot be reused.
                    self._discard_qr()
                    if errors["base"] == "invalid_auth":
                        errors["base"] = (
                            "xiaomi_service_failed" if stage == "check" else "xiaomi_session_rejected"
                        )
                elif stage == "parcel validation" and errors["base"] in {
                    "invalid_auth", "invalid_response"
                }:
                    if self._platform == PLATFORM_XIAOMI:
                        errors["base"] = "xiaomi_parcel_failed"
                    else:
                        # Do not keep polling an already confirmed, unusable login.
                        self._discard_qr()
                        if isinstance(err, CainiaoTokenError):
                            errors["base"] = "qr_parcel_token_failed"
                        elif isinstance(err, CainiaoSessionExpired):
                            errors["base"] = "qr_parcel_session_expired"
                        elif errors["base"] == "invalid_auth":
                            errors["base"] = "qr_parcel_auth_failed"
                        else:
                            errors["base"] = "qr_parcel_response_failed"
                elif stage == "check" and errors["base"] == "invalid_response":
                    self._discard_qr()
                    errors["base"] = "qr_status_failed"
        return self.async_show_form(
            step_id=step,
            data_schema=self._qr_schema(),
            errors=errors,
            description_placeholders={
                **self._login_help(),
                **({"qr_count": str(len(self._shown_codes))} if step == "taobao_qr" else {}),
            },
        )

    async def _async_create_provider_entry(
        self,
        platform: str,
        account_name: str,
        credentials: dict[str, Any],
    ) -> config_entries.ConfigFlowResult:
        validation = await async_validate_provider(
            self._provider_session(platform), platform, credentials
        )
        await self.async_set_unique_id(validation.account_id)
        self._abort_if_unique_id_configured()
        if platform in LOGIN_PAGES:
            for existing in self._async_current_entries():
                if existing.data.get(CONF_PLATFORM) == platform and (
                    web_account_id(platform, existing.data) == validation.account_id
                ):
                    return self.async_abort(reason="already_configured")
        title = (
            account_name.strip()
            or validation.account_hint
            or PROVIDERS[platform]["default_account"]
        )
        return self.async_create_entry(
            title=title,
            data={
                CONF_PLATFORM: platform,
                CONF_ACCOUNT_NAME: title,
                CONF_ACCOUNT_ID: validation.account_id,
                **validation.credentials,
            },
        )

    async def async_step_credentials(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        return await self._async_cookie_form("credentials", user_input)

    async def _async_cookie_form(
        self, step: str, user_input: dict[str, Any] | None
    ) -> config_entries.ConfigFlowResult:
        """Offer Cookie import immediately. Alternative methods require explicit opt-in."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if self._platform == PLATFORM_XIAOMI:
                self._phones = str(user_input.get(CONF_PHONE_NUMBERS, self._phones)).strip()
            if str(user_input.get(CONF_COOKIE) or "").strip():
                # Never fall through to a QR request on invalid credentials.
                parsed = False
                try:
                    credentials = _credential_data(self._platform, user_input)
                    parsed = True
                    if self._reauth_entry is not None:
                        return await self._async_finish_reauth(credentials)
                    return await self._async_create_provider_entry(
                        self._platform, self._account_name, credentials
                    )
                except Exception as err:
                    errors["base"] = _import_error(self._platform, err) if parsed else _flow_error(err)
                    if errors["base"] == "unknown":
                        _LOGGER.warning("GuoTrace validation failed (%s)", type(err).__name__)
            elif self._platform == PLATFORM_JD and str(user_input.get("jd_hk_request") or "").strip():
                errors["base"] = "jd_hk_details_required"
            elif self._platform == PLATFORM_JD and str(user_input.get("jd_backup_cookie") or "").strip():
                errors[CONF_COOKIE] = "cookie_required"
            elif self._platform in _QR_PLATFORMS and user_input.get("use_experimental_qr"):
                self._discard_qr()
                if self._platform == PLATFORM_XIAOMI:
                    return await self.async_step_xiaomi_qr()
                return await self.async_step_taobao_qr()
            elif self._platform in LOGIN_PAGES and user_input.get("use_web_login"):
                return await self.async_step_web_login()
            else:
                errors[CONF_COOKIE] = "cookie_required"
        return self.async_show_form(
            step_id=step,
            data_schema=_cookie_schema(self._platform, self._phones),
            errors=errors,
            description_placeholders=self._login_help(),
        )

    async def async_step_fengchao(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                self._fengchao_challenge = await FengchaoClient.async_send_code(
                    async_get_clientsession(self.hass),
                    str(user_input[CONF_PHONE]).strip(),
                )
            except Exception as err:
                errors["base"] = _flow_error(err)
                if errors["base"] == "unknown":
                    _LOGGER.exception("Unexpected Fengchao SMS error")
            else:
                return await self.async_step_fengchao_sms()
        return self.async_show_form(
            step_id="fengchao",
            description_placeholders={"login_url": PROVIDERS[PLATFORM_FENGCHAO]["configuration_url"]},
            data_schema=vol.Schema(
                {vol.Required(CONF_PHONE): TextSelector(TextSelectorConfig())}
            ),
            errors=errors,
        )

    async def async_step_fengchao_sms(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        errors: dict[str, str] = {}
        if self._fengchao_challenge is None:
            return await self.async_step_fengchao()
        if user_input is not None:
            try:
                credentials = await FengchaoClient.async_complete_login(
                    async_get_clientsession(self.hass),
                    self._fengchao_challenge,
                    str(user_input[CONF_SMS_CODE]).strip(),
                )
                return await self._async_create_provider_entry(
                    PLATFORM_FENGCHAO, self._account_name, credentials
                )
            except Exception as err:
                errors["base"] = _flow_error(err)
                if errors["base"] == "unknown":
                    _LOGGER.exception("Unexpected Fengchao login error")
        return self.async_show_form(
            step_id="fengchao_sms",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SMS_CODE): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            errors=errors,
            description_placeholders={
                "phone": self._fengchao_challenge.phone,
                "login_url": PROVIDERS[PLATFORM_FENGCHAO]["configuration_url"],
            },
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Allow the owner to renew an existing login before HA detects expiration."""
        entry = self.hass.config_entries.async_get_entry(self.context["entry_id"])
        if entry is None or entry.domain != DOMAIN:
            return self.async_abort(reason="reauth_failed")
        # Use the same identity checks and account-scoped session as reauth.
        return await self.async_step_reauth(entry.data)

    async def async_step_reauth(
        self, entry_data: dict[str, Any]
    ) -> config_entries.ConfigFlowResult:
        self._reauth_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        if self._reauth_entry is None:
            return self.async_abort(reason="reauth_failed")
        self._platform = str(
            self._reauth_entry.data.get(CONF_PLATFORM, DEFAULT_PLATFORM)
        )
        self._account_name = (
            getattr(self._reauth_entry, "options", {}).get(CONF_ACCOUNT_NAME)
            or self._reauth_entry.title
        )
        if self._platform == PLATFORM_FENGCHAO:
            return await self.async_step_reauth_fengchao()
        if self._platform == PLATFORM_XIAOMI:
            values = self._reauth_entry.data.get(CONF_PHONE_NUMBERS, [])
            self._phones = values if isinstance(values, str) else ", ".join(values)
        return await self.async_step_reauth_confirm()

    async def _async_finish_reauth(
        self, credentials: dict[str, Any]
    ) -> config_entries.ConfigFlowResult:
        entry = self._reauth_entry
        if entry is None:
            return self.async_abort(reason="reauth_failed")
        validation = await async_validate_provider(
            self._provider_session(self._platform), self._platform, credentials
        )
        original_id = entry.data.get(CONF_ACCOUNT_ID)
        if self._platform in LOGIN_PAGES:
            original_id = web_account_id(self._platform, entry.data) or original_id
        if validation.account_id != original_id:
            if self._platform == PLATFORM_CAINIAO and not parse_cookie_header(
                credentials.get(CONF_COOKIE, "")
            ).get("unb"):
                raise SessionImportError("cainiao_identity_incomplete")
            raise ValueError("wrong_account")
        if self._platform == PLATFORM_JD and getattr(entry, "options", {}).get("jd_browser_profile"):
            if not await clear_jd_profile(entry.entry_id):
                raise CainiaoResponseError("无法重置独立浏览器，请稍后再试")
        result = self.async_update_reload_and_abort(
            entry,
            data_updates={
                CONF_PLATFORM: self._platform,
                **validation.credentials,
                **({"cainiao_last_rotation": None}
                   if self._platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO) else {}),
                **({"jd_last_rotation": None, "jd_last_switch": None,
                    "jd_paused": None, "jd_pause_page": None, "jd_retry_after": 0,
                    "jd_backup_cookie": validation.credentials.get("jd_backup_cookie", ""),
                    "jd_hk_cookie": validation.credentials.get("jd_hk_cookie", ""),
                    "jd_details_only": validation.credentials.get("jd_details_only", False)}
                   if self._platform == PLATFORM_JD else {}),
            },
            reason="reauth_successful",
        )
        record_login(self.hass, entry, "reauth", "reauth_ok")
        return result

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if self._reauth_entry is None:
            return self.async_abort(reason="reauth_failed")
        return await self._async_cookie_form("reauth_confirm", user_input)

    async def async_step_reauth_fengchao(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                self._fengchao_challenge = await FengchaoClient.async_send_code(
                    async_get_clientsession(self.hass),
                    str(user_input[CONF_PHONE]).strip(),
                )
            except Exception as err:
                errors["base"] = _flow_error(err)
            else:
                return await self.async_step_reauth_fengchao_sms()
        return self.async_show_form(
            step_id="reauth_fengchao",
            description_placeholders={"login_url": PROVIDERS[PLATFORM_FENGCHAO]["configuration_url"]},
            data_schema=vol.Schema(
                {vol.Required(CONF_PHONE): TextSelector(TextSelectorConfig())}
            ),
            errors=errors,
        )

    async def async_step_reauth_fengchao_sms(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        errors: dict[str, str] = {}
        if self._fengchao_challenge is None:
            return await self.async_step_reauth_fengchao()
        if user_input is not None:
            try:
                credentials = await FengchaoClient.async_complete_login(
                    async_get_clientsession(self.hass),
                    self._fengchao_challenge,
                    str(user_input[CONF_SMS_CODE]).strip(),
                )
                return await self._async_finish_reauth(credentials)
            except ValueError as err:
                errors["base"] = (
                    "wrong_account" if str(err) == "wrong_account" else "unknown"
                )
            except Exception as err:
                errors["base"] = _flow_error(err)
        return self.async_show_form(
            step_id="reauth_fengchao_sms",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_SMS_CODE): TextSelector(
                        TextSelectorConfig(type=TextSelectorType.PASSWORD)
                    )
                }
            ),
            errors=errors,
            description_placeholders={
                "phone": self._fengchao_challenge.phone,
                "login_url": PROVIDERS[PLATFORM_FENGCHAO]["configuration_url"],
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return GuoTraceOptionsFlow()


_OptionsFlowBase = getattr(config_entries, "OptionsFlowWithReload", config_entries.OptionsFlow)


class GuoTraceOptionsFlow(_OptionsFlowBase):
    """Options shared by all configured provider accounts."""

    def _lookup_options(self) -> dict[Any, Any]:
        platform = self.config_entry.data.get(CONF_PLATFORM, DEFAULT_PLATFORM)
        if platform in (PLATFORM_CAINIAO, PLATFORM_TAOBAO):
            include = self.config_entry.options.get(CONF_INCLUDE_OTHER_SCOPES) is True
            return {vol.Required(CONF_INCLUDE_OTHER_SCOPES, default=include): BooleanSelector()}
        if platform != PLATFORM_PDD:
            return {}
        choices = [{"value": "off", "label": "关闭 · 仅使用拼多多"}]
        for entry in sorted(self.hass.config_entries.async_entries(DOMAIN), key=lambda e: e.entry_id):
            platform = entry.data.get(CONF_PLATFORM, DEFAULT_PLATFORM)
            if entry.disabled_by or platform not in (PLATFORM_CAINIAO, PLATFORM_TAOBAO):
                continue
            name = entry.options.get(CONF_ACCOUNT_NAME) or entry.data.get(CONF_ACCOUNT_NAME) or entry.title
            choices.append({
                "value": entry.entry_id,
                "label": f"{len(choices)} · {PROVIDERS[platform]['name']} · {name}",
            })
        current = self.config_entry.options.get(CONF_CAINIAO_ENTRY)
        if current not in {item["value"] for item in choices}:
            current = "off"
        return {
            vol.Required(CONF_CAINIAO_ENTRY, default=current): SelectSelector(
                SelectSelectorConfig(options=choices, mode=SelectSelectorMode.DROPDOWN)
            )
        }

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        if user_input is not None:
            self._pending_options = dict(user_input)
            if self._pending_options.pop("configure_courier", False):
                return await self.async_step_courier()
            return await self._finish_options()
        options = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_ACCOUNT_NAME,
                        default=options.get(
                            CONF_ACCOUNT_NAME,
                            self.config_entry.data.get(
                                CONF_ACCOUNT_NAME, self.config_entry.title
                            ),
                        ),
                    ): TextSelector(TextSelectorConfig()),
                    vol.Required(
                        CONF_DETAIL_LIMIT,
                        default=options.get(CONF_DETAIL_LIMIT, DEFAULT_DETAIL_LIMIT),
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=MIN_DETAIL_LIMIT,
                            max=MAX_DETAIL_LIMIT,
                            step=1,
                            mode=NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Optional(
                        CONF_PARCEL_ATTRIBUTES,
                        default=options.get(CONF_PARCEL_ATTRIBUTES, "counts"),
                    ): SelectSelector(
                        SelectSelectorConfig(
                            options=["counts", "masked", "full"],
                            translation_key="parcel_attributes",
                            mode=SelectSelectorMode.DROPDOWN,
                        )
                    ),
                    vol.Optional(
                        CONF_EXCLUDE_HIDDEN, default=options.get(CONF_EXCLUDE_HIDDEN, False),
                    ): BooleanSelector(),
                    vol.Optional(
                        "adaptive_refresh", default=options.get("adaptive_refresh", False),
                    ): BooleanSelector(),
                    **self._lookup_options(),
                    **({vol.Optional("jd_browser_profile",
                                     default=options.get("jd_browser_profile", False)): BooleanSelector()}
                       if self.config_entry.data.get(CONF_PLATFORM) == PLATFORM_JD else {}),
                    vol.Optional("configure_courier", default=False): BooleanSelector(),
                }
            ),
        )

    async def _finish_options(self):
        entry = self.config_entry
        if (entry.data.get(CONF_PLATFORM) == PLATFORM_JD and entry.options.get("jd_browser_profile")
                and not self._pending_options.get("jd_browser_profile")):
            if not await clear_jd_profile(entry.entry_id):
                return self.async_abort(reason="profile_busy")
        return self.async_create_entry(title="", data=self._pending_options)

    async def async_step_courier(self, user_input=None):
        """Global settings. Never use saved secret values as form defaults."""
        courier = self.hass.data[DOMAIN][DATA_COURIER]
        errors = {}
        if user_input is not None:
            if await courier.configure(user_input):
                return await self._finish_options()
            errors["base"] = "courier_credentials"
        selected = (user_input or {}).get("service", courier.service)
        choices = [{"value": "off", "label": "关闭 / Off"}]
        choices.extend({"value": k, "label": v} for k,v in SERVICES.items())
        return self.async_show_form(
            step_id="courier",
            data_schema=vol.Schema({
                vol.Required("service", default=selected): SelectSelector(
                    SelectSelectorConfig(options=choices, mode=SelectSelectorMode.DROPDOWN)
                ),
                vol.Optional("customer"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Optional("api_key"): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
                vol.Optional("automatic", default=courier.settings.get("automatic", False)): BooleanSelector(),
            }),
            errors=errors,
        )
