from __future__ import annotations

import ctypes
import sys
import threading
import time
from collections.abc import Callable
from ctypes import wintypes

ERROR_ALREADY_EXISTS = 183
MUTEX_NAME = r"Local\AIProjectOS"
EVENT_MODIFY_STATE = 0x0002
ERROR_FILE_NOT_FOUND = 2
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258


class SingleInstance:
    def __init__(self, name: str = MUTEX_NAME) -> None:
        self.name = name
        self._handle: int | None = None
        self._stop_reopen = threading.Event()
        self._reopen_worker: threading.Thread | None = None

    @property
    def _reopen_name(self) -> str:
        return self.name + "-reopen"

    def acquire(self) -> bool:
        if sys.platform != "win32":
            return True

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        kernel32.CreateMutexW.restype = wintypes.HANDLE
        handle = kernel32.CreateMutexW(None, False, self.name)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())

        self._handle = handle
        return ctypes.get_last_error() != ERROR_ALREADY_EXISTS

    def release(self) -> None:
        self._stop_reopen.set()
        if self._reopen_worker is not None:
            self._reopen_worker.join()
            self._reopen_worker = None
        if self._handle is None or sys.platform != "win32":
            return
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CloseHandle(self._handle)
        self._handle = None

    def request_reopen(self) -> bool:
        """Signal the primary instance without transferring its session token."""
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.OpenEventW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
        kernel32.OpenEventW.restype = wintypes.HANDLE
        kernel32.SetEvent.argtypes = (wintypes.HANDLE,)
        kernel32.SetEvent.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        deadline = time.monotonic() + 5
        while True:
            handle = kernel32.OpenEventW(EVENT_MODIFY_STATE, False, self._reopen_name)
            if handle:
                try:
                    return bool(kernel32.SetEvent(handle))
                finally:
                    kernel32.CloseHandle(handle)
            if ctypes.get_last_error() != ERROR_FILE_NOT_FOUND or time.monotonic() >= deadline:
                return False
            time.sleep(0.05)

    def listen_for_reopen(self, callback: Callable[[], object]) -> None:
        if sys.platform != "win32":
            return
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateEventW.argtypes = (
            ctypes.c_void_p,
            wintypes.BOOL,
            wintypes.BOOL,
            wintypes.LPCWSTR,
        )
        kernel32.CreateEventW.restype = wintypes.HANDLE
        kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        kernel32.WaitForSingleObject.restype = wintypes.DWORD
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        handle = kernel32.CreateEventW(None, False, False, self._reopen_name)
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())

        def listen() -> None:
            browser_worker = None
            try:
                while not self._stop_reopen.is_set():
                    status = kernel32.WaitForSingleObject(handle, 200)
                    if status == WAIT_OBJECT_0:
                        if self._stop_reopen.is_set():
                            return
                        if browser_worker is None or not browser_worker.is_alive():
                            browser_worker = threading.Thread(target=callback, daemon=True)
                            browser_worker.start()
                    elif status != WAIT_TIMEOUT:
                        raise ctypes.WinError(ctypes.get_last_error())
            finally:
                kernel32.CloseHandle(handle)

        self._stop_reopen.clear()
        worker = threading.Thread(target=listen, daemon=True, name="ai-project-os-reopen")
        try:
            worker.start()
        except RuntimeError:
            kernel32.CloseHandle(handle)
            raise
        self._reopen_worker = worker

    def __enter__(self) -> SingleInstance:
        if not self.acquire():
            raise RuntimeError("AI Project OS is already running")
        return self

    def __exit__(self, *_: object) -> None:
        self.release()
