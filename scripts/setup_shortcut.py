"""一键生成应用图标（如缺失）并创建 Windows 桌面快捷方式。

用法:
    python scripts/setup_shortcut.py
"""

from __future__ import annotations

import io
import math
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image, ImageDraw

if sys.platform == "win32" and hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = PROJECT_ROOT / "assets"
ICON_PATH = ASSETS_DIR / "deepseek_balance.ico"
LOGO_PATH = ASSETS_DIR / "logo.png"
PYW_PATH = PROJECT_ROOT / "deepseek_balance.pyw"
DESKTOP_DIR = Path.home() / "Desktop"


def _draw_fallback_icon(size: int = 256) -> Image.Image:
    """当 assets/logo.png 不存在时绘制极简鲸鱼图标作为兜底。"""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx, cy = size / 2, size / 2
    r = size * 0.44
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(77, 107, 254, 255))
    body_r = size * 0.22
    draw.ellipse(
        [cx - body_r * 1.15, cy - body_r * 0.75, cx + body_r * 1.15, cy + body_r * 0.85],
        fill=(255, 255, 255, 255),
    )
    eye_r = max(3, round(size * 0.03))
    ex, ey = cx + size * 0.1, cy - size * 0.04
    draw.ellipse([ex - eye_r, ey - eye_r, ex + eye_r, ey + eye_r], fill=(77, 107, 254, 255))
    return img


def ensure_ico() -> None:
    """确保 assets/deepseek_balance.ico 存在；若缺失则自动生成多尺寸 ICO。"""
    if ICON_PATH.exists():
        print(f"✓ 图标已就绪: {ICON_PATH}")
        return

    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    if LOGO_PATH.exists():
        with Image.open(LOGO_PATH) as raw:
            base = raw.convert("RGBA")
        side = max(base.width, base.height)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(base, ((side - base.width) // 2, (side - base.height) // 2))
        img_256 = square.resize((256, 256), Image.LANCZOS)
    else:
        img_256 = _draw_fallback_icon(256)

    sizes = [16, 24, 32, 48, 64, 128, 256]
    icons = [img_256.resize((s, s), Image.LANCZOS) for s in sizes]
    icons[0].save(
        ICON_PATH,
        format="ICO",
        sizes=[(s, s) for s in sizes],
        append_images=icons[1:],
    )
    print(f"✓ 图标已生成: {ICON_PATH}")


def create_windows_shortcut() -> None:
    """在当前用户桌面创建指向 deepseek_balance.pyw 的快捷方式。"""
    if sys.platform != "win32":
        print("! 仅支持在 Windows 上创建 .lnk 桌面快捷方式。")
        return

    lnk_path = DESKTOP_DIR / "DeepSeek余额查询.lnk"
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    if not pythonw.exists():
        pythonw = Path(sys.executable)

    ps_script = f'''
$WshShell = New-Object -ComObject WScript.Shell
$Shortcut = $WshShell.CreateShortcut("{lnk_path}")
$Shortcut.TargetPath = "{pythonw}"
$Shortcut.Arguments = '"{PYW_PATH}"'
$Shortcut.WorkingDirectory = "{PROJECT_ROOT}"
$Shortcut.IconLocation = "{ICON_PATH},0"
$Shortcut.Description = "DeepSeek Balance"
$Shortcut.Save()
Write-Output "ok"
'''
    result = subprocess.run(
        ["powershell", "-NoProfile", "-Command", ps_script],
        capture_output=True,
        text=True,
    )
    if result.returncode == 0 and "ok" in result.stdout:
        print(f"✓ 桌面快捷方式已创建: {lnk_path}")
    else:
        print(f"✗ 快捷方式创建失败: {result.stderr.strip()}")
        fallback = DESKTOP_DIR / "DeepSeek余额查询.pyw"
        shutil.copy2(PYW_PATH, fallback)
        print(f"  已复制启动文件到桌面: {fallback}")


def main() -> None:
    print("DeepSeek Balance — 桌面快捷方式初始化\n")
    if not PYW_PATH.exists():
        print(f"✗ 未找到入口文件: {PYW_PATH}")
        sys.exit(1)

    ensure_ico()
    create_windows_shortcut()
    print("\n完成！双击桌面「DeepSeek余额查询」即可使用。")


if __name__ == "__main__":
    main()
