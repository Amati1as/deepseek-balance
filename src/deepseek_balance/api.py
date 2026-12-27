"""DeepSeek 余额查询与参考汇率 API 客户端（仅依赖 Python 标准库）。"""

from __future__ import annotations

from dataclasses import dataclass
import json
import ssl
import urllib.error
import urllib.request

from .i18n import DEFAULT_LANGUAGE, t

DEFAULT_API_URL = "https://api.deepseek.com/user/balance"
DEFAULT_USD_TO_CNY_RATE = 6.70

_FX_RATE_URLS: tuple[str, ...] = (
    "https://open.er-api.com/v6/latest/USD",
    "https://api.frankfurter.app/latest?from=USD&to=CNY",
)

_CURRENCY_SYMBOLS: dict[str, str] = {
    "CNY": "¥",
    "USD": "$",
}

_HTTP_ERROR_KEYS: dict[int, str] = {
    401: "err_401",
    403: "err_403",
    429: "err_429",
}


class BalanceAPIError(Exception):
    """查询余额失败时抛出的用户友好异常（附带可本地化错误码）。"""

    def __init__(
        self,
        message: str,
        *,
        error_key: str | None = None,
        params: dict[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.error_key = error_key
        self.params: dict[str, object] = params or {}

    def localized(self, language: str = DEFAULT_LANGUAGE) -> str:
        """按目标界面语言渲染错误提示。"""
        if self.error_key:
            return t(language, self.error_key, **self.params)
        return str(self)


@dataclass(frozen=True)
class CurrencyBalance:
    """单币种余额明细。"""

    currency: str
    total_balance: str
    granted_balance: str
    topped_up_balance: str

    @property
    def symbol(self) -> str:
        """返回货币符号（如 ¥ 或 $）。"""
        return _CURRENCY_SYMBOLS.get(self.currency.upper(), f"{self.currency} ")

    @property
    def total_float(self) -> float:
        """总余额浮点值（解析失败返回 0.0）。"""
        return _safe_float(self.total_balance)

    @property
    def topped_up_float(self) -> float:
        """充值余额浮点值（解析失败返回 0.0）。"""
        return _safe_float(self.topped_up_balance)

    @property
    def granted_float(self) -> float:
        """赠金余额浮点值（解析失败返回 0.0）。"""
        return _safe_float(self.granted_balance)


@dataclass(frozen=True)
class ResolvedBalance:
    """面向界面展示的已解析余额（支持原生币种与 CNY/USD 汇率换算）。"""

    currency: str
    total_balance: str
    granted_balance: str
    topped_up_balance: str
    source_currency: str
    is_converted: bool = False
    exchange_rate: float = 0.0

    @property
    def symbol(self) -> str:
        """返回货币符号（如 ¥ 或 $）。"""
        return _CURRENCY_SYMBOLS.get(self.currency.upper(), f"{self.currency} ")

    @property
    def total_float(self) -> float:
        return _safe_float(self.total_balance)

    @property
    def topped_up_float(self) -> float:
        return _safe_float(self.topped_up_balance)

    @property
    def granted_float(self) -> float:
        return _safe_float(self.granted_balance)


@dataclass(frozen=True)
class BalanceResponse:
    """DeepSeek 余额接口响应结构。"""

    is_available: bool
    balance_infos: list[CurrencyBalance]


def _safe_float(value: str | float | int | None) -> float:
    """安全将金额字段转换为非负浮点数，供占比条与换算使用。"""
    if value is None:
        return 0.0
    try:
        parsed = float(value)
        return max(0.0, parsed)
    except (TypeError, ValueError):
        return 0.0


def _sanitize_rate(usd_to_cny_rate: float | None) -> float:
    """校验汇率是否在合理区间，否则回退默认汇率。"""
    if usd_to_cny_rate is not None and 3.0 <= usd_to_cny_rate <= 15.0:
        return float(usd_to_cny_rate)
    return DEFAULT_USD_TO_CNY_RATE


def resolve_balance_for_currency(
    response: BalanceResponse,
    target_currency: str,
    usd_to_cny_rate: float | None = None,
) -> ResolvedBalance:
    """按目标币种（CNY/USD）解析展示余额：优先命中原生币种，否则按汇率换算。"""
    target = target_currency.strip().upper()
    if not response.balance_infos:
        raise BalanceAPIError(
            t(DEFAULT_LANGUAGE, "err_empty_balance"),
            error_key="err_empty_balance",
        )

    for info in response.balance_infos:
        if info.currency.strip().upper() == target:
            return ResolvedBalance(
                currency=target,
                total_balance=info.total_balance,
                granted_balance=info.granted_balance,
                topped_up_balance=info.topped_up_balance,
                source_currency=target,
                is_converted=False,
                exchange_rate=0.0,
            )

    source = response.balance_infos[0]
    src_code = source.currency.strip().upper()
    rate = _sanitize_rate(usd_to_cny_rate)

    if src_code == "CNY" and target == "USD":
        factor = 1.0 / rate
    elif src_code == "USD" and target == "CNY":
        factor = rate
    else:
        return ResolvedBalance(
            currency=src_code,
            total_balance=source.total_balance,
            granted_balance=source.granted_balance,
            topped_up_balance=source.topped_up_balance,
            source_currency=src_code,
            is_converted=False,
            exchange_rate=0.0,
        )

    total = source.total_float * factor
    granted = source.granted_float * factor
    topped_up = source.topped_up_float * factor

    return ResolvedBalance(
        currency=target,
        total_balance=f"{total:.2f}",
        granted_balance=f"{granted:.2f}",
        topped_up_balance=f"{topped_up:.2f}",
        source_currency=src_code,
        is_converted=True,
        exchange_rate=rate,
    )


def parse_balance_payload(payload: dict) -> BalanceResponse:
    """解析余额接口返回的 JSON 字典。"""
    if not isinstance(payload, dict):
        raise BalanceAPIError(
            t(DEFAULT_LANGUAGE, "err_payload_format"),
            error_key="err_payload_format",
        )

    raw_infos = payload.get("balance_infos")
    if not isinstance(raw_infos, list) or not raw_infos:
        raise BalanceAPIError(
            t(DEFAULT_LANGUAGE, "err_empty_balance"),
            error_key="err_empty_balance",
        )

    infos: list[CurrencyBalance] = []
    for item in raw_infos:
        if not isinstance(item, dict):
            continue
        infos.append(
            CurrencyBalance(
                currency=str(item.get("currency", "CNY")),
                total_balance=str(item.get("total_balance", "0.00")),
                granted_balance=str(item.get("granted_balance", "0.00")),
                topped_up_balance=str(item.get("topped_up_balance", "0.00")),
            )
        )

    if not infos:
        raise BalanceAPIError(
            t(DEFAULT_LANGUAGE, "err_empty_balance"),
            error_key="err_empty_balance",
        )

    return BalanceResponse(
        is_available=bool(payload.get("is_available", False)),
        balance_infos=infos,
    )


def _http_error_spec(code: int) -> tuple[str, dict[str, object]]:
    if code in _HTTP_ERROR_KEYS:
        return _HTTP_ERROR_KEYS[code], {}
    if code >= 500:
        return "err_5xx", {"code": code}
    return "err_http", {"code": code}


def map_http_error(code: int, language: str = DEFAULT_LANGUAGE) -> str:
    """将 HTTP 状态码映射为简明本地化提示。"""
    key, params = _http_error_spec(code)
    return t(language, key, **params)


def fetch_usd_to_cny_rate(timeout: float = 4.0) -> float | None:
    """从公共接口获取最新 USD->CNY 汇率，失败时静默返回 None。"""
    ctx = ssl.create_default_context()
    for url in _FX_RATE_URLS:
        req = urllib.request.Request(
            url,
            headers={"Accept": "application/json", "User-Agent": "DeepSeekBalance/2.1"},
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            rate = float(data.get("rates", {}).get("CNY", 0))
            if 3.0 <= rate <= 15.0:
                return round(rate, 4)
        except Exception:
            continue
    return None


class DeepSeekBalanceClient:
    """DeepSeek 余额查询客户端。"""

    def __init__(
        self,
        api_url: str = DEFAULT_API_URL,
        timeout: float = 15.0,
    ) -> None:
        self.api_url = api_url
        self.timeout = timeout

    def fetch_balance(self, api_key: str) -> BalanceResponse:
        """向 DeepSeek API 请求账户余额。"""
        cleaned_key = api_key.strip()
        if not cleaned_key:
            raise BalanceAPIError(
                t(DEFAULT_LANGUAGE, "err_no_key"),
                error_key="err_no_key",
            )

        ctx = ssl.create_default_context()
        req = urllib.request.Request(
            self.api_url,
            headers={
                "Authorization": f"Bearer {cleaned_key}",
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=ctx) as resp:
                raw_text = resp.read().decode("utf-8")
            payload = json.loads(raw_text)
        except urllib.error.HTTPError as exc:
            err_key, params = _http_error_spec(exc.code)
            raise BalanceAPIError(
                t(DEFAULT_LANGUAGE, err_key, **params),
                error_key=err_key,
                params=params,
            ) from exc
        except urllib.error.URLError as exc:
            raise BalanceAPIError(
                t(DEFAULT_LANGUAGE, "err_network"),
                error_key="err_network",
            ) from exc
        except json.JSONDecodeError as exc:
            raise BalanceAPIError(
                t(DEFAULT_LANGUAGE, "err_json"),
                error_key="err_json",
            ) from exc
        except Exception as exc:
            raise BalanceAPIError(
                t(DEFAULT_LANGUAGE, "err_unknown", detail=str(exc)),
                error_key="err_unknown",
                params={"detail": str(exc)},
            ) from exc

        return parse_balance_payload(payload)
