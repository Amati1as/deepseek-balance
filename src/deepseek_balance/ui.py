"""DeepSeek Balance 极简桌面界面。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
import threading
from typing import Callable

import customtkinter as ctk

from . import __version__
from .api import BalanceAPIError, BalanceResponse, CurrencyBalance, DeepSeekBalanceClient
from .config import AppConfig, ConfigStore, mask_api_key
from .icons import (
    load_brand_logo,
    make_eye_icon,
    make_moon_icon,
    make_refresh_icon,
    make_settings_icon,
    make_sun_icon,
)
from .runtime import get_assets_dir, set_windows_app_id
from .theme import COLORS, apply_windows_titlebar, resolve_fonts

ASSETS_DIR = get_assets_dir()
ICON_PATH = ASSETS_DIR / "deepseek_balance.ico"
LOGO_PATH = ASSETS_DIR / "logo.png"


def _apply_window_icon(window: ctk.CTk | ctk.CTkToplevel) -> None:
    """安全应用 .ico 窗口图标（兼容 CustomTkinter 的延时默认图标覆盖）。"""
    if not ICON_PATH.exists():
        return
    try:
        window.iconbitmap(str(ICON_PATH))
    except Exception:
        pass


class SettingsDialog(ctk.CTkToplevel):
    """API Key 配置弹窗。"""

    def __init__(
        self,
        parent: ctk.CTk,
        api_key: str,
        save_enabled: bool,
        theme_mode: str,
        fonts: dict[str, str],
        on_save: Callable[[str, bool], None],
    ) -> None:
        super().__init__(parent)
        self._on_save = on_save
        self._fonts = fonts
        self._key_visible = False

        self.title("API Key 设置")
        self.resizable(False, False)
        self.configure(fg_color=COLORS["BG"])
        self.attributes("-topmost", True)

        w, h = 420, 276
        px = parent.winfo_x()
        py = parent.winfo_y()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = px + (pw - w) // 2
        y = py + (ph - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")

        self._eye_open_icon = make_eye_icon(16, visible=True)
        self._eye_closed_icon = make_eye_icon(16, visible=False)

        self._build_ui(api_key, save_enabled)
        apply_windows_titlebar(self, theme_mode)
        self.after(250, lambda: _apply_window_icon(self))

        self.grab_set()
        self.bind("<Return>", lambda _e: self._handle_save())
        self.bind("<Escape>", lambda _e: self.destroy())
        self.after(80, self._entry.focus_set)

    def _build_ui(self, api_key: str, save_enabled: bool) -> None:
        container = ctk.CTkFrame(self, fg_color="transparent")
        container.pack(fill="both", expand=True, padx=24, pady=20)

        title_row = ctk.CTkFrame(container, fg_color="transparent")
        title_row.pack(fill="x")

        ctk.CTkLabel(
            title_row,
            text="API Key 设置",
            font=ctk.CTkFont(family=self._fonts["ui"], size=16, weight="bold"),
            text_color=COLORS["TEXT_PRIMARY"],
            anchor="w",
        ).pack(side="left")

        ctk.CTkLabel(
            title_row,
            text=f"v{__version__}",
            font=ctk.CTkFont(family=self._fonts["mono"], size=11),
            text_color=COLORS["TEXT_MUTED"],
            anchor="e",
        ).pack(side="right", pady=(3, 0))

        ctk.CTkLabel(
            container,
            text="密钥仅在本机安全存储，不会上传至任何第三方服务",
            font=ctk.CTkFont(family=self._fonts["ui"], size=11),
            text_color=COLORS["TEXT_SECONDARY"],
            anchor="w",
        ).pack(fill="x", pady=(4, 16))

        # ── 带显隐切换按钮的圆角输入容器 ──
        input_box = ctk.CTkFrame(
            container,
            height=42,
            corner_radius=10,
            fg_color=COLORS["INPUT_BG"],
            border_width=1,
            border_color=COLORS["BORDER_STRONG"],
        )
        input_box.pack(fill="x")
        input_box.pack_propagate(False)

        self._entry_var = ctk.StringVar(value=api_key)
        self._entry = ctk.CTkEntry(
            input_box,
            textvariable=self._entry_var,
            show="•",
            placeholder_text="sk-...",
            border_width=0,
            fg_color="transparent",
            text_color=COLORS["TEXT_PRIMARY"],
            placeholder_text_color=COLORS["TEXT_MUTED"],
            font=ctk.CTkFont(family=self._fonts["mono"], size=12),
        )
        self._entry.pack(side="left", fill="both", expand=True, padx=(10, 4), pady=4)

        self._eye_btn = ctk.CTkButton(
            input_box,
            text="",
            image=self._eye_closed_icon,
            width=30,
            height=30,
            corner_radius=7,
            fg_color="transparent",
            hover_color=COLORS["BTN_GHOST_HOVER"],
            command=self._toggle_visibility,
        )
        self._eye_btn.pack(side="right", padx=(0, 6))

        # ── 记住密钥选项 ──
        self._save_var = ctk.BooleanVar(value=save_enabled)
        remember_text = (
            "记住 API Key（Windows DPAPI 本机加密）"
            if sys.platform == "win32"
            else "记住 API Key（本机安全保存）"
        )
        ctk.CTkCheckBox(
            container,
            text=remember_text,
            variable=self._save_var,
            checkbox_width=18,
            checkbox_height=18,
            corner_radius=5,
            border_width=1,
            border_color=COLORS["BORDER_STRONG"],
            fg_color=COLORS["ACCENT"],
            hover_color=COLORS["ACCENT_ALT"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=self._fonts["ui"], size=12),
        ).pack(anchor="w", pady=(14, 0))

        # ── 底部操作栏 ──
        footer = ctk.CTkFrame(container, fg_color="transparent")
        footer.pack(fill="x", side="bottom", pady=(18, 0))

        if api_key:
            ctk.CTkButton(
                footer,
                text="清除密钥",
                width=74,
                height=34,
                corner_radius=9,
                fg_color="transparent",
                hover_color=COLORS["STATUS_ERR_BG"],
                text_color=COLORS["STATUS_ERR_FG"],
                font=ctk.CTkFont(family=self._fonts["ui"], size=12),
                command=self._handle_clear,
            ).pack(side="left")

        ctk.CTkButton(
            footer,
            text="保存",
            width=92,
            height=34,
            corner_radius=9,
            fg_color=COLORS["BTN_PRIMARY"],
            hover_color=COLORS["BTN_PRIMARY_HOVER"],
            text_color=COLORS["BTN_PRIMARY_TEXT"],
            font=ctk.CTkFont(family=self._fonts["ui"], size=12, weight="bold"),
            command=self._handle_save,
        ).pack(side="right")

        ctk.CTkButton(
            footer,
            text="取消",
            width=76,
            height=34,
            corner_radius=9,
            fg_color="transparent",
            border_width=1,
            border_color=COLORS["BORDER_STRONG"],
            hover_color=COLORS["BTN_GHOST_HOVER"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=self._fonts["ui"], size=12),
            command=self.destroy,
        ).pack(side="right", padx=(0, 8))

    def _toggle_visibility(self) -> None:
        self._key_visible = not self._key_visible
        self._entry.configure(show="" if self._key_visible else "•")
        self._eye_btn.configure(
            image=self._eye_open_icon if self._key_visible else self._eye_closed_icon
        )

    def _handle_clear(self) -> None:
        self._on_save("", False)
        self.destroy()

    def _handle_save(self) -> None:
        key = self._entry_var.get().strip()
        self._on_save(key, self._save_var.get())
        self.destroy()


class DeepSeekBalanceApp:
    """DeepSeek 极简桌面余额查询主窗口。"""

    def __init__(
        self,
        config_store: ConfigStore | None = None,
        api_client: DeepSeekBalanceClient | None = None,
        auto_start: bool = True,
    ) -> None:
        self.config_store = config_store or ConfigStore()
        self.api_client = api_client or DeepSeekBalanceClient()
        self.config: AppConfig = self.config_store.load()

        set_windows_app_id()
        ctk.set_appearance_mode(self.config.theme)
        ctk.set_default_color_theme("blue")

        self.root = ctk.CTk()
        self.root.title("DeepSeek Balance")
        self.root.resizable(False, False)
        self.root.configure(fg_color=COLORS["BG"])
        _apply_window_icon(self.root)

        win_w, win_h = 384, 416
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        x = max(0, (sw - win_w) // 2)
        y = max(0, (sh - win_h) // 2)
        self.root.geometry(f"{win_w}x{win_h}+{x}+{y}")

        self._fonts = resolve_fonts(self.root)
        self._is_loading = False
        self._last_response: BalanceResponse | None = None
        self._currency_index = 0
        self._settings_dialog: SettingsDialog | None = None

        self._load_icons()
        self._build_ui()
        self._bind_shortcuts()
        apply_windows_titlebar(self.root, self.config.theme)
        self._sync_key_hint()

        if auto_start:
            if self.config.api_key:
                self.root.after(220, self.query_balance)
            else:
                self._set_status_pill("未配置", "idle")
                self.root.after(320, self.open_settings)

    def _load_icons(self) -> None:
        self._logo_img = load_brand_logo(LOGO_PATH, height=22)
        self._settings_icon = make_settings_icon(16)
        self._sun_icon = make_sun_icon(16)
        self._moon_icon = make_moon_icon(16)
        self._refresh_icon = make_refresh_icon(14)

    def _build_ui(self) -> None:
        # ═══ 1. 极简顶栏 ═══
        header = ctk.CTkFrame(self.root, fg_color="transparent", height=48)
        header.pack(fill="x", padx=22, pady=(14, 6))
        header.pack_propagate(False)

        brand_left = ctk.CTkFrame(header, fg_color="transparent")
        brand_left.pack(side="left", fill="y")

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
        ).pack(side="left", padx=(6, 0), pady=(2, 0))

        self._settings_btn = ctk.CTkButton(
            header,
            text="",
            image=self._settings_icon,
            width=30,
            height=30,
            corner_radius=8,
            fg_color="transparent",
            hover_color=COLORS["BTN_GHOST_HOVER"],
            command=self.open_settings,
        )
        self._settings_btn.pack(side="right")

        theme_icon = self._sun_icon if self.config.theme == "dark" else self._moon_icon
        self._theme_btn = ctk.CTkButton(
            header,
            text="",
            image=theme_icon,
            width=30,
            height=30,
            corner_radius=8,
            fg_color="transparent",
            hover_color=COLORS["BTN_GHOST_HOVER"],
            command=self.toggle_theme,
        )
        self._theme_btn.pack(side="right", padx=(0, 4))

        # ═══ 2. 主余额 Hero 卡片 ═══
        hero = ctk.CTkFrame(
            self.root,
            corner_radius=16,
            fg_color=COLORS["SURFACE"],
            border_width=1,
            border_color=COLORS["BORDER"],
        )
        hero.pack(fill="x", padx=22, pady=(2, 0))

        hero_top = ctk.CTkFrame(hero, fg_color="transparent")
        hero_top.pack(fill="x", padx=18, pady=(15, 0))

        ctk.CTkLabel(
            hero_top,
            text="可用总余额",
            font=ctk.CTkFont(family=self._fonts["ui"], size=12),
            text_color=COLORS["TEXT_SECONDARY"],
        ).pack(side="left")

        # 右侧：状态胶囊 + 币种切换胶囊
        self._status_pill = ctk.CTkFrame(
            hero_top,
            height=22,
            corner_radius=11,
            fg_color=COLORS["STATUS_IDLE_BG"],
        )
        self._status_pill.pack(side="right")
        self._status_pill_label = ctk.CTkLabel(
            self._status_pill,
            text="● 就绪",
            font=ctk.CTkFont(family=self._fonts["ui"], size=10, weight="bold"),
            text_color=COLORS["STATUS_IDLE_FG"],
        )
        self._status_pill_label.pack(padx=9, pady=2)

        self._currency_btn = ctk.CTkButton(
            hero_top,
            text="CNY",
            width=40,
            height=22,
            corner_radius=6,
            fg_color=COLORS["STATUS_IDLE_BG"],
            hover_color=COLORS["BTN_GHOST_HOVER"],
            text_color=COLORS["TEXT_SECONDARY"],
            font=ctk.CTkFont(family=self._fonts["mono"], size=10, weight="bold"),
            command=self._cycle_currency,
        )
        self._currency_btn.pack(side="right", padx=(0, 6))

        # 大字号余额数字行
        balance_row = ctk.CTkFrame(hero, fg_color="transparent")
        balance_row.pack(fill="x", padx=18, pady=(8, 14))

        self._symbol_label = ctk.CTkLabel(
            balance_row,
            text="¥",
            font=ctk.CTkFont(family=self._fonts["display"], size=21, weight="bold"),
            text_color=COLORS["TEXT_SECONDARY"],
        )
        self._symbol_label.pack(side="left", anchor="s", pady=(0, 5))

        self._total_label = ctk.CTkLabel(
            balance_row,
            text="—",
            font=ctk.CTkFont(family=self._fonts["display"], size=36, weight="bold"),
            text_color=COLORS["TEXT_PRIMARY"],
        )
        self._total_label.pack(side="left", padx=(5, 0))

        # 极细余额构成比例条（充值 vs 赠金）
        self._ratio_track = ctk.CTkFrame(
            hero,
            height=5,
            corner_radius=3,
            fg_color=COLORS["BORDER"],
        )
        self._ratio_track.pack(fill="x", padx=18, pady=(0, 16))
        self._ratio_track.pack_propagate(False)

        self._recharge_bar = ctk.CTkFrame(
            self._ratio_track,
            height=5,
            corner_radius=3,
            fg_color=COLORS["ACCENT"],
        )
        self._grant_bar = ctk.CTkFrame(
            self._ratio_track,
            height=5,
            corner_radius=3,
            fg_color=COLORS["ACCENT_ALT"],
        )

        # ═══ 3. 双栏明细卡片（充值 / 赠金） ═══
        cards = ctk.CTkFrame(self.root, fg_color="transparent")
        cards.pack(fill="x", padx=22, pady=(10, 0))
        cards.grid_columnconfigure((0, 1), weight=1, uniform="metric")

        self._recharge_value_var = ctk.StringVar(value="—")
        self._grant_value_var = ctk.StringVar(value="—")

        self._make_metric_card(
            cards,
            column=0,
            title="充值余额",
            dot_color=COLORS["ACCENT"],
            value_var=self._recharge_value_var,
        )
        self._make_metric_card(
            cards,
            column=1,
            title="赠金余额",
            dot_color=COLORS["ACCENT_ALT"],
            value_var=self._grant_value_var,
        )

        # ═══ 4. 底部状态与脱敏 Key 信息行 ═══
        meta_row = ctk.CTkFrame(self.root, fg_color="transparent")
        meta_row.pack(fill="x", padx=24, pady=(12, 0))

        self._meta_label = ctk.CTkLabel(
            meta_row,
            text="等待查询",
            font=ctk.CTkFont(family=self._fonts["ui"], size=11),
            text_color=COLORS["TEXT_MUTED"],
            anchor="w",
        )
        self._meta_label.pack(side="left", fill="x", expand=True)

        self._key_hint_label = ctk.CTkLabel(
            meta_row,
            text="未配置 Key",
            font=ctk.CTkFont(family=self._fonts["mono"], size=11),
            text_color=COLORS["TEXT_MUTED"],
            anchor="e",
        )
        self._key_hint_label.pack(side="right")

        # ═══ 5. 高对比全宽主操作按钮 ═══
        self._refresh_btn = ctk.CTkButton(
            self.root,
            text=" 刷新余额",
            image=self._refresh_icon,
            compound="left",
            height=40,
            corner_radius=11,
            fg_color=COLORS["BTN_PRIMARY"],
            hover_color=COLORS["BTN_PRIMARY_HOVER"],
            text_color=COLORS["BTN_PRIMARY_TEXT"],
            font=ctk.CTkFont(family=self._fonts["ui"], size=13, weight="bold"),
            command=self.query_balance,
        )
        self._refresh_btn.pack(fill="x", padx=22, pady=(12, 18))

    def _make_metric_card(
        self,
        parent: ctk.CTkFrame,
        column: int,
        title: str,
        dot_color: tuple[str, str],
        value_var: ctk.StringVar,
    ) -> None:
        card = ctk.CTkFrame(
            parent,
            height=78,
            corner_radius=14,
            fg_color=COLORS["SURFACE"],
            border_width=1,
            border_color=COLORS["BORDER"],
        )
        card.grid(
            row=0,
            column=column,
            sticky="ew",
            padx=(0, 5) if column == 0 else (5, 0),
        )
        card.pack_propagate(False)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=14, pady=(13, 0))

        dot = ctk.CTkFrame(top, width=7, height=7, corner_radius=4, fg_color=dot_color)
        dot.pack(side="left", pady=(1, 0))

        ctk.CTkLabel(
            top,
            text=title,
            font=ctk.CTkFont(family=self._fonts["ui"], size=11),
            text_color=COLORS["TEXT_SECONDARY"],
        ).pack(side="left", padx=(6, 0))

        ctk.CTkLabel(
            card,
            textvariable=value_var,
            font=ctk.CTkFont(family=self._fonts["display"], size=17, weight="bold"),
            text_color=COLORS["TEXT_PRIMARY"],
            anchor="w",
        ).pack(fill="x", padx=14, pady=(5, 0))

    def _bind_shortcuts(self) -> None:
        self.root.bind("<F5>", lambda _e: self.query_balance())
        self.root.bind("<Control-r>", lambda _e: self.query_balance())
        self.root.bind("<Control-R>", lambda _e: self.query_balance())
        self.root.bind("<Control-comma>", lambda _e: self.open_settings())

    # ── 主题与配置操作 ─────────────────────────────────
    def toggle_theme(self) -> None:
        """在深色（Obsidian Dark）与浅色（Swiss Alabaster）主题之间切换。"""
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
        apply_windows_titlebar(self.root, mode)
        self.config_store.save(self.config)

    def _sync_key_hint(self) -> None:
        self._key_hint_label.configure(text=mask_api_key(self.config.api_key))

    def open_settings(self) -> None:
        """打开 API Key 配置弹窗（避免重复弹出多个窗口）。"""
        if self._settings_dialog is not None and self._settings_dialog.winfo_exists():
            self._settings_dialog.focus_force()
            return
        self._settings_dialog = SettingsDialog(
            parent=self.root,
            api_key=self.config.api_key,
            save_enabled=self.config.save_enabled,
            theme_mode=self.config.theme,
            fonts=self._fonts,
            on_save=self._on_settings_save,
        )

    def _on_settings_save(self, key: str, save_enabled: bool) -> None:
        self.config.api_key = key
        self.config.save_enabled = save_enabled
        self.config_store.save(self.config)
        self._sync_key_hint()

        if key:
            self.query_balance()
        else:
            self._reset_display()
            self._set_status_pill("未配置", "idle")
            self._set_meta_text("请配置 API Key", error=False)

    # ── 余额查询与渲染 ─────────────────────────────────
    def query_balance(self) -> None:
        """异步触发余额查询。"""
        if self._is_loading:
            return
        if not self.config.api_key:
            self.open_settings()
            return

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
            msg = str(exc)
            if self.root.winfo_exists():
                self.root.after(0, lambda m=msg: self._on_fetch_error(m))
        except Exception as exc:
            msg = f"查询失败: {exc}"
            if self.root.winfo_exists():
                self.root.after(0, lambda m=msg: self._on_fetch_error(m))
        finally:
            if self.root.winfo_exists():
                self.root.after(0, lambda: self._set_loading(False))

    def _set_loading(self, loading: bool) -> None:
        self._is_loading = loading
        if loading:
            self._refresh_btn.configure(text=" 查询中…", state="disabled")
            self._set_status_pill("查询中", "loading")
            self._set_meta_text("正在连接 DeepSeek API…", error=False)
        else:
            self._refresh_btn.configure(text=" 刷新余额", state="normal")

    def _on_fetch_success(self, response: BalanceResponse) -> None:
        self._last_response = response
        if self._currency_index >= len(response.balance_infos):
            self._currency_index = 0
        self.render_balance(response)

    def render_balance(self, response: BalanceResponse) -> None:
        """将接口响应渲染到主卡片、构成条与明细卡片。"""
        self._last_response = response
        info: CurrencyBalance = response.balance_infos[self._currency_index]

        self._currency_btn.configure(text=info.currency)
        self._symbol_label.configure(text=info.symbol)
        self._total_label.configure(text=info.total_balance)
        self._recharge_value_var.set(f"{info.symbol} {info.topped_up_balance}")
        self._grant_value_var.set(f"{info.symbol} {info.granted_balance}")

        if response.is_available:
            self._set_status_pill("正常", "ok")
        else:
            self._set_status_pill("不可用", "err")

        self._update_ratio_bar(info.topped_up_float, info.granted_float)
        now_str = datetime.now().strftime("%H:%M:%S")
        self._set_meta_text(f"更新于 {now_str}", error=False)

    def _update_ratio_bar(self, topped_up: float, granted: float) -> None:
        combined = topped_up + granted
        if combined <= 0:
            self._recharge_bar.place_forget()
            self._grant_bar.place_forget()
            return

        r_ratio = topped_up / combined
        g_ratio = granted / combined

        if r_ratio > 0:
            self._recharge_bar.place(relx=0.0, rely=0.0, relwidth=r_ratio, relheight=1.0)
        else:
            self._recharge_bar.place_forget()

        if g_ratio > 0:
            self._grant_bar.place(relx=r_ratio, rely=0.0, relwidth=g_ratio, relheight=1.0)
        else:
            self._grant_bar.place_forget()

    def _cycle_currency(self) -> None:
        if not self._last_response or len(self._last_response.balance_infos) <= 1:
            return
        self._currency_index = (
            self._currency_index + 1
        ) % len(self._last_response.balance_infos)
        self.render_balance(self._last_response)

    def _on_fetch_error(self, message: str) -> None:
        self._set_status_pill("异常", "err")
        self._set_meta_text(message, error=True)

    def _reset_display(self) -> None:
        self._last_response = None
        self._symbol_label.configure(text="¥")
        self._total_label.configure(text="—")
        self._recharge_value_var.set("—")
        self._grant_value_var.set("—")
        self._recharge_bar.place_forget()
        self._grant_bar.place_forget()

    def _set_status_pill(self, text: str, variant: str) -> None:
        styles = {
            "ok": (COLORS["STATUS_OK_BG"], COLORS["STATUS_OK_FG"]),
            "err": (COLORS["STATUS_ERR_BG"], COLORS["STATUS_ERR_FG"]),
            "loading": (COLORS["STATUS_LOAD_BG"], COLORS["STATUS_LOAD_FG"]),
            "idle": (COLORS["STATUS_IDLE_BG"], COLORS["STATUS_IDLE_FG"]),
        }
        bg, fg = styles.get(variant, styles["idle"])
        self._status_pill.configure(fg_color=bg)
        self._status_pill_label.configure(text=f"● {text}", text_color=fg)

    def _set_meta_text(self, text: str, error: bool) -> None:
        self._meta_label.configure(
            text=text,
            text_color=COLORS["STATUS_ERR_FG"] if error else COLORS["TEXT_MUTED"],
        )

    def run(self) -> None:
        """启动 Tk 事件循环。"""
        self.root.mainloop()
