"""极简双主题设计 Token（全量通过 WCAG AA 对比度）、双语字体解析与 Windows 原生标题栏融合。"""

from __future__ import annotations

import sys
import tkinter.font as tkfont


# (light, dark) 成对色板 —— CustomTkinter 会随 appearance mode 自动切换
COLORS: dict[str, tuple[str, str]] = {
    "BG": ("#F4F6FA", "#0A0D14"),
    "SURFACE": ("#FFFFFF", "#111622"),
    "SURFACE_SUBTLE": ("#ECEFF6", "#171D2D"),
    "SURFACE_HOVER": ("#E4E9F4", "#1E263A"),
    "BORDER": ("#E2E7F0", "#1E273A"),
    "BORDER_STRONG": ("#C7D0E0", "#2E3A54"),
    "DIVIDER": ("#E2E7F0", "#232D44"),
    "TEXT_PRIMARY": ("#0C1322", "#F4F7FB"),
    "TEXT_SECONDARY": ("#46536A", "#9AA7BD"),
    "TEXT_MUTED": ("#5A677F", "#7E8BA3"),
    "ACCENT": ("#3B57E8", "#5B7CFA"),
    "ACCENT_ALT": ("#0D9488", "#2DD4BF"),
    "BTN_PRIMARY": ("#3854E4", "#3D5AF1"),
    "BTN_PRIMARY_HOVER": ("#2B45CC", "#4B67F8"),
    "BTN_PRIMARY_DISABLED": ("#8FA2EC", "#28397A"),
    "BTN_PRIMARY_TEXT": ("#FFFFFF", "#FFFFFF"),
    "BTN_PRIMARY_TEXT_DISABLED": ("#EEF2FF", "#9DB2F5"),
    "BTN_GHOST_HOVER": ("#E7ECF5", "#1C2437"),
    "CURRENCY_BG": ("#EEF2FF", "#182340"),
    "CURRENCY_HOVER": ("#E0E7FF", "#202F54"),
    "CURRENCY_FG": ("#304BD6", "#8CA7FF"),
    "CURRENCY_BORDER": ("#C7D5FE", "#2B3D6B"),
    "SEGMENT_ACTIVE_BG": ("#FFFFFF", "#253049"),
    "SEGMENT_ACTIVE_FG": ("#0C1322", "#F4F7FB"),
    "STATUS_OK_BG": ("#E8F8F1", "#0D2922"),
    "STATUS_OK_FG": ("#047857", "#34D399"),
    "STATUS_ERR_BG": ("#FEEEEE", "#2D141B"),
    "STATUS_ERR_FG": ("#C81E1E", "#F87171"),
    "STATUS_IDLE_BG": ("#E9EDF5", "#192133"),
    "STATUS_IDLE_FG": ("#475569", "#94A3B8"),
    "STATUS_LOAD_BG": ("#EBF0FF", "#152242"),
    "STATUS_LOAD_FG": ("#304BD6", "#82A0FF"),
    "INPUT_BG": ("#FFFFFF", "#0D111C"),
    "TRACK_BG": ("#E6EBF4", "#1B2336"),
    "TOOLTIP_BG": ("#0F172A", "#1E293B"),
    "TOOLTIP_FG": ("#F8FAFC", "#F8FAFC"),
}

_HEX_INDEX = {"light": 0, "dark": 1}


def color_for_mode(token: str, mode: str) -> str:
    """获取指定主题模式下的十六进制颜色值。"""
    pair = COLORS[token]
    return pair[_HEX_INDEX.get(mode, 1)]


def resolve_fonts(root) -> dict[str, str]:
    """根据当前系统已安装字体，挑选最佳数字、中英文正文与等宽字体。"""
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
            ("Microsoft YaHei UI", "Noto Sans SC", "PingFang SC", "Segoe UI"),
            "Microsoft YaHei UI",
        ),
        "ui_en": _pick(
            ("Segoe UI Variable Text", "Segoe UI", "SF Pro Text", "Microsoft YaHei UI"),
            "Segoe UI",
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
