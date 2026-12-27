"""DeepSeek Balance 桌面界面（极简精密双主题 + 中英双语与 CNY/USD 联动）。"""

from __future__ import annotations

from datetime import datetime
import sys
import threading
import tkinter as tk
from typing import Callable

import customtkinter as ctk

from . import __version__
from .api import (
    DEFAULT_USD_TO_CNY_RATE,
    BalanceAPIError,
    BalanceResponse,
    DeepSeekBalanceClient,
    ResolvedBalance,
    fetch_usd_to_cny_rate,
    resolve_balance_for_currency,
)
from .config import AppConfig, ConfigStore, mask_api_key
from .i18n import (
    DEFAULT_LANGUAGE,
    language_currency,
    normalize_language,
    t,
)
from .icons import (
    load_brand_logo,
    make_dot_icon,
    make_eye_icon,
    make_key_icon,
    make_moon_icon,
    make_paste_icon,
    make_ratio_bar,
    make_refresh_icon,
    make_settings_icon,
    make_sun_icon,
    make_swap_icon,
)
from .runtime import get_assets_dir, set_windows_app_id
from .theme import COLORS, apply_windows_titlebar, color_for_mode, resolve_fonts

ASSETS_DIR = get_assets_dir()
ICON_PATH = ASSETS_DIR / "deepseek_balance.ico"
LOGO_PATH = ASSETS_DIR / "logo.png"

_RATIO_BAR_WIDTH = 322
_RATIO_BAR_HEIGHT = 7


def _apply_window_icon(window: ctk.CTk | ctk.CTkToplevel) -> None:
    """安全应用 .ico 窗口图标（兼容 CustomTkinter 的延时默认图标覆盖）。"""
    if not ICON_PATH.exists():
        return
    try:
        window.iconbitmap(str(ICON_PATH))
    except Exception:
        pass


def _split_amount_parts(amount_str: str) -> tuple[str, str]:
    """将金额字符串拆分为带千分位分隔符的整数部分与小数部分，便于层级排版。"""
    cleaned = amount_str.strip()
    if not cleaned:
        return "—", ""
    try:
        value = float(cleaned)
    except ValueError:
        return cleaned, ""

    if "." in cleaned:
        decimals = len(cleaned.split(".", 1)[1])
        decimals = min(max(decimals, 2), 4)
        formatted = f"{value:,.{decimals}f}"
    else:
        formatted = f"{value:,.2f}"

    integer_part, dot_part = formatted.split(".", 1)
    return integer_part, f".{dot_part}"


def _format_compact_amount(amount_str: str) -> str:
    """格式化明细金额（带千分位，保留至少两位小数）。"""
    int_part, dec_part = _split_amount_parts(amount_str)
    return f"{int_part}{dec_part}"


class _HoverTooltip:
    """轻量级延时悬浮提示框（不抢占焦点，自动随主题与语言更新）。"""

    def __init__(
        self,
        widget: tk.Widget,
        text_provider: Callable[[], str],
        theme_provider: Callable[[], str],
        font_family: str,
        delay_ms: int = 420,
    ) -> None:
        self._widget = widget
        self._text_provider = text_provider
        self._theme_provider = theme_provider
        self._font_family = font_family
        self._delay_ms = delay_ms
        self._after_id: str | None = None
        self._popup: tk.Toplevel | None = None

        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<ButtonPress>", self._hide, add="+")
        widget.bind("<Destroy>", self._hide, add="+")

    def _schedule(self, _event=None) -> None:
        self._cancel()
        try:
            self._after_id = self._widget.after(self._delay_ms, self._show)
        except Exception:
            self._after_id = None

    def _cancel(self) -> None:
        if self._after_id is not None:
            try:
                self._widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _show(self) -> None:
        self._after_id = None
        text = self._text_provider().strip()
        if not text:
            return
        try:
            if not self._widget.winfo_exists():
                return
            self._hide()

            mode = self._theme_provider()
            bg = color_for_mode("TOOLTIP_BG", mode)
            fg = color_for_mode("TOOLTIP_FG", mode)

            popup = tk.Toplevel(self._widget)
            popup.wm_overrideredirect(True)
            popup.wm_attributes("-topmost", True)
            popup.configure(bg=bg)

            label = tk.Label(
                popup,
                text=text,
                bg=bg,
                fg=fg,
                font=(self._font_family, 9),
                padx=8,
                pady=4,
            )
            label.pack()

            popup.update_idletasks()
            wx = self._widget.winfo_rootx()
            wy = self._widget.winfo_rooty()
            ww = self._widget.winfo_width()
            wh = self._widget.winfo_height()
            pw = popup.winfo_reqwidth()
            ph = popup.winfo_reqheight()
            sw = popup.winfo_screenwidth()

            x = max(8, min(sw - pw - 8, wx + (ww - pw) // 2))
            y = wy + wh + 6
            if y + ph > popup.winfo_screenheight() - 12:
                y = wy - ph - 6

            popup.wm_geometry(f"+{x}+{y}")
            self._popup = popup
        except Exception:
            self._popup = None

    def _hide(self, _event=None) -> None:
        self._cancel()
        if self._popup is not None:
            try:
                self._popup.destroy()
            except Exception:
                pass
            self._popup = None


class SettingsDialog(ctk.CTkToplevel):
    """API Key 与语言偏好设置弹窗。"""

    def __init__(
        self,
        parent: ctk.CTk,
        api_key: str,
        save_enabled: bool,
        theme_mode: str,
        language: str,
        fonts: dict[str, str],
        on_save: Callable[[str, bool, str], None],
    ) -> None:
        super().__init__(parent)
        self._on_save = on_save
        self._fonts = fonts
        self._theme_mode = theme_mode
        self._lang = normalize_language(language)
        self._initial_has_key = bool(api_key.strip())
        self._key_visible = False

        self.title(t(self._lang, "settings_title"))
        self.resizable(False, False)
        self.configure(fg_color=COLORS["BG"])
        self.attributes("-topmost", True)

        w, h = 440, 396
        px = parent.winfo_x()
        py = parent.winfo_y()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = max(16, px + (pw - w) // 2)
        y = max(16, py + (ph - h) // 2)
        self.geometry(f"{w}x{h}+{x}+{y}")

        self._eye_open_icon = make_eye_icon(16, visible=True)
        self._eye_closed_icon = make_eye_icon(16, visible=False)
        self._paste_icon = make_paste_icon(15)

        self._build_ui(api_key, save_enabled)
        self._apply_dialog_language()
        apply_windows_titlebar(self, theme_mode)
        self.after(250, lambda: _apply_window_icon(self))

        self.grab_set()
        self.bind("<Return>", lambda _e: self._handle_save())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(80, self._entry.focus_set)

    def _ui_font_family(self) -> str:
        return self._fonts["ui_en"] if self._lang == "en" else self._fonts["ui"]

    def _build_ui(self, api_key: str, save_enabled: bool) -> None:
        ui_fam = self._ui_font_family()
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=24, pady=20)

        # ── 标题与版本 ──
        title_row = ctk.CTkFrame(container, fg_color="transparent")
        title_row.pack(fill="x")

        self._heading_label = ctk.CTkLabel(
            title_row,
            text="",
            font=ctk.CTkFont(family=ui_fam, size=16, weight="bold"),
            text_color=COLORS["TEXT_PRIMARY"],
            anchor="w",
        )
        self._heading_label.pack(side="left")

        ctk.CTkLabel(
            title_row,
            text=f"v{__version__}",
            font=ctk.CTkFont(family=self._fonts["mono"], size=11),
            text_color=COLORS["TEXT_MUTED"],
            anchor="e",
        ).pack(side="right", pady=(3, 0))

        self._privacy_label = ctk.CTkLabel(
            container,
            text="",
            font=ctk.CTkFont(family=ui_fam, size=11),
            text_color=COLORS["TEXT_SECONDARY"],
            anchor="w",
            justify="left",
            wraplength=390,
        )
        self._privacy_label.pack(fill="x", pady=(4, 16))

        # ── API Key 字段标签与输入框（带焦点外环、粘贴与显隐按钮）──
        self._key_field_label = ctk.CTkLabel(
            container,
            text="",
            font=ctk.CTkFont(family=ui_fam, size=11, weight="bold"),
            text_color=COLORS["TEXT_SECONDARY"],
            anchor="w",
        )
        self._key_field_label.pack(fill="x", pady=(0, 6))

        self._input_box = ctk.CTkFrame(
            container,
            height=42,
            corner_radius=10,
            fg_color=COLORS["INPUT_BG"],
            border_width=1,
            border_color=COLORS["BORDER_STRONG"],
        )
        self._input_box.pack(fill="x")
        self._input_box.pack_propagate(False)

        self._entry_var = ctk.StringVar(value=api_key)
        self._entry_var.trace_add("write", lambda *_: self._validate_inline())

        self._entry = ctk.CTkEntry(
            self._input_box,
            textvariable=self._entry_var,
            show="•",
            placeholder_text="",
            border_width=0,
            fg_color="transparent",
            text_color=COLORS["TEXT_PRIMARY"],
            placeholder_text_color=COLORS["TEXT_MUTED"],
            font=ctk.CTkFont(family=self._fonts["mono"], size=12),
        )
        self._entry.pack(side="left", fill="both", expand=True, padx=(10, 4), pady=4)
        self._entry.bind("<FocusIn>", lambda _e: self._set_input_focus(True))
        self._entry.bind("<FocusOut>", lambda _e: self._set_input_focus(False))

        self._eye_btn = ctk.CTkButton(
            self._input_box,
            text="",
            image=self._eye_closed_icon,
            width=30,
            height=30,
            corner_radius=7,
            fg_color="transparent",
            hover_color=COLORS["BTN_GHOST_HOVER"],
            command=self._toggle_visibility,
        )
        self._eye_btn.pack(side="right", padx=(0, 5))

        self._paste_btn = ctk.CTkButton(
            self._input_box,
            text="",
            image=self._paste_icon,
            width=30,
            height=30,
            corner_radius=7,
            fg_color="transparent",
            hover_color=COLORS["BTN_GHOST_HOVER"],
            command=self._paste_from_clipboard,
        )
        self._paste_btn.pack(side="right", padx=(0, 2))

        _HoverTooltip(
            self._paste_btn,
            lambda: t(self._lang, "tooltip_paste"),
            lambda: self._theme_mode,
            self._fonts["ui"],
        )
        _HoverTooltip(
            self._eye_btn,
            lambda: t(
                self._lang,
                "tooltip_hide_key" if self._key_visible else "tooltip_show_key",
            ),
            lambda: self._theme_mode,
            self._fonts["ui"],
        )

        # ── 行内温和校验提示 ──
        self._hint_label = ctk.CTkLabel(
            container,
            text="",
            height=16,
            font=ctk.CTkFont(family=ui_fam, size=11),
            text_color=COLORS["TEXT_MUTED"],
            anchor="w",
        )
        self._hint_label.pack(fill="x", pady=(4, 0))

        # ── 记住密钥复选框 ──
        self._save_var = ctk.BooleanVar(value=save_enabled)
        self._remember_cb = ctk.CTkCheckBox(
            container,
            text="",
            variable=self._save_var,
            checkbox_width=18,
            checkbox_height=18,
            corner_radius=5,
            border_width=1,
            border_color=COLORS["BORDER_STRONG"],
            fg_color=COLORS["ACCENT"],
            hover_color=COLORS["BTN_PRIMARY_HOVER"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=ui_fam, size=12),
        )
        self._remember_cb.pack(anchor="w", pady=(6, 14))

        # ── 语言与币种联动选择器 ──
        self._lang_field_label = ctk.CTkLabel(
            container,
            text="",
            font=ctk.CTkFont(family=ui_fam, size=11, weight="bold"),
            text_color=COLORS["TEXT_SECONDARY"],
            anchor="w",
        )
        self._lang_field_label.pack(fill="x", pady=(0, 6))

        lang_track = ctk.CTkFrame(
            container,
            height=34,
            corner_radius=9,
            fg_color=COLORS["SURFACE_SUBTLE"],
            border_width=1,
            border_color=COLORS["BORDER"],
        )
        lang_track.pack(fill="x")
        lang_track.pack_propagate(False)
        lang_track.grid_columnconfigure((0, 1), weight=1, uniform="lang")
        lang_track.grid_rowconfigure(0, weight=1)

        self._lang_zh_btn = ctk.CTkButton(
            lang_track,
            text="",
            height=26,
            corner_radius=7,
            fg_color="transparent",
            hover_color=COLORS["SURFACE_HOVER"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=self._fonts["ui"], size=11),
            command=lambda: self._select_language("zh"),
        )
        self._lang_zh_btn.grid(row=0, column=0, sticky="nsew", padx=(3, 2), pady=3)

        self._lang_en_btn = ctk.CTkButton(
            lang_track,
            text="",
            height=26,
            corner_radius=7,
            fg_color="transparent",
            hover_color=COLORS["SURFACE_HOVER"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=self._fonts["ui_en"], size=11),
            command=lambda: self._select_language("en"),
        )
        self._lang_en_btn.grid(row=0, column=1, sticky="nsew", padx=(2, 3), pady=3)

        # ── 底部操作栏 ──
        footer = ctk.CTkFrame(container, fg_color="transparent", height=36)
        footer.pack(fill="x", side="bottom", pady=(16, 0))
        footer.pack_propagate(False)

        self._clear_btn: ctk.CTkButton | None = None
        if self._initial_has_key:
            self._clear_btn = ctk.CTkButton(
                footer,
                text="",
                width=86,
                height=36,
                corner_radius=9,
                fg_color="transparent",
                hover_color=COLORS["STATUS_ERR_BG"],
                text_color=COLORS["STATUS_ERR_FG"],
                font=ctk.CTkFont(family=ui_fam, size=12),
                command=self._handle_clear,
            )
            self._clear_btn.pack(side="left")

        self._save_btn = ctk.CTkButton(
            footer,
            text="",
            width=96,
            height=36,
            corner_radius=9,
            fg_color=COLORS["BTN_PRIMARY"],
            hover_color=COLORS["BTN_PRIMARY_HOVER"],
            text_color=COLORS["BTN_PRIMARY_TEXT"],
            font=ctk.CTkFont(family=ui_fam, size=12, weight="bold"),
            command=self._handle_save,
        )
        self._save_btn.pack(side="right")

        self._cancel_btn = ctk.CTkButton(
            footer,
            text="",
            width=80,
            height=36,
            corner_radius=9,
            fg_color="transparent",
            border_width=1,
            border_color=COLORS["BORDER_STRONG"],
            hover_color=COLORS["BTN_GHOST_HOVER"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=ui_fam, size=12),
            command=self.destroy,
        )
        self._cancel_btn.pack(side="right", padx=(0, 8))

    def _set_input_focus(self, focused: bool) -> None:
        self._input_box.configure(
            border_color=COLORS["ACCENT"] if focused else COLORS["BORDER_STRONG"],
            border_width=2 if focused else 1,
        )

    def _select_language(self, lang: str) -> None:
        self._lang = normalize_language(lang)
        self._apply_dialog_language()

    def _apply_dialog_language(self) -> None:
        ui_fam = self._ui_font_family()
        self.title(t(self._lang, "settings_title"))
        self._heading_label.configure(
            text=t(self._lang, "settings_heading"),
            font=ctk.CTkFont(family=ui_fam, size=16, weight="bold"),
        )
        self._privacy_label.configure(
            text=t(self._lang, "settings_privacy"),
            font=ctk.CTkFont(family=ui_fam, size=11),
        )
        self._key_field_label.configure(
            text=t(self._lang, "settings_key_label"),
            font=ctk.CTkFont(family=ui_fam, size=11, weight="bold"),
        )
        self._entry.configure(placeholder_text=t(self._lang, "settings_placeholder"))
        remember_key = (
            "settings_remember_win" if sys.platform == "win32" else "settings_remember_other"
        )
        self._remember_cb.configure(
            text=t(self._lang, remember_key),
            font=ctk.CTkFont(family=ui_fam, size=12),
        )
        self._lang_field_label.configure(
            text=t(self._lang, "settings_lang_label"),
            font=ctk.CTkFont(family=ui_fam, size=11, weight="bold"),
        )
        self._lang_zh_btn.configure(text=t(self._lang, "settings_lang_zh"))
        self._lang_en_btn.configure(text=t(self._lang, "settings_lang_en"))

        is_zh = self._lang == "zh"
        self._lang_zh_btn.configure(
            fg_color=COLORS["SEGMENT_ACTIVE_BG"] if is_zh else "transparent",
            hover_color=COLORS["SEGMENT_ACTIVE_BG"] if is_zh else COLORS["SURFACE_HOVER"],
            text_color=COLORS["SEGMENT_ACTIVE_FG"] if is_zh else COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(
                family=self._fonts["ui"],
                size=11,
                weight="bold" if is_zh else "normal",
            ),
        )
        self._lang_en_btn.configure(
            fg_color=COLORS["SEGMENT_ACTIVE_BG"] if not is_zh else "transparent",
            hover_color=COLORS["SEGMENT_ACTIVE_BG"] if not is_zh else COLORS["SURFACE_HOVER"],
            text_color=COLORS["SEGMENT_ACTIVE_FG"] if not is_zh else COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(
                family=self._fonts["ui_en"],
                size=11,
                weight="bold" if not is_zh else "normal",
            ),
        )

        if self._clear_btn is not None:
            self._clear_btn.configure(
                text=t(self._lang, "settings_clear"),
                font=ctk.CTkFont(family=ui_fam, size=12),
            )
        self._cancel_btn.configure(
            text=t(self._lang, "settings_cancel"),
            font=ctk.CTkFont(family=ui_fam, size=12),
        )
        self._save_btn.configure(
            text=t(self._lang, "settings_save"),
            font=ctk.CTkFont(family=ui_fam, size=12, weight="bold"),
        )
        self._validate_inline()

    def _validate_inline(self) -> None:
        key = self._entry_var.get().strip()
        if key and not key.startswith("sk-"):
            self._hint_label.configure(
                text=t(self._lang, "settings_hint_prefix"),
                text_color=COLORS["TEXT_MUTED"],
            )
        else:
            self._hint_label.configure(text="", text_color=COLORS["TEXT_MUTED"])

    def _paste_from_clipboard(self) -> None:
        try:
            clip = self.clipboard_get().strip()
        except Exception:
            return
        if clip:
            self._entry_var.set(clip)
            self._entry.icursor("end")

    def _toggle_visibility(self) -> None:
        self._key_visible = not self._key_visible
        self._entry.configure(show="" if self._key_visible else "•")
        self._eye_btn.configure(
            image=self._eye_open_icon if self._key_visible else self._eye_closed_icon
        )

    def _handle_clear(self) -> None:
        self._on_save("", False, self._lang)
        self.destroy()

    def _handle_save(self) -> None:
        key = self._entry_var.get().strip()
        if not key and self._initial_has_key:
            self._hint_label.configure(
                text=t(self._lang, "settings_hint_empty"),
                text_color=COLORS["STATUS_ERR_FG"],
            )
            return
        self._on_save(key, self._save_var.get(), self._lang)
        self.destroy()


class DeepSeekBalanceApp:
    """DeepSeek 极简精密桌面余额查询主窗口。"""

    def __init__(
        self,
        config_store: ConfigStore | None = None,
        api_client: DeepSeekBalanceClient | None = None,
        auto_start: bool = True,
    ) -> None:
        self.config_store = config_store or ConfigStore()
        self.api_client = api_client or DeepSeekBalanceClient()
        self.config: AppConfig = self.config_store.load()
        self.config.language = normalize_language(self.config.language)

        set_windows_app_id()
        ctk.set_appearance_mode(self.config.theme)
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title("DeepSeek Balance")
        self.root.resizable(False, False)
        self.root.configure(fg_color=COLORS["BG"])
        _apply_window_icon(self.root)

        win_w, win_h = 404, 462
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, (sw - win_w) // 2)
        y = max(0, (sh - win_h) // 2)
        self.root.geometry(f"{win_w}x{win_h}+{x}+{y}")

        self._fonts = resolve_fonts(self.root)
        self._is_loading = False
        self._last_response: BalanceResponse | None = None
        self._last_resolved: ResolvedBalance | None = None
        self._last_error: BalanceAPIError | None = None
        self._last_updated_time: str | None = None
        self._copy_feedback_after: str | None = None
        self._status_state: tuple[str, str] = ("status_ready", "idle")
        self._usd_cny_rate: float = (
            self.config.usd_cny_rate
            if 3.0 <= self.config.usd_cny_rate <= 15.0
            else DEFAULT_USD_TO_CNY_RATE
        )
        self._fx_fetched_this_session = False
        self._fx_fetching = False
        self._settings_dialog: SettingsDialog | None = None

        self._load_icons()
        self._build_ui()
        self._apply_language_ui()
        self._bind_shortcuts()
        apply_windows_titlebar(self.root, self.config.theme)
        self._sync_key_hint()

        if auto_start:
            self._ensure_live_fx_rate()
            if self.config.api_key:
                self.root.after(220, self.query_balance)
            else:
                self._apply_unconfigured_state()
                self.root.after(320, self.open_settings)
        else:
            if not self.config.api_key:
                self._apply_unconfigured_state()

    @property
    def language(self) -> str:
        return self.config.language

    def _ui_font_family(self) -> str:
        return self._fonts["ui_en"] if self.language == "en" else self._fonts["ui"]

    def _load_icons(self) -> None:
        self._logo_img = load_brand_logo(LOGO_PATH, height=22)
        self._settings_icon = make_settings_icon(16)
        self._sun_icon = make_sun_icon(16)
        self._moon_icon = make_moon_icon(16)
        self._refresh_icon = make_refresh_icon(14)
        self._key_icon = make_key_icon(14)
        self._swap_icon = make_swap_icon(11)
        self._status_dots: dict[str, ctk.CTkImage] = {
            "ok": make_dot_icon(7, "STATUS_OK_FG"),
            "err": make_dot_icon(7, "STATUS_ERR_FG"),
            "loading": make_dot_icon(7, "STATUS_LOAD_FG"),
            "idle": make_dot_icon(7, "STATUS_IDLE_FG"),
        }
        self._accent_dot = make_dot_icon(7, "ACCENT")
        self._grant_dot = make_dot_icon(7, "ACCENT_ALT")
        self._ratio_bar_img = make_ratio_bar(_RATIO_BAR_WIDTH, _RATIO_BAR_HEIGHT, 0.0, 0.0)

    def _build_ui(self) -> None:
        ui_fam = self._ui_font_family()

        # ═══ 1. 顶部工具栏 ═══
        header = ctk.CTkFrame(self.root, fg_color="transparent", height=40)
        header.pack(fill="x", padx=20, pady=(14, 12))
        header.pack_propagate(False)

        brand_left = ctk.CTkFrame(header, fg_color="transparent")
        brand_left.pack(side="left", anchor="center")

        if self._logo_img is not None:
            ctk.CTkLabel(
                brand_left, image=self._logo_img, text=""
            ).pack(side="left", padx=(0, 8))

        ctk.CTkLabel(
            brand_left,
            text="DeepSeek",
            font=ctk.CTkFont(family=self._fonts["display"], size=15, weight="bold"),
            text_color=COLORS["TEXT_PRIMARY"],
        ).pack(side="left")

        ctk.CTkLabel(
            brand_left,
            text="Balance",
            font=ctk.CTkFont(family=self._fonts["display"], size=12),
            text_color=COLORS["TEXT_MUTED"],
        ).pack(side="left", padx=(5, 0), pady=(1, 0))

        # 右侧控制组：统一垂直居中（设置 + 主题 + 中/EN 分段切换）
        controls_right = ctk.CTkFrame(header, fg_color="transparent")
        controls_right.pack(side="right", anchor="center")

        self._settings_btn = ctk.CTkButton(
            controls_right,
            text="",
            image=self._settings_icon,
            width=28,
            height=28,
            corner_radius=8,
            fg_color="transparent",
            hover_color=COLORS["BTN_GHOST_HOVER"],
            command=self.open_settings,
        )
        self._settings_btn.pack(side="right")

        theme_icon = self._sun_icon if self.config.theme == "dark" else self._moon_icon
        self._theme_btn = ctk.CTkButton(
            controls_right,
            text="",
            image=theme_icon,
            width=28,
            height=28,
            corner_radius=8,
            fg_color="transparent",
            hover_color=COLORS["BTN_GHOST_HOVER"],
            command=self.toggle_theme,
        )
        self._theme_btn.pack(side="right", padx=(0, 4))

        # 紧凑分段语言切换器（中 | EN）
        lang_seg = ctk.CTkFrame(
            controls_right,
            height=28,
            corner_radius=8,
            fg_color=COLORS["SURFACE_SUBTLE"],
            border_width=1,
            border_color=COLORS["BORDER"],
        )
        lang_seg.pack(side="right", padx=(0, 8))

        self._lang_zh_btn = ctk.CTkButton(
            lang_seg,
            text="中",
            width=28,
            height=22,
            corner_radius=6,
            fg_color="transparent",
            hover_color=COLORS["SURFACE_HOVER"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=self._fonts["ui"], size=11),
            command=lambda: self.set_language("zh"),
        )
        self._lang_zh_btn.pack(side="left", padx=(2, 1), pady=2)

        self._lang_en_btn = ctk.CTkButton(
            lang_seg,
            text="EN",
            width=30,
            height=22,
            corner_radius=6,
            fg_color="transparent",
            hover_color=COLORS["SURFACE_HOVER"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=self._fonts["ui_en"], size=10),
            command=lambda: self.set_language("en"),
        )
        self._lang_en_btn.pack(side="left", padx=(1, 2), pady=2)

        _HoverTooltip(
            self._lang_zh_btn,
            lambda: t(self.language, "tooltip_lang_zh"),
            lambda: self.config.theme,
            self._fonts["ui"],
        )
        _HoverTooltip(
            self._lang_en_btn,
            lambda: t(self.language, "tooltip_lang_en"),
            lambda: self.config.theme,
            self._fonts["ui"],
        )
        _HoverTooltip(
            self._theme_btn,
            lambda: t(
                self.language,
                "tooltip_theme_light" if self.config.theme == "dark" else "tooltip_theme_dark",
            ),
            lambda: self.config.theme,
            self._fonts["ui"],
        )
        _HoverTooltip(
            self._settings_btn,
            lambda: t(self.language, "tooltip_settings"),
            lambda: self.config.theme,
            self._fonts["ui"],
        )

        # ═══ 2. 一体化余额仪表卡片 ═══
        card = ctk.CTkFrame(
            self.root,
            corner_radius=16,
            fg_color=COLORS["SURFACE"],
            border_width=1,
            border_color=COLORS["BORDER"],
        )
        card.pack(fill="x", padx=20, pady=(0, 0))

        # ── 卡片顶行：标签 + 可点击币种切换胶囊 + 状态胶囊 ──
        card_top = ctk.CTkFrame(card, fg_color="transparent", height=26)
        card_top.pack(fill="x", padx=20, pady=(18, 0))

        self._hero_title_label = ctk.CTkLabel(
            card_top,
            text="",
            font=ctk.CTkFont(family=ui_fam, size=12),
            text_color=COLORS["TEXT_SECONDARY"],
        )
        self._hero_title_label.pack(side="left")

        self._status_pill = ctk.CTkFrame(
            card_top,
            height=26,
            corner_radius=13,
            fg_color=COLORS["STATUS_IDLE_BG"],
        )
        self._status_pill.pack(side="right")

        self._status_dot_label = ctk.CTkLabel(
            self._status_pill,
            text="",
            image=self._status_dots["idle"],
            width=7,
            height=22,
        )
        self._status_dot_label.pack(side="left", padx=(9, 4), pady=2)

        self._status_pill_label = ctk.CTkLabel(
            self._status_pill,
            text="",
            height=22,
            font=ctk.CTkFont(family=ui_fam, size=11, weight="bold"),
            text_color=COLORS["STATUS_IDLE_FG"],
        )
        self._status_pill_label.pack(side="left", padx=(0, 9), pady=2)

        # 币种切换胶囊（点击直接在 中文/CNY 与 英文/USD 之间切换）
        self._currency_btn = ctk.CTkButton(
            card_top,
            text="CNY",
            image=self._swap_icon,
            compound="right",
            width=60,
            height=26,
            corner_radius=8,
            fg_color=COLORS["CURRENCY_BG"],
            hover_color=COLORS["CURRENCY_HOVER"],
            border_width=1,
            border_color=COLORS["CURRENCY_BORDER"],
            text_color=COLORS["CURRENCY_FG"],
            font=ctk.CTkFont(family=self._fonts["mono"], size=10, weight="bold"),
            command=self.toggle_language,
        )
        self._currency_btn.pack(side="right", padx=(0, 6))

        _HoverTooltip(
            self._currency_btn,
            lambda: t(self.language, "tooltip_currency_toggle"),
            lambda: self.config.theme,
            self._fonts["ui"],
        )

        # ── 主余额大数字（整数粗体 + 小数精炼次级层级，支持点击复制）──
        self._balance_row = ctk.CTkFrame(card, fg_color="transparent", cursor="hand2")
        self._balance_row.pack(fill="x", padx=20, pady=(10, 0))

        self._symbol_label = ctk.CTkLabel(
            self._balance_row,
            text="¥",
            font=ctk.CTkFont(family=self._fonts["display"], size=22, weight="bold"),
            text_color=COLORS["TEXT_SECONDARY"],
            cursor="hand2",
        )
        self._symbol_label.pack(side="left", anchor="s", pady=(0, 5))

        self._total_int_label = ctk.CTkLabel(
            self._balance_row,
            text="—",
            font=ctk.CTkFont(family=self._fonts["display"], size=38, weight="bold"),
            text_color=COLORS["TEXT_PRIMARY"],
            cursor="hand2",
        )
        self._total_int_label.pack(side="left", padx=(3, 0), anchor="s")

        self._total_dec_label = ctk.CTkLabel(
            self._balance_row,
            text="",
            font=ctk.CTkFont(family=self._fonts["display"], size=23, weight="bold"),
            text_color=COLORS["TEXT_SECONDARY"],
            cursor="hand2",
        )
        self._total_dec_label.pack(side="left", anchor="s", pady=(0, 2))

        for w in (
            self._balance_row,
            self._symbol_label,
            self._total_int_label,
            self._total_dec_label,
        ):
            w.bind("<Button-1>", lambda _e: self._copy_balance())

        _HoverTooltip(
            self._total_int_label,
            lambda: t(self.language, "tooltip_copy_balance")
            if self._last_resolved is not None
            else "",
            lambda: self.config.theme,
            self._fonts["ui"],
        )

        # ── 单行币种来源 / 汇率换算副标题（定高防抖动）──
        self._source_label = ctk.CTkLabel(
            card,
            text="",
            font=ctk.CTkFont(family=ui_fam, size=11),
            text_color=COLORS["TEXT_MUTED"],
            anchor="w",
        )
        self._source_label.pack(fill="x", padx=20, pady=(3, 12))

        # ── 4× 超采样双段构成比例条 ──
        self._ratio_bar_label = ctk.CTkLabel(
            card,
            text="",
            image=self._ratio_bar_img,
            height=_RATIO_BAR_HEIGHT,
        )
        self._ratio_bar_label.pack(fill="x", padx=20, pady=(0, 16))

        # ── 卡片内部 1px 水平发丝分割线（使用原生 tk.Frame 确保 1px 精准渲染）──
        divider_color = color_for_mode("DIVIDER", self.config.theme)
        self._h_divider = tk.Frame(
            card,
            height=1,
            bg=divider_color,
            highlightthickness=0,
            bd=0,
        )
        self._h_divider.pack(fill="x", padx=20)

        # ── 集成双栏余额明细（充值 vs 赠金，内嵌 1px 垂直发丝分隔线）──
        breakdown = ctk.CTkFrame(card, fg_color="transparent")
        breakdown.pack(fill="x", padx=20, pady=(14, 18))
        breakdown.grid_columnconfigure(0, weight=1, uniform="split")
        breakdown.grid_columnconfigure(1, weight=0)
        breakdown.grid_columnconfigure(2, weight=1, uniform="split")

        self._recharge_value_var = ctk.StringVar(value="—")
        self._grant_value_var = ctk.StringVar(value="—")
        self._recharge_pct_var = ctk.StringVar(value="")
        self._grant_pct_var = ctk.StringVar(value="")

        self._recharge_title_label = self._build_breakdown_col(
            breakdown,
            column=0,
            dot_image=self._accent_dot,
            value_var=self._recharge_value_var,
            pct_var=self._recharge_pct_var,
            padx=(0, 14),
        )

        self._v_divider = tk.Frame(
            breakdown,
            width=1,
            height=46,
            bg=divider_color,
            highlightthickness=0,
            bd=0,
        )
        self._v_divider.grid(row=0, column=1, sticky="ns", pady=2)

        self._grant_title_label = self._build_breakdown_col(
            breakdown,
            column=2,
            dot_image=self._grant_dot,
            value_var=self._grant_value_var,
            pct_var=self._grant_pct_var,
            padx=(14, 0),
        )

        # ═══ 3. 底部元信息与可点击脱敏 Key 行 ═══
        meta_row = ctk.CTkFrame(self.root, fg_color="transparent")
        meta_row.pack(fill="x", padx=22, pady=(12, 0))

        self._meta_label = ctk.CTkLabel(
            meta_row,
            text="",
            font=ctk.CTkFont(family=ui_fam, size=11),
            text_color=COLORS["TEXT_MUTED"],
            anchor="w",
            justify="left",
            wraplength=240,
        )
        self._meta_label.pack(side="left", fill="x", expand=True)

        self._key_hint_btn = ctk.CTkButton(
            meta_row,
            text="",
            height=24,
            width=10,
            corner_radius=6,
            fg_color="transparent",
            hover_color=COLORS["BTN_GHOST_HOVER"],
            text_color=COLORS["TEXT_MUTED"],
            font=ctk.CTkFont(family=self._fonts["mono"], size=11),
            command=self.open_settings,
        )
        self._key_hint_btn.pack(side="right")

        _HoverTooltip(
            self._key_hint_btn,
            lambda: t(self.language, "tooltip_key_badge"),
            lambda: self.config.theme,
            self._fonts["ui"],
        )

        # ═══ 4. 品牌钴蓝全宽主操作按钮 ═══
        self._refresh_btn = ctk.CTkButton(
            self.root,
            text="",
            image=self._refresh_icon,
            compound="left",
            height=42,
            corner_radius=11,
            fg_color=COLORS["BTN_PRIMARY"],
            hover_color=COLORS["BTN_PRIMARY_HOVER"],
            text_color=COLORS["BTN_PRIMARY_TEXT"],
            text_color_disabled=COLORS["BTN_PRIMARY_TEXT_DISABLED"],
            font=ctk.CTkFont(family=ui_fam, size=13, weight="bold"),
            command=self.query_balance,
        )
        self._refresh_btn.pack(fill="x", padx=20, pady=(12, 20))

    def _build_breakdown_col(
        self,
        parent: ctk.CTkFrame,
        column: int,
        dot_image: ctk.CTkImage,
        value_var: ctk.StringVar,
        pct_var: ctk.StringVar,
        padx: tuple[int, int],
    ) -> ctk.CTkLabel:
        col = ctk.CTkFrame(parent, fg_color="transparent")
        col.grid(row=0, column=column, sticky="ew", padx=padx)

        top = ctk.CTkFrame(col, fg_color="transparent")
        top.pack(fill="x")

        ctk.CTkLabel(top, text="", image=dot_image, width=7).pack(side="left", padx=(0, 6))

        title_label = ctk.CTkLabel(
            top,
            text="",
            font=ctk.CTkFont(family=self._ui_font_family(), size=11),
            text_color=COLORS["TEXT_SECONDARY"],
        )
        title_label.pack(side="left")

        ctk.CTkLabel(
            top,
            textvariable=pct_var,
            font=ctk.CTkFont(family=self._fonts["mono"], size=10),
            text_color=COLORS["TEXT_MUTED"],
            anchor="e",
        ).pack(side="right")

        ctk.CTkLabel(
            col,
            textvariable=value_var,
            font=ctk.CTkFont(family=self._fonts["display"], size=18, weight="bold"),
            text_color=COLORS["TEXT_PRIMARY"],
            anchor="w",
        ).pack(fill="x", pady=(6, 0))

        return title_label

    def _bind_shortcuts(self) -> None:
        self.root.bind("<F5>", lambda _e: self.query_balance())
        self.root.bind("<Control-r>", lambda _e: self.query_balance())
        self.root.bind("<Control-R>", lambda _e: self.query_balance())
        self.root.bind("<Control-comma>", lambda _e: self.open_settings())
        self.root.bind("<Control-l>", lambda _e: self.toggle_language())
        self.root.bind("<Control-L>", lambda _e: self.toggle_language())

    # ── 语言与币种联动控制 ──────────────────────────────
    def toggle_language(self) -> None:
        """在中文版（CNY ¥）与英文版（USD $）之间一键切换。"""
        next_lang = "en" if self.language == "zh" else "zh"
        self.set_language(next_lang)

    def set_language(self, language: str, persist: bool = True) -> None:
        """切换应用界面语言与对应计量货币单位，并即时重绘所有文案与金额。"""
        normalized = normalize_language(language)
        changed = normalized != self.config.language
        self.config.language = normalized
        if persist and changed:
            self.config_store.save(self.config)

        self._apply_language_ui()
        if self._last_response is not None:
            self.render_balance(self._last_response, update_timestamp=False)
            if self._last_resolved and self._last_resolved.is_converted:
                self._ensure_live_fx_rate()

    def _apply_language_ui(self) -> None:
        lang = self.language
        ui_fam = self._ui_font_family()
        is_zh = lang == "zh"
        target_currency = language_currency(lang)
        symbol = "¥" if target_currency == "CNY" else "$"

        # 顶部中/EN 分段按钮激活态
        self._lang_zh_btn.configure(
            fg_color=COLORS["SEGMENT_ACTIVE_BG"] if is_zh else "transparent",
            hover_color=COLORS["SEGMENT_ACTIVE_BG"] if is_zh else COLORS["SURFACE_HOVER"],
            text_color=COLORS["SEGMENT_ACTIVE_FG"] if is_zh else COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(
                family=self._fonts["ui"],
                size=11,
                weight="bold" if is_zh else "normal",
            ),
        )
        self._lang_en_btn.configure(
            fg_color=COLORS["SEGMENT_ACTIVE_BG"] if not is_zh else "transparent",
            hover_color=COLORS["SEGMENT_ACTIVE_BG"] if not is_zh else COLORS["SURFACE_HOVER"],
            text_color=COLORS["SEGMENT_ACTIVE_FG"] if not is_zh else COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(
                family=self._fonts["ui_en"],
                size=10,
                weight="bold" if not is_zh else "normal",
            ),
        )

        # 卡片标题与明细列标题
        self._hero_title_label.configure(
            text=t(lang, "available_balance"),
            font=ctk.CTkFont(family=ui_fam, size=12),
        )
        self._recharge_title_label.configure(
            text=t(lang, "topped_up_balance"),
            font=ctk.CTkFont(family=ui_fam, size=11),
        )
        self._grant_title_label.configure(
            text=t(lang, "granted_balance"),
            font=ctk.CTkFont(family=ui_fam, size=11),
        )
        self._currency_btn.configure(text=target_currency)
        if self._last_response is None:
            self._symbol_label.configure(text=symbol)

        # 状态胶囊
        status_key, variant = self._status_state
        self._set_status_pill(status_key, variant)

        # 副标题、元信息与操作按钮
        self._source_label.configure(font=ctk.CTkFont(family=ui_fam, size=11))
        self._meta_label.configure(font=ctk.CTkFont(family=ui_fam, size=11))
        self._refresh_btn.configure(font=ctk.CTkFont(family=ui_fam, size=13, weight="bold"))

        if self._last_response is None:
            if self.config.api_key:
                self._source_label.configure(text=t(lang, "source_ready"))
            else:
                self._source_label.configure(text=t(lang, "source_unconfigured"))

        if self._is_loading:
            self._set_meta_text(t(lang, "meta_connecting"), error=False)
        elif self._last_error is not None:
            self._set_meta_text(self._last_error.localized(lang), error=True)
        elif self._last_updated_time is not None:
            self._set_meta_text(t(lang, "meta_updated", time=self._last_updated_time), error=False)
        elif not self.config.api_key:
            self._set_meta_text(t(lang, "meta_configure_hint"), error=False)
        else:
            self._set_meta_text(t(lang, "meta_waiting"), error=False)

        self._sync_key_hint()
        self._sync_primary_button()

    def _sync_primary_button(self) -> None:
        lang = self.language
        if self._is_loading:
            self._refresh_btn.configure(
                text=t(lang, "btn_refreshing"),
                image=self._refresh_icon,
                state="disabled",
                fg_color=COLORS["BTN_PRIMARY_DISABLED"],
            )
            return

        if not self.config.api_key:
            self._refresh_btn.configure(
                text=t(lang, "btn_setup_key"),
                image=self._key_icon,
                state="normal",
                fg_color=COLORS["BTN_PRIMARY"],
            )
            return

        btn_key = "btn_retry" if self._last_error is not None else "btn_refresh"
        self._refresh_btn.configure(
            text=t(lang, btn_key),
            image=self._refresh_icon,
            state="normal",
            fg_color=COLORS["BTN_PRIMARY"],
        )

    # ── 主题与配置操作 ─────────────────────────────────
    def toggle_theme(self) -> None:
        """在深色（Obsidian Dark）与浅色（Alabaster Light）主题之间切换。"""
        next_mode = "light" if self.config.theme == "dark" else "dark"
        self.set_theme(next_mode)

    def set_theme(self, mode: str) -> None:
        """应用并持久化指定主题模式。"""
        if mode not in ("dark", "light"):
            return
        self.config.theme = mode
        ctk.set_appearance_mode(mode)
        self._theme_btn.configure(
            image=self._sun_icon if mode == "dark" else self._moon_icon
        )
        divider_color = color_for_mode("DIVIDER", mode)
        self._h_divider.configure(bg=divider_color)
        self._v_divider.configure(bg=divider_color)
        apply_windows_titlebar(self.root, mode)
        self.config_store.save(self.config)

    def _sync_key_hint(self) -> None:
        self._key_hint_btn.configure(
            text=mask_api_key(self.config.api_key, language=self.language)
        )

    def open_settings(self) -> None:
        """打开 API Key 与语言设置弹窗（避免重复弹出多个窗口）。"""
        if self._settings_dialog is not None and self._settings_dialog.winfo_exists():
            self._settings_dialog.focus_force()
            return
        self._settings_dialog = SettingsDialog(
            parent=self.root,
            api_key=self.config.api_key,
            save_enabled=self.config.save_enabled,
            theme_mode=self.config.theme,
            language=self.language,
            fonts=self._fonts,
            on_save=self._on_settings_save,
        )

    def _on_settings_save(self, key: str, save_enabled: bool, language: str) -> None:
        prev_key = self.config.api_key
        self.config.api_key = key
        self.config.save_enabled = save_enabled
        self.config.language = normalize_language(language)
        self.config_store.save(self.config)

        self._apply_language_ui()
        if key:
            if key != prev_key or self._last_response is None:
                self.query_balance()
            elif self._last_response is not None:
                self.render_balance(self._last_response, update_timestamp=False)
        else:
            self._reset_display()
            self._apply_unconfigured_state()

    def _apply_unconfigured_state(self) -> None:
        self._last_error = None
        self._last_updated_time = None
        self._set_status_pill("status_unconfigured", "idle")
        self._source_label.configure(text=t(self.language, "source_unconfigured"))
        self._set_meta_text(t(self.language, "meta_configure_hint"), error=False)
        self._sync_primary_button()

    # ── 实时汇率获取（静默后台更新，永不阻塞余额展示）────────
    def _ensure_live_fx_rate(self) -> None:
        if self._fx_fetched_this_session or self._fx_fetching:
            return
        self._fx_fetching = True
        threading.Thread(target=self._fx_worker, daemon=True).start()

    def _fx_worker(self) -> None:
        rate = fetch_usd_to_cny_rate()
        try:
            if self.root.winfo_exists():
                self.root.after(0, lambda r=rate: self._on_fx_result(r))
        except Exception:
            pass

    def _on_fx_result(self, rate: float | None) -> None:
        self._fx_fetching = False
        if rate is None:
            return
        self._fx_fetched_this_session = True
        changed = abs(rate - self._usd_cny_rate) >= 0.0005
        self._usd_cny_rate = rate
        self.config.usd_cny_rate = rate
        try:
            self.config_store.save(self.config)
        except Exception:
            pass
        if changed and self._last_response is not None and self._last_resolved is not None:
            if self._last_resolved.is_converted:
                self.render_balance(self._last_response, update_timestamp=False)

    # ── 余额查询与渲染 ─────────────────────────────────
    def query_balance(self) -> None:
        """异步触发余额查询。"""
        if self._is_loading:
            return
        if not self.config.api_key:
            self.open_settings()
            return

        self._last_error = None
        self._set_loading(True)
        key = self.config.api_key
        threading.Thread(
            target=self._fetch_worker,
            args=(key,),
            daemon=True,
        ).start()

    def _fetch_worker(self, api_key: str) -> None:
        try:
            response = self.api_client.fetch_balance(api_key)
            if self.root.winfo_exists():
                self.root.after(0, lambda r=response: self._on_fetch_success(r))
        except BalanceAPIError as exc:
            err = exc
            if self.root.winfo_exists():
                self.root.after(0, lambda e=err: self._on_fetch_error(e))
        except Exception as exc:
            err = BalanceAPIError(
                t(DEFAULT_LANGUAGE, "err_unknown", detail=str(exc)),
                error_key="err_unknown",
                params={"detail": str(exc)},
            )
            if self.root.winfo_exists():
                self.root.after(0, lambda e=err: self._on_fetch_error(e))
        finally:
            if self.root.winfo_exists():
                self.root.after(0, lambda: self._set_loading(False))

    def _set_loading(self, loading: bool) -> None:
        self._is_loading = loading
        if loading:
            self._set_status_pill("status_loading", "loading")
            self._set_meta_text(t(self.language, "meta_connecting"), error=False)
        self._sync_primary_button()

    def _on_fetch_success(self, response: BalanceResponse) -> None:
        self._last_error = None
        self._last_response = response
        self.render_balance(response, update_timestamp=True)
        if self._last_resolved and self._last_resolved.is_converted:
            self._ensure_live_fx_rate()

    def render_balance(
        self,
        response: BalanceResponse,
        *,
        update_timestamp: bool = True,
    ) -> None:
        """按当前语言对应币种（zh->CNY, en->USD）渲染余额仪表卡片。"""
        self._last_response = response
        target_currency = language_currency(self.language)
        resolved = resolve_balance_for_currency(
            response,
            target_currency=target_currency,
            usd_to_cny_rate=self._usd_cny_rate,
        )
        self._last_resolved = resolved

        self._currency_btn.configure(text=resolved.currency)
        self._symbol_label.configure(text=resolved.symbol)

        int_part, dec_part = _split_amount_parts(resolved.total_balance)
        # 超大金额自适应字号，防止溢出卡片宽度
        int_size = 38 if len(int_part) <= 7 else (32 if len(int_part) <= 10 else 26)
        dec_size = 23 if int_size >= 38 else 19
        self._total_int_label.configure(
            text=int_part,
            font=ctk.CTkFont(family=self._fonts["display"], size=int_size, weight="bold"),
        )
        self._total_dec_label.configure(
            text=dec_part,
            font=ctk.CTkFont(family=self._fonts["display"], size=dec_size, weight="bold"),
        )

        if resolved.is_converted:
            self._source_label.configure(
                text=t(self.language, "source_converted", rate=resolved.exchange_rate)
            )
        else:
            self._source_label.configure(
                text=t(self.language, "source_native", currency=resolved.currency)
            )

        self._recharge_value_var.set(
            f"{resolved.symbol} {_format_compact_amount(resolved.topped_up_balance)}"
        )
        self._grant_value_var.set(
            f"{resolved.symbol} {_format_compact_amount(resolved.granted_balance)}"
        )

        if response.is_available:
            self._set_status_pill("status_ok", "ok")
        else:
            self._set_status_pill("status_unavailable", "err")

        # 使用源数据浮点数计算比例，避免汇率四舍五入造成占比微漂
        ratio_src = next(
            (
                item
                for item in response.balance_infos
                if item.currency.strip().upper() == resolved.source_currency
            ),
            response.balance_infos[0],
        )
        self._update_ratio_bar(ratio_src.topped_up_float, ratio_src.granted_float)

        if update_timestamp:
            self._last_updated_time = datetime.now().strftime("%H:%M:%S")
        if self._last_updated_time:
            self._set_meta_text(
                t(self.language, "meta_updated", time=self._last_updated_time),
                error=False,
            )
        self._sync_primary_button()

    def _update_ratio_bar(self, topped_up: float, granted: float) -> None:
        combined = topped_up + granted
        if combined <= 0:
            self._ratio_bar_img = make_ratio_bar(
                _RATIO_BAR_WIDTH, _RATIO_BAR_HEIGHT, 0.0, 0.0
            )
            self._ratio_bar_label.configure(image=self._ratio_bar_img)
            self._recharge_pct_var.set("")
            self._grant_pct_var.set("")
            return

        r_ratio = topped_up / combined
        g_ratio = granted / combined
        self._ratio_bar_img = make_ratio_bar(
            _RATIO_BAR_WIDTH, _RATIO_BAR_HEIGHT, r_ratio, g_ratio
        )
        self._ratio_bar_label.configure(image=self._ratio_bar_img)

        r_pct = round(r_ratio * 100)
        g_pct = 100 - r_pct
        self._recharge_pct_var.set(f"{r_pct}%")
        self._grant_pct_var.set(f"{g_pct}%")

    def _copy_balance(self) -> None:
        """一键复制当前显示的余额金额至系统剪贴板。"""
        if self._last_resolved is None:
            return
        amount = f"{self._last_resolved.symbol}{_format_compact_amount(self._last_resolved.total_balance)}"
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(amount)
            self.root.update_idletasks()
        except Exception:
            return

        if self._copy_feedback_after is not None:
            try:
                self.root.after_cancel(self._copy_feedback_after)
            except Exception:
                pass
        self._set_meta_text(t(self.language, "meta_copied", amount=amount), error=False)
        self._copy_feedback_after = self.root.after(2000, self._restore_meta_after_copy)

    def _restore_meta_after_copy(self) -> None:
        self._copy_feedback_after = None
        if self._is_loading:
            return
        if self._last_error is not None:
            self._set_meta_text(self._last_error.localized(self.language), error=True)
        elif self._last_updated_time is not None:
            self._set_meta_text(
                t(self.language, "meta_updated", time=self._last_updated_time),
                error=False,
            )

    def _on_fetch_error(self, error: BalanceAPIError) -> None:
        self._last_error = error
        self._set_status_pill("status_error", "err")
        self._set_meta_text(error.localized(self.language), error=True)
        self._sync_primary_button()

    def _reset_display(self) -> None:
        self._last_response = None
        self._last_resolved = None
        self._last_error = None
        self._last_updated_time = None
        target_currency = language_currency(self.language)
        self._currency_btn.configure(text=target_currency)
        self._symbol_label.configure(text="¥" if target_currency == "CNY" else "$")
        self._total_int_label.configure(
            text="—",
            font=ctk.CTkFont(family=self._fonts["display"], size=38, weight="bold"),
        )
        self._total_dec_label.configure(text="")
        self._recharge_value_var.set("—")
        self._grant_value_var.set("—")
        self._recharge_pct_var.set("")
        self._grant_pct_var.set("")
        self._update_ratio_bar(0.0, 0.0)

    def _set_status_pill(self, text_key: str, variant: str) -> None:
        self._status_state = (text_key, variant)
        styles = {
            "ok": (COLORS["STATUS_OK_BG"], COLORS["STATUS_OK_FG"]),
            "err": (COLORS["STATUS_ERR_BG"], COLORS["STATUS_ERR_FG"]),
            "loading": (COLORS["STATUS_LOAD_BG"], COLORS["STATUS_LOAD_FG"]),
            "idle": (COLORS["STATUS_IDLE_BG"], COLORS["STATUS_IDLE_FG"]),
        }
        bg, fg = styles.get(variant, styles["idle"])
        dot = self._status_dots.get(variant, self._status_dots["idle"])
        self._status_pill.configure(fg_color=bg)
        self._status_dot_label.configure(image=dot)
        self._status_pill_label.configure(
            text=t(self.language, text_key),
            text_color=fg,
            font=ctk.CTkFont(family=self._ui_font_family(), size=11, weight="bold"),
        )

    def _set_meta_text(self, text: str, error: bool) -> None:
        self._meta_label.configure(
            text=text,
            text_color=COLORS["STATUS_ERR_FG"] if error else COLORS["TEXT_MUTED"],
        )

    def run(self) -> None:
        """启动 Tk 事件循环。"""
        self.root.mainloop()
