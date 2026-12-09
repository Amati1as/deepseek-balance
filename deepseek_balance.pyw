"""DeepSeek Balance 无控制台桌面启动入口（供双击或快捷方式调用）。"""

from pathlib import Path
import sys

_SRC_DIR = Path(__file__).resolve().parent / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from deepseek_balance.__main__ import main


if __name__ == "__main__":
    main()
