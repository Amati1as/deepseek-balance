"""DeepSeek 余额查询 API 客户端（仅依赖 Python 标准库）。"""

from __future__ import annotations

from dataclasses import dataclass
import json
import ssl
import urllib.error
import urllib.request

DEFAULT_API_URL = "https://api.deepseek.com/user/balance"

_CURRENCY_SYMBOLS: dict[str, str] = {
    "CNY": "¥",
    "USD": "$",
}

_HTTP_ERROR_MESSAGES: dict[int, str] = {
    401: "API Key 无效或已过期",
    403: "无权限访问该接口",
    429: "请求过于频繁，请稍后重试",
}


class BalanceAPIError(Exception):
    """查询余额失败时抛出的用户友好异常。"""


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
class BalanceResponse:
    """DeepSeek 余额接口响应结构。"""

    is_available: bool
    balance_infos: list[CurrencyBalance]


def _safe_float(value: str | float | int | None) -> float:
    """安全将金额字段转换为非负浮点数，供占比条计算使用。"""
    if value is None:
        return 0.0
    try:
        parsed = float(value)
        return max(0.0, parsed)
    except (TypeError, ValueError):
        return 0.0


def parse_balance_payload(payload: dict) -> BalanceResponse:
    """解析余额接口返回的 JSON 字典。"""
    if not isinstance(payload, dict):
        raise BalanceAPIError("接口返回格式异常")

    raw_infos = payload.get("balance_infos")
    if not isinstance(raw_infos, list) or not raw_infos:
        raise BalanceAPIError("未返回余额数据")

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
        raise BalanceAPIError("未返回余额数据")

    return BalanceResponse(
        is_available=bool(payload.get("is_available", False)),
        balance_infos=infos,
    )


def map_http_error(code: int) -> str:
    """将 HTTP 状态码映射为简明中文提示。"""
    if code in _HTTP_ERROR_MESSAGES:
        return _HTTP_ERROR_MESSAGES[code]
    if code >= 500:
        return f"服务器异常 ({code})"
    return f"请求失败 ({code})"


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
            raise BalanceAPIError("请先配置 API Key")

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
            raise BalanceAPIError(map_http_error(exc.code)) from exc
        except urllib.error.URLError as exc:
            raise BalanceAPIError("网络连接失败，请检查网络") from exc
        except json.JSONDecodeError as exc:
            raise BalanceAPIError("响应解析失败") from exc
        except Exception as exc:
            raise BalanceAPIError(f"查询异常: {exc}") from exc

        return parse_balance_payload(payload)
