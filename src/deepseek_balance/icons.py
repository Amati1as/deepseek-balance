"""高分屏超采样抗锯齿矢量图标绘制（Pillow -> CTkImage）。"""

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
        y1 = round(s * 0.33)
        y2 = round(s * 0.67)
        x_left = round(s * 0.16)
        x_right = round(s * 0.84)
        k1 = round(s * 0.64)
        k2 = round(s * 0.36)
        r = round(s * 0.095)

        draw.line([(x_left, y1), (x_right, y1)], fill=color, width=w)
        draw.line([(x_left, y2), (x_right, y2)], fill=color, width=w)
        # 滑块圆点（内部挖空感用实心+背景或直接极简实心圆点）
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
        # 利用遮罩差集生成锐利新月
        mask = Image.new("L", (s, s), 0)
        m_draw = ImageDraw.Draw(mask)
        c = s / 2
        r = s * 0.34
        m_draw.ellipse([c - r, c - r, c + r, c + r], fill=255)
        cut_x = c + s * 0.15
        cut_y = c - s * 0.13
        cut_r = s * 0.28
        m_draw.ellipse([cut_x - cut_r, cut_y - cut_r, cut_x + cut_r, cut_y + cut_r], fill=0)
        solid = Image.new("RGBA", (s, s), color)
        base = draw._image
        base.paste(solid, (0, 0), mask)

    light_hex, dark_hex = COLORS["TEXT_SECONDARY"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_refresh_icon(size: int = 14) -> ctk.CTkImage:
    """绘制高对比主按钮内的循环刷新图标。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        pad = s * 0.2
        w = max(2, round(s * 0.095))
        draw.arc([pad, pad, s - pad, s - pad], start=45, end=315, fill=color, width=w)
        # 右上角箭头
        ax = s * 0.78
        ay = s * 0.28
        arrow_len = s * 0.18
        draw.polygon(
            [
                (ax, ay + arrow_len * 0.35),
                (ax, ay - arrow_len * 0.9),
                (ax - arrow_len * 1.05, ay + arrow_len * 0.2),
            ],
            fill=color,
        )

    light_hex, dark_hex = COLORS["BTN_PRIMARY_TEXT"]
    return _render_pair(size, light_hex, dark_hex, _draw)


def make_eye_icon(size: int = 16, visible: bool = True) -> ctk.CTkImage:
    """绘制密钥显隐切换眼睛图标。"""

    def _draw(draw: ImageDraw.ImageDraw, s: int, color: tuple[int, int, int, int]) -> None:
        w = max(2, round(s * 0.085))
        cy = s / 2
        # 上下眼睑弧线
        draw.arc([s * 0.12, s * 0.24, s * 0.88, s * 0.92], start=210, end=330, fill=color, width=w)
        draw.arc([s * 0.12, s * 0.08, s * 0.88, s * 0.76], start=30, end=150, fill=color, width=w)
        # 瞳孔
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
