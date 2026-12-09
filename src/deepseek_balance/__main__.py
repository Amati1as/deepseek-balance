"""支持通过 `python -m deepseek_balance` 或桌面打包可执行文件启动应用。"""

from .runtime import SingleInstanceGuard
from .ui import DeepSeekBalanceApp


def main() -> None:
    """应用主入口（内置单实例检测）。"""
    guard = SingleInstanceGuard()
    if not guard.acquired:
        return
    try:
        app = DeepSeekBalanceApp()
        app.run()
    finally:
        guard.release()


if __name__ == "__main__":
    main()
