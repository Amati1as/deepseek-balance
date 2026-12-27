"""中英双语国际化文案与语言-币种映射。"""

from __future__ import annotations

VALID_LANGUAGES = ("zh", "en")
DEFAULT_LANGUAGE = "zh"

_LANGUAGE_TO_CURRENCY: dict[str, str] = {
    "zh": "CNY",
    "en": "USD",
}

_CURRENCY_TO_LANGUAGE: dict[str, str] = {
    "CNY": "zh",
    "USD": "en",
}

STRINGS: dict[str, dict[str, str]] = {
    "zh": {
        "brand_subtitle": "Balance",
        "available_balance": "可用总余额",
        "topped_up_balance": "充值余额",
        "granted_balance": "赠金余额",
        "status_ready": "就绪",
        "status_ok": "正常",
        "status_unavailable": "不可用",
        "status_loading": "同步中",
        "status_error": "异常",
        "status_unconfigured": "未配置",
        "btn_refresh": "刷新余额",
        "btn_refreshing": "正在刷新…",
        "btn_setup_key": "配置 API Key",
        "btn_retry": "重试查询",
        "meta_waiting": "等待查询",
        "meta_connecting": "正在连接 DeepSeek API…",
        "meta_updated": "更新于 {time}",
        "meta_configure_hint": "请先配置 API Key 以查询余额",
        "meta_copied": "已复制余额 {amount}",
        "no_api_key": "未配置 Key",
        "source_native": "账户实时余额 · {currency}",
        "source_converted": "参考汇率换算 · 1 USD ≈ {rate:.2f} CNY",
        "source_unconfigured": "配置 API Key 后即可查看实时余额",
        "source_ready": "点击刷新或按 F5 获取最新余额",
        "tooltip_lang_zh": "切换为中文版（人民币 CNY）",
        "tooltip_lang_en": "切换为英文版（美元 USD）",
        "tooltip_currency_toggle": "点击切换语言与币种（中文 ¥ / EN $）",
        "tooltip_theme_light": "切换为浅色主题",
        "tooltip_theme_dark": "切换为深色主题",
        "tooltip_settings": "API Key 与偏好设置 (Ctrl+,)",
        "tooltip_copy_balance": "点击复制余额",
        "tooltip_key_badge": "点击管理 API Key",
        "settings_title": "设置",
        "settings_heading": "API Key 与偏好",
        "settings_privacy": "密钥仅在本机加密存储，绝不上传至任何第三方服务",
        "settings_key_label": "DeepSeek API Key",
        "settings_placeholder": "输入 sk-... 密钥",
        "settings_remember_win": "记住 API Key（Windows DPAPI 本机加密）",
        "settings_remember_other": "记住 API Key（本机安全保存）",
        "settings_lang_label": "语言与计量单位",
        "settings_lang_zh": "中文 · 人民币 (¥)",
        "settings_lang_en": "English · USD ($)",
        "settings_clear": "清除密钥",
        "settings_cancel": "取消",
        "settings_save": "保存设置",
        "settings_hint_empty": "请输入 API Key，或点击“清除密钥”移除当前密钥",
        "settings_hint_prefix": "提示：DeepSeek API Key 通常以 sk- 开头",
        "tooltip_paste": "从剪贴板粘贴",
        "tooltip_show_key": "显示密钥",
        "tooltip_hide_key": "隐藏密钥",
        "err_no_key": "请先配置 API Key",
        "err_401": "API Key 无效或已过期",
        "err_403": "无权限访问该接口",
        "err_429": "请求过于频繁，请稍后重试",
        "err_5xx": "服务器异常 ({code})",
        "err_http": "请求失败 ({code})",
        "err_network": "网络连接失败，请检查网络",
        "err_json": "响应解析失败",
        "err_payload_format": "接口返回格式异常",
        "err_empty_balance": "未返回余额数据",
        "err_unknown": "查询异常: {detail}",
    },
    "en": {
        "brand_subtitle": "Balance",
        "available_balance": "Available Balance",
        "topped_up_balance": "Topped-up",
        "granted_balance": "Granted",
        "status_ready": "Ready",
        "status_ok": "Active",
        "status_unavailable": "Unavailable",
        "status_loading": "Syncing",
        "status_error": "Error",
        "status_unconfigured": "Setup",
        "btn_refresh": "Refresh Balance",
        "btn_refreshing": "Refreshing…",
        "btn_setup_key": "Set Up API Key",
        "btn_retry": "Retry",
        "meta_waiting": "Ready to query",
        "meta_connecting": "Connecting to DeepSeek API…",
        "meta_updated": "Updated {time}",
        "meta_configure_hint": "Add your API Key to view balance",
        "meta_copied": "Copied {amount}",
        "no_api_key": "No API Key",
        "source_native": "Live account balance · {currency}",
        "source_converted": "Est. · 1 USD ≈ {rate:.2f} CNY",
        "source_unconfigured": "Add an API Key to check live balance",
        "source_ready": "Click Refresh or press F5 to check",
        "tooltip_lang_zh": "Switch to Chinese (CNY ¥)",
        "tooltip_lang_en": "Switch to English (USD $)",
        "tooltip_currency_toggle": "Toggle language & currency (EN $ / 中文 ¥)",
        "tooltip_theme_light": "Switch to light theme",
        "tooltip_theme_dark": "Switch to dark theme",
        "tooltip_settings": "API Key & Preferences (Ctrl+,)",
        "tooltip_copy_balance": "Click to copy balance",
        "tooltip_key_badge": "Click to manage API Key",
        "settings_title": "Settings",
        "settings_heading": "API Key & Preferences",
        "settings_privacy": "Stored locally on this device — never sent to third parties",
        "settings_key_label": "DeepSeek API Key",
        "settings_placeholder": "Enter sk-... key",
        "settings_remember_win": "Remember API Key (Windows DPAPI encrypted)",
        "settings_remember_other": "Remember API Key (saved locally)",
        "settings_lang_label": "Language & Currency",
        "settings_lang_zh": "中文 · CNY (¥)",
        "settings_lang_en": "English · USD ($)",
        "settings_clear": "Clear Key",
        "settings_cancel": "Cancel",
        "settings_save": "Save",
        "settings_hint_empty": "Enter an API Key, or click Clear Key to remove it",
        "settings_hint_prefix": "Note: DeepSeek API keys typically start with sk-",
        "tooltip_paste": "Paste from clipboard",
        "tooltip_show_key": "Show key",
        "tooltip_hide_key": "Hide key",
        "err_no_key": "Please configure your API Key first",
        "err_401": "Invalid or expired API Key",
        "err_403": "Access denied for this endpoint",
        "err_429": "Rate limited — please try again later",
        "err_5xx": "Server error ({code})",
        "err_http": "Request failed ({code})",
        "err_network": "Network error — check your connection",
        "err_json": "Failed to parse API response",
        "err_payload_format": "Unexpected response format",
        "err_empty_balance": "No balance data returned",
        "err_unknown": "Query error: {detail}",
    },
}


def normalize_language(language: str | None) -> str:
    """规范化语言代码，无效值回退至默认简体中文。"""
    if isinstance(language, str):
        lowered = language.strip().lower()
        if lowered in VALID_LANGUAGES:
            return lowered
    return DEFAULT_LANGUAGE


def language_currency(language: str) -> str:
    """返回指定界面语言对应的计量货币（中文->CNY，英文->USD）。"""
    return _LANGUAGE_TO_CURRENCY[normalize_language(language)]


def currency_language(currency: str) -> str:
    """根据币种代码返回对应的界面语言。"""
    return _CURRENCY_TO_LANGUAGE.get(currency.strip().upper(), DEFAULT_LANGUAGE)


def t(language: str, key: str, **kwargs: object) -> str:
    """读取指定语言的本地化文案并可选格式化占位参数。"""
    lang = normalize_language(language)
    template = STRINGS[lang].get(key) or STRINGS[DEFAULT_LANGUAGE].get(key, key)
    if kwargs:
        return template.format(**kwargs)
    return template
