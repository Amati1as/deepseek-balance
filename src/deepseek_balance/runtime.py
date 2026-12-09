"""桌面端运行时辅助：打包资源路径解析、Windows 任务栏 AppID 与单实例互斥锁。"""

from __future__ import annotations

from pathlib import Path
import sys

DEFAULT_APP_ID = "Amati1as.DeepSeekBalance.Desktop.2"
DEFAULT_MUTEX_NAME = "Local\\DeepSeekBalance_SingleInstance_Mutex"
DEFAULT_WINDOW_TITLE = "DeepSeek Balance"


def get_assets_dir() -> Path:
    """返回资源目录路径（兼容源码运行与 PyInstaller 打包运行）。"""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "assets"
    return Path(__file__).resolve().parent.parent.parent / "assets"


def set_windows_app_id(app_id: str = DEFAULT_APP_ID) -> None:
    """设置 Windows 进程 AppUserModelID，确保任务栏显示应用独立图标。"""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


class SingleInstanceGuard:
    """Windows 单实例互斥锁；若已有实例运行则唤醒其窗口。"""

    def __init__(
        self,
        mutex_name: str = DEFAULT_MUTEX_NAME,
        window_title: str = DEFAULT_WINDOW_TITLE,
    ) -> None:
        self.acquired: bool = True
        self._handle: int | None = None

        if sys.platform != "win32":
            return

        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel32.CreateMutexW.argtypes = [
                ctypes.c_void_p,
                wintypes.BOOL,
                wintypes.LPCWSTR,
            ]
            kernel32.CreateMutexW.restype = wintypes.HANDLE
            kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
            kernel32.CloseHandle.restype = wintypes.BOOL

            handle = kernel32.CreateMutexW(None, False, mutex_name)
            last_error = ctypes.get_last_error()

            if not handle:
                return

            if last_error == 183:  # ERROR_ALREADY_EXISTS
                kernel32.CloseHandle(handle)
                self.acquired = False
                self._focus_existing_window(window_title)
            else:
                self._handle = handle
                self._close_handle = kernel32.CloseHandle
        except Exception:
            self.acquired = True

    @staticmethod
    def _focus_existing_window(window_title: str) -> None:
        """尝试恢复并前置已存在的桌面窗口。"""
        if not window_title:
            return
        try:
            import ctypes
            from ctypes import wintypes

            user32 = ctypes.WinDLL("user32", use_last_error=True)
            user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
            user32.FindWindowW.restype = wintypes.HWND
            user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
            user32.ShowWindow.restype = wintypes.BOOL
            user32.SetForegroundWindow.argtypes = [wintypes.HWND]
            user32.SetForegroundWindow.restype = wintypes.BOOL

            hwnd = user32.FindWindowW(None, window_title)
            if hwnd:
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(hwnd)
        except Exception:
            pass

    def release(self) -> None:
        """释放单实例互斥锁句柄。"""
        if self._handle is not None:
            try:
                self._close_handle(self._handle)
            except Exception:
                pass
            self._handle = None
