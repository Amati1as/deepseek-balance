"""高分屏超采样抗锯齿矢量图标与构成比例条绘制（Pillow -> CTkImage）。"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

import customtkinter as ctk
from PIL import Image, ImageDraw

from .theme import COLORS

_SUPERSAMPLE = 4


def _hex_to_rgba(hex_color: str, alpha: int = 255) -> tuple[int, int, int, int]:
    cleaned = hex_color.lstrip("#")
    return (
        int(cleaned[0:2], 16),
        int(cleaned[2:4], 16),
        int(cleaned[4:6], 16),
        alpha,
    )


def _render_pair(
    size: int,
    light_hex: str,
    dark_hex: str,
    draw_fn: Callable[[ImageDraw.ImageDraw, int, tuple[int, int, int, int]], None],
) -> ctk.CTkImage:
    """以 4 倍超采样分别绘制浅色与深色模式图标，再抗锯齿缩放至目标尺寸。"""
    canvas_size = size * _SUPERSAMPLE

    def _render_one(hex_color: str) -> Image.Image:
        img = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw_fn(draw, canvas_size, _hex_to_rgba(hex_color))
        return img.resize((size, size), Image.LANCZOS)

    return ctk.CTkImage(
        light_image=_render_one(light_hex),
        dark_image=_render_one(dark_hex),
        size=(size, size),
    )


def load_brand_logo(logo_path: Path, height: int = 22) -> ctk.CTkImage | None:
    """加载品牌 Logo 图片并按目标高度等比缩放。"""
    if not logo_path.exists():
        return None
    try:
        with Image.open(logo_path) as raw:
            img = raw.convert("RGBA")
        ratio = height / img.height
        width = max(1, round(img.width * ratio))
        resized = img.resize((width, height), Image.LANCZOS)
        return ctk.CTkImage(light_image=resized, dark_image=resized, size=(width, height))
    except Exception:
        return None


def make_settings_icon(size: int = 16) -> ctk.CTkImage:
    """绘制极简双滑块设置图标。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        w = max(2, round(s * 0.085))
        y1 = round(s * 0.34)
        y2 = round(s * 0.66)
        x_left = round(s * 0.16)
        x_right = round(s * 0.84)
        k1 = round(s * 0.64)
        k2 = round(s * 0.36)
        r = round(s * 0.105)

        draw.line([(x_left, y1), (x_right, y1)], fill=color, width=w)
        draw.line([(x_left, y2), (x_right, y2)], fill=color, width=w)
        draw.ellipse([k1 - r, y1 - r, k1 + r, y1 + r], fill=color)
        draw.ellipse([k2 - r, y2 - r, k2 + r, y2 + r], fill=color)

    light_hex, dark_hex = COLORS["TEXT_SECONDARY"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_sun_icon(size: int = 16) -> ctk.CTkImage:
    """绘制极简太阳图标（用于深色模式下切换至浅色）。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        c = s / 2
        w = max(2, round(s * 0.085))
        r = s * 0.19
        draw.ellipse([c - r, c - r, c + r, c + r], outline=color, width=w)
        inner = s * 0.31
        outer = s * 0.41
        for i in range(8):
            angle = i * (math.pi / 4)
            x1 = c + inner * math.cos(angle)
            y1 = c + inner * math.sin(angle)
            x2 = c + outer * math.cos(angle)
            y2 = c + outer * math.sin(angle)
            draw.line([(x1, y1), (x2, y2)], fill=color, width=w)

    light_hex, dark_hex = COLORS["TEXT_SECONDARY"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_moon_icon(size: int = 16) -> ctk.CTkImage:
    """绘制极简弯月图标（用于浅色模式下切换至深色）。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        mask = Image.new("L", (s, s), 0)
        m_draw = ImageDraw.Draw(mask)
        c = s / 2
        r = s * 0.34
        m_draw.ellipse([c - r, c - r, c + r, c + r], fill=255)
        cut_x = c + s * 0.16
        cut_y = c - s * 0.14
        cut_r = s * 0.27
        m_draw.ellipse([cut_x - cut_r, cut_y - cut_r, cut_x + cut_r, cut_y + cut_r], fill=0)
        solid = Image.new("RGBA", (s, s), color)
        base = draw._image
        base.paste(solid, (0, 0), mask)

    light_hex, dark_hex = COLORS["TEXT_SECONDARY"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_refresh_icon(size: int = 14) -> ctk.CTkImage:
    """绘制主操作按钮内的锐利循环刷新图标。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        pad = s * 0.19
        w = max(2, round(s * 0.095))
        draw.arc([pad, pad, s - pad, s - pad], start=42, end=318, fill=color, width=w)
        # 几何均衡的右上角箭头
        tip_x = s * 0.81
        tip_y = s * 0.32
        arm = s * 0.17
        draw.polygon(
            [
                (tip_x, tip_y + arm * 0.15),
                (tip_x, tip_y - arm * 1.15),
                (tip_x - arm * 1.18, tip_y + arm * 0.15),
            ],
            fill=color,
        )

    light_hex, dark_hex = COLORS["BTN_PRIMARY_TEXT"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_key_icon(size: int = 14) -> ctk.CTkImage:
    """绘制密钥图标（用于首次未配置状态主操作按钮）。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        w = max(2, round(s * 0.095))
        cx, cy = s * 0.34, s * 0.50
        r = s * 0.17
        draw.ellipse([cx - r, cy - r, cx + r, cy + r], outline=color, width=w)
        draw.line([(cx + r * 0.9, cy), (s * 0.84, cy)], fill=color, width=w)
        draw.line([(s * 0.68, cy), (s * 0.68, cy + s * 0.15)], fill=color, width=w)
        draw.line([(s * 0.82, cy), (s * 0.82, cy + s * 0.12)], fill=color, width=w)

    light_hex, dark_hex = COLORS["BTN_PRIMARY_TEXT"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_eye_icon(size: int = 16, visible: bool = True) -> ctk.CTkImage:
    """绘制密钥显隐切换眼睛图标。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        w = max(2, round(s * 0.085))
        cy = s / 2
        draw.arc([s * 0.12, s * 0.24, s * 0.88, s * 0.92], start=210, end=330, fill=color, width=w)
        draw.arc([s * 0.12, s * 0.08, s * 0.88, s * 0.76], start=30, end=150, fill=color, width=w)
        pr = s * 0.105
        draw.ellipse([s / 2 - pr, cy - pr, s / 2 + pr, cy + pr], fill=color)
        if not visible:
            draw.line(
                [(s * 0.2, s * 0.78), (s * 0.8, s * 0.22)],
                fill=color,
                width=w,
            )

    light_hex, dark_hex = COLORS["TEXT_SECONDARY"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_paste_icon(size: int = 15) -> ctk.CTkImage:
    """绘制极简剪贴板粘贴图标。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        w = max(2, round(s * 0.085))
        r = round(s * 0.10)
        # 剪贴板主体
        draw.rounded_rectangle(
            [s * 0.20, s * 0.22, s * 0.80, s * 0.86],
            radius=r,
            outline=color,
            width=w,
        )
        # 顶部夹片
        draw.rounded_rectangle(
            [s * 0.35, s * 0.12, s * 0.65, s * 0.28],
            radius=round(r * 0.6),
            fill=color,
        )
        # 内部两道简洁横线
        draw.line([(s * 0.34, s * 0.50), (s * 0.66, s * 0.50)], fill=color, width=w)
        draw.line([(s * 0.34, s * 0.66), (s * 0.56, s * 0.66)], fill=color, width=w)

    light_hex, dark_hex = COLORS["TEXT_SECONDARY"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_swap_icon(size: int = 12) -> ctk.CTkImage:
    """绘制双向切换图标（用于币种/语言切换胶囊）。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        w = max(2, round(s * 0.10))
        y1 = s * 0.34
        y2 = s * 0.66
        x1 = s * 0.16
        x2 = s * 0.84
        ah = s * 0.14
        # 上箭头（向右）
        draw.line([(x1, y1), (x2 - ah * 0.4, y1)], fill=color, width=w)
        draw.line([(x2 - ah, y1 - ah), (x2, y1)], fill=color, width=w)
        draw.line([(x2 - ah, y1 + ah), (x2, y1)], fill=color, width=w)
        # 下箭头（向左）
        draw.line([(x1 + ah * 0.4, y2), (x2, y2)], fill=color, width=w)
        draw.line([(x1 + ah, y2 - ah), (x1, y2)], fill=color, width=w)
        draw.line([(x1 + ah, y2 + ah), (x1, y2)], fill=color, width=w)

    light_hex, dark_hex = COLORS["CURRENCY_FG"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_dot_icon(size: int = 7, color_token: str = "STATUS_IDLE_FG") -> ctk.CTkImage:
    """绘制抗锯齿实心圆点（替代不齐整的 Unicode 圆点字符）。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        pad = s * 0.12
        draw.ellipse([pad, pad, s - pad, s - pad], fill=color)

    light_hex, dark_hex = COLORS[color_token]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_ratio_bar(
    width: int,
    height: int,
    topped_up_ratio: float,
    granted_ratio: float,
) -> ctk.CTkImage:
    """绘制 4× 超采样抗锯齿双段构成比例条（带精确分隔缝隙，无圆角穿模）。"""
    sw = width * _SUPERSAMPLE
    sh = height * _SUPERSAMPLE
    radius = sh // 2
    gap = 3 * _SUPERSAMPLE

    def _render_one(mode_idx: int) -> Image.Image:
        img = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        track_rgba = _hex_to_rgba(COLORS["TRACK_BG"][mode_idx])
        draw.rounded_rectangle([0, 0, sw - 1, sh - 1], radius=radius, fill=track_rgba)

        r_ratio = max(0.0, min(1.0, topped_up_ratio))
        g_ratio = max(0.0, min(1.0, granted_ratio))
        total = r_ratio + g_ratio
        if total <= 0:
            return img.resize((width, height), Image.LANCZOS)

        r_ratio /= total
        g_ratio /= total

        accent_rgba = _hex_to_rgba(COLORS["ACCENT"][mode_idx])
        grant_rgba = _hex_to_rgba(COLORS["ACCENT_ALT"][mode_idx])
        min_seg = sh

        if r_ratio > 0 and g_ratio > 0:
            usable = sw - gap
            r_w = max(min_seg, min(usable - min_seg, round(usable * r_ratio)))
            g_x = r_w + gap
            draw.rounded_rectangle([0, 0, r_w, sh - 1], radius=radius, fill=accent_rgba)
            draw.rounded_rectangle([g_x, 0, sw - 1, sh - 1], radius=radius, fill=grant_rgba)
        elif r_ratio > 0:
            draw.rounded_rectangle([0, 0, sw - 1, sh - 1], radius=radius, fill=accent_rgba)
        else:
            draw.rounded_rectangle([0, 0, sw - 1, sh - 1], radius=radius, fill=grant_rgba)

        return img.resize((width, height), Image.LANCZOS)

    return ctk.CTkImage(
        light_image=_render_one(0),
        dark_image=_render_one(1),
        size=(width, height),
    )
