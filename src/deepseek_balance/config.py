"""本地配置与密钥安全存储（Windows 使用 DPAPI 本机加密）。"""

from __future__ import annotations

import base64
from dataclasses import dataclass
import json
import os
from pathlib import Path
import sys

from .i18n import DEFAULT_LANGUAGE, VALID_LANGUAGES, normalize_language, t

DEFAULT_CONFIG_PATH = Path.home() / ".deepseek_balance_config.json"
VALID_THEMES = ("dark", "light")


@dataclass
class AppConfig:
    """应用本地配置。"""

    api_key: str = ""
    save_enabled: bool = True
    theme: str = "dark"
    language: str = DEFAULT_LANGUAGE
    usd_cny_rate: float = 0.0


def mask_api_key(api_key: str, language: str = DEFAULT_LANGUAGE) -> str:
    """返回脱敏后的 API Key 展示字符串，避免完整密钥暴露在界面上。"""
    key = api_key.strip()
    if not key:
        return t(language, "no_api_key")
    if len(key) <= 8:
        return f"{key[:2]}•••{key[-2:]}" if len(key) > 4 else "••••"
    prefix = "sk-" if key.startswith("sk-") else key[:3]
    return f"{prefix}•••{key[-4:]}"


# ═══════════════════════════════════════════════════
#   Windows DPAPI 本机加解密（纯标准库 ctypes）
# ═══════════════════════════════════════════════════
if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes

    _CRYPTPROTECT_UI_FORBIDDEN = 0x01

    class _DATA_BLOB(ctypes.Structure):
        _fields_ = [
            ("cbData", wintypes.DWORD),
            ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
        ]

    _crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

    _crypt32.CryptProtectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB),
        wintypes.LPCWSTR,
        ctypes.POINTER(_DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB),
    ]
    _crypt32.CryptProtectData.restype = wintypes.BOOL

    _crypt32.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB),
        ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DATA_BLOB),
        ctypes.c_void_p,
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB),
    ]
    _crypt32.CryptUnprotectData.restype = wintypes.BOOL

    _kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    _kernel32.LocalFree.restype = ctypes.c_void_p


def protect_secret(plaintext: str) -> str:
    """使用 Windows DPAPI 加密明文字符串并返回 Base64 编码结果。"""
    if not plaintext:
        return ""
    if sys.platform != "win32":
        return plaintext

    raw = plaintext.encode("utf-8")
    buf = ctypes.create_string_buffer(raw, len(raw))
    blob_in = _DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    blob_out = _DATA_BLOB()

    ok = _crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        "deepseek_balance",
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise OSError(ctypes.get_last_error(), "DPAPI 加密失败")

    try:
        encrypted = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        _kernel32.LocalFree(blob_out.pbData)

    return base64.b64encode(encrypted).decode("ascii")


def unprotect_secret(encoded: str) -> str:
    """解密由 protect_secret 生成的 Base64 DPAPI 密文。"""
    if not encoded:
        return ""
    if sys.platform != "win32":
        return encoded

    raw = base64.b64decode(encoded.encode("ascii"))
    buf = ctypes.create_string_buffer(raw, len(raw))
    blob_in = _DATA_BLOB(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_ubyte)))
    blob_out = _DATA_BLOB()

    ok = _crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        _CRYPTPROTECT_UI_FORBIDDEN,
        ctypes.byref(blob_out),
    )
    if not ok:
        raise OSError(ctypes.get_last_error(), "DPAPI 解密失败")

    try:
        decrypted = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        _kernel32.LocalFree(blob_out.pbData)

    return decrypted.decode("utf-8")


class ConfigStore:
    """用户主目录下的配置文件读写器（绝不写入代码仓库目录）。"""

    def __init__(self, config_path: Path | None = None) -> None:
        self.path = Path(config_path) if config_path is not None else DEFAULT_CONFIG_PATH

    def load(self) -> AppConfig:
        """读取本地配置；配置文件不存在时返回空密钥默认配置。"""
        if not self.path.exists():
            return AppConfig()

        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except Exception:
            return AppConfig()

        if not isinstance(raw, dict):
            return AppConfig()

        theme = raw.get("theme", "dark")
        if theme not in VALID_THEMES:
            theme = "dark"

        language = normalize_language(raw.get("language", DEFAULT_LANGUAGE))
        raw_rate = raw.get("usd_cny_rate", 0.0)
        try:
            usd_cny_rate = float(raw_rate)
            if not (3.0 <= usd_cny_rate <= 15.0):
                usd_cny_rate = 0.0
        except (TypeError, ValueError):
            usd_cny_rate = 0.0

        save_enabled = bool(raw.get("save_enabled", True))
        api_key = ""

        dpapi_blob = raw.get("api_key_dpapi")
        if isinstance(dpapi_blob, str) and dpapi_blob:
            try:
                api_key = unprotect_secret(dpapi_blob)
            except Exception:
                api_key = ""
        elif isinstance(raw.get("api_key"), str):
            # 向下兼容旧版明文配置，用户在下次保存时会自动升级为 DPAPI 加密
            api_key = raw.get("api_key", "")

        return AppConfig(
            api_key=api_key.strip(),
            save_enabled=save_enabled,
            theme=theme,
            language=language,
            usd_cny_rate=usd_cny_rate,
        )

    def save(self, config: AppConfig) -> None:
        """将配置安全写入用户目录；未启用记住或密钥为空时不写入任何密钥字段。"""
        theme = config.theme if config.theme in VALID_THEMES else "dark"
        language = normalize_language(config.language)
        payload: dict[str, object] = {
            "save_enabled": bool(config.save_enabled),
            "theme": theme,
            "language": language,
        }
        if 3.0 <= config.usd_cny_rate <= 15.0:
            payload["usd_cny_rate"] = round(float(config.usd_cny_rate), 4)

        cleaned_key = config.api_key.strip()
        if config.save_enabled and cleaned_key:
            if sys.platform == "win32":
                payload["api_key_dpapi"] = protect_secret(cleaned_key)
            else:
                payload["api_key"] = cleaned_key

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        if sys.platform != "win32":
            try:
                os.chmod(self.path, 0o600)
            except OSError:
                pass

    def clear_api_key(self) -> None:
        """清除已保存的 API Key，同时保留主题与语言偏好。"""
        current = self.load()
        self.save(
            AppConfig(
                api_key="",
                save_enabled=False,
                theme=current.theme,
                language=current.language,
                usd_cny_rate=current.usd_cny_rate,
            )
        )
