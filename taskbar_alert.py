"""Naka-minimize na automation: kapag kailangan ang encoder, KUMUKURAP NANG PULA ang button ng window sa taskbar
(Windows) hanggang buksan ito ng encoder o matapos ang hinihintay. Hindi nito inaagaw ang screen.
Sa ibang system (Mac): walang pulang button, kaya inilalabas na lang ang window."""
from __future__ import annotations

import sys
import threading
import time
import uuid

import captcha_watch

BLINK_EVERY = 0.6   # segundo: pula / walang kulay
TITLE_MARK = "🔴 ENCODER NEEDED - "

SET_TITLE_JS = "t => { document.title = t; }"


def window_state(page) -> str:
    """normal / minimized / maximized / fullscreen; "" kapag hindi malaman."""
    try:
        cdp = page.context.new_cdp_session(page)
        try:
            win = cdp.send("Browser.getWindowForTarget")
            return win.get("bounds", {}).get("windowState", "")
        finally:
            cdp.detach()
    except Exception:
        return ""


def _user32():
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32")
    u.IsIconic.argtypes = u.IsWindow.argtypes = [wintypes.HWND]
    u.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    return u


def _find_window(token: str):
    """HWND ng window na may token sa title (natatangi ang token, kaya hindi mapagkakamalan sa ibang applicant)."""
    import ctypes
    from ctypes import wintypes
    user32, found = _user32(), []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def enum(hwnd, _):
        buf = ctypes.create_unicode_buffer(512)
        user32.GetWindowTextW(hwnd, buf, 512)
        if token in buf.value:
            found.append(hwnd)
        return True

    user32.EnumWindows(enum, 0)
    return found[0] if found else None


class _RedButton:
    """Pulang button sa taskbar gamit ang ITaskbarList3 ng Windows (progress state = ERROR)."""

    def __init__(self, hwnd):
        import ctypes
        from ctypes import wintypes
        self.c, self.hwnd = ctypes, wintypes.HWND(hwnd)
        self.ole = ctypes.WinDLL("ole32")
        self.ole.CoInitialize(None)

        def guid(s):
            return (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(s).bytes_le)
        self.ptr = ctypes.c_void_p()
        hr = self.ole.CoCreateInstance(guid("56FDF344-FD6D-11d0-958A-006097C9A090"), None, 1,  # CLSID_TaskbarList
                                       guid("ea1afb91-9e28-4b86-90e9-9e9f8a5eefaf"),           # ITaskbarList3
                                       ctypes.byref(self.ptr))
        if hr != 0 or not self.ptr:
            raise OSError(f"ITaskbarList3: {hr & 0xFFFFFFFF:#x}")
        self._call(3)  # HrInit

    def _call(self, index, *args, types=()):
        c = self.c
        vtable = c.cast(self.ptr, c.POINTER(c.POINTER(c.c_void_p)))[0]
        return c.WINFUNCTYPE(c.c_long, c.c_void_p, *types)(vtable[index])(self.ptr, *args)

    def red(self, on: bool):
        from ctypes import c_int, c_ulonglong, wintypes
        if on:
            self._call(9, self.hwnd, 100, 100, types=(wintypes.HWND, c_ulonglong, c_ulonglong))  # SetProgressValue
        self._call(10, self.hwnd, 4 if on else 0, types=(wintypes.HWND, c_int))  # SetProgressState: ERROR / NOPROGRESS

    def close(self):
        self._call(2)  # Release
        self.ole.CoUninitialize()


def _flash(hwnd):
    """Karaniwang kislap ng Windows sa taskbar (hanggang buksan ang window); gumagana kahit pumalya ang pula."""
    import ctypes
    from ctypes import wintypes

    class FLASHWINFO(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.UINT), ("hwnd", wintypes.HWND), ("dwFlags", wintypes.DWORD),
                    ("uCount", wintypes.UINT), ("dwTimeout", wintypes.DWORD)]
    fi = FLASHWINFO(ctypes.sizeof(FLASHWINFO), hwnd, 0x2 | 0xC, 0, 0)  # TRAY | TIMERNOFG
    _user32().FlashWindowEx(ctypes.byref(fi))


def _blink(hwnd, stop: threading.Event):
    user32, button = _user32(), None
    try:
        _flash(hwnd)
        button = _RedButton(hwnd)
        on = True
        while not stop.is_set() and user32.IsWindow(hwnd) and user32.IsIconic(hwnd):
            button.red(on)
            on = not on
            stop.wait(BLINK_EVERY)
    except Exception as e:
        print(f"[taskbar] {e}")
    finally:
        if button:
            try:
                button.red(False)
                button.close()
            except Exception:
                pass


class Alert:
    """Alerto habang hinihintay ang encoder. start() sa simula ng paghihintay, stop() kapag tapos na."""

    def __init__(self, page, name: str = ""):
        self.page, self.name = page, name
        self._stop = threading.Event()
        self._title = None

    def start(self):
        if window_state(self.page) != "minimized":
            return  # nakikita na ng encoder ang window
        if sys.platform != "win32":
            captcha_watch.bring_to_front(self.page)
            return
        hwnd = None
        try:
            self._title = self.page.title()
            token = uuid.uuid4().hex
            self.page.evaluate(SET_TITLE_JS, token)
            end = time.time() + 2
            while not hwnd and time.time() < end:
                time.sleep(0.1)
                hwnd = _find_window(token)
            self.page.evaluate(SET_TITLE_JS, TITLE_MARK + (self.name or self._title))
        except Exception:
            pass
        if not hwnd:  # hindi makita ang button sa taskbar: ilabas ang window para hindi mapalampas
            captcha_watch.bring_to_front(self.page)
            return
        captcha_watch._beep(1)
        threading.Thread(target=_blink, args=(hwnd, self._stop), daemon=True).start()

    def stop(self):
        self._stop.set()
        if self._title is not None:
            try:
                if self.page.title().startswith(TITLE_MARK):
                    self.page.evaluate(SET_TITLE_JS, self._title)
            except Exception:
                pass
