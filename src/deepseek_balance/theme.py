"""极简双主题设计 Token、字体解析与 Windows 原生标题栏融合。"""

from __future__ import annotations

import sys
import tkinter.font as tkfont


# (light, dark) 成对色板 —— CustomTkinter 会随 appearance mode 自动切换
COLORS: dict[str, tuple[str, str]] = {
    "BG": ("#F6F7F9", "#0B0D12"),
    "SURFACE": ("#FFFFFF", "#12151E"),
    "SURFACE_HOVER": ("#F9FAFB", "#181C28"),
    "BORDER": ("#E6E8EE", "#1E2433"),
    "BORDER_STRONG": ("#D1D5DB", "#2D3548"),
    "TEXT_PRIMARY": ("#0F172A", "#F8FAFC"),
    "TEXT_SECONDARY": ("#64748B", "#8B95A7"),
    "TEXT_MUTED": ("#94A3B8", "#596275"),
    "ACCENT": ("#4D6BFE", "#5B7CFA"),
    "ACCENT_ALT": ("#8B5CF6", "#9D7BFF"),
    "BTN_PRIMARY": ("#111827", "#F8FAFC"),
    "BTN_PRIMARY_HOVER": ("#1F2937", "#E2E8F0"),
    "BTN_PRIMARY_TEXT": ("#FFFFFF", "#0B0D12"),
    "BTN_GHOST_HOVER": ("#EAECEF", "#1A1F2E"),
    "STATUS_OK_BG": ("#ECFDF5", "#0E2922"),
    "STATUS_OK_FG": ("#059669", "#34D399"),
    "STATUS_ERR_BG": ("#FEF2F2", "#2B1419"),
    "STATUS_ERR_FG": ("#DC2626", "#F87171"),
    "STATUS_IDLE_BG": ("#EEF0F4", "#191E2C"),
    "STATUS_IDLE_FG": ("#64748B", "#8B95A7"),
    "STATUS_LOAD_BG": ("#EEF2FF", "#141F38"),
    "STATUS_LOAD_FG": ("#4D6BFE", "#6E8EFF"),
    "INPUT_BG": ("#FFFFFF", "#0E1118"),
}

_HEX_INDEX = {"light": 0, "dark": 1}


def color_for_mode(token: str, mode: str) -> str:
    """获取指定主题模式下的十六进制颜色值。"""
    pair = COLORS[token]
    return pair[_HEX_INDEX.get(mode, 1)]


def resolve_fonts(root) -> dict[str, str]:
    """根据当前系统已安装字体，挑选最佳数字、中文正文与等宽字体。"""
    available = set(tkfont.families(root))

    def _pick(candidates: tuple[str, ...], fallback: str) -> str:
        for name in candidates:
            if name in available:
                return name
        return fallback

    return {
        "display": _pick(
            ("Segoe UI Variable Display", "Segoe UI", "SF Pro Display", "Helvetica"),
            "Segoe UI",
        ),
        "ui": _pick(
            ("Microsoft YaHei UI", "PingFang SC", "Noto Sans SC", "Segoe UI"),
            "Microsoft YaHei UI",
        ),
        "mono": _pick(
            ("Cascadia Mono", "Consolas", "SF Mono", "Menlo"),
            "Consolas",
        ),
    }


def _hex_to_colorref(hex_color: str) -> int:
    """将 #RRGGBB 转换为 Windows DWM COLORREF (0x00BBGGRR)。"""
    cleaned = hex_color.lstrip("#")
    r = int(cleaned[0:2], 16)
    g = int(cleaned[2:4], 16)
    b = int(cleaned[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_windows_titlebar(window, mode: str) -> None:
    """在 Windows 11/10 上将原生标题栏设为深/浅沉浸式并匹配画布背景色。"""
    if sys.platform != "win32":
        return

    try:
        import ctypes
        from ctypes import wintypes

        window.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id()) or window.winfo_id()
        dwmapi = ctypes.windll.dwmapi

        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20
        dark_val = wintypes.DWORD(1 if mode == "dark" else 0)
        dwmapi.DwmSetWindowAttribute(
            hwnd, 20, ctypes.byref(dark_val), ctypes.sizeof(dark_val)
        )

        # DWMWA_CAPTION_COLOR = 35（Windows 11 支持，Win10 自动忽略）
        caption_val = wintypes.DWORD(_hex_to_colorref(color_for_mode("BG", mode)))
        dwmapi.DwmSetWindowAttribute(
            hwnd, 35, ctypes.byref(caption_val), ctypes.sizeof(caption_val)
        )

        # DWMWA_TEXT_COLOR = 36
        text_val = wintypes.DWORD(
            _hex_to_colorref(color_for_mode("TEXT_SECONDARY", mode))
        )
        dwmapi.DwmSetWindowAttribute(
            hwnd, 36, ctypes.byref(text_val), ctypes.sizeof(text_val)
        )
    except Exception:
        # 旧版系统或受限环境下静默降级
        pass
