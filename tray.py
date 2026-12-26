"""Smart Encoder sa notification area (system tray) ng Windows.

Pagbukas ng program: nakatago ang terminal, at may icon sa notification area (tabi ng orasan).
- I-click ang icon (o "Show terminal") para makita ang terminal; "Hide terminal" para itago ulit.
- "Quit Smart Encoder": hinto ang lahat ng client, ipinapakita ulit ang terminal, at isinasara ang program.
Kailangan ang pystray at Pillow. Kapag wala pa, sinusubukang i-install nang kusa; kapag hindi
ma-install, hindi itinatago ang terminal (gaya ng dati). Config: "tray": false para i-off.
"""
from __future__ import annotations

import subprocess
import sys
import threading
from pathlib import Path

_state = {"icon": None, "hidden": False}


def _console():
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        return ctypes.windll.kernel32.GetConsoleWindow() or None
    except Exception:
        return None


# Windows 11: kapag Windows Terminal ang default, ang GetConsoleWindow() ay "pseudo" window lang (ConPTY).
# Ang ShowWindow roon ay nagmi-minimize lang, kaya NANANATILI sa taskbar. Ang tunay na window ay ang may-ari
# nito (GA_ROOTOWNER, klase CASCADIA_HOSTING_WINDOW_CLASS): iyon ang itinatago/ipinapakita.
WT_CLASS = "CASCADIA_HOSTING_WINDOW_CLASS"


def _window_class(hwnd) -> str:
    try:
        import ctypes
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetClassNameW(hwnd, buf, 256)
        return buf.value
    except Exception:
        return ""


def _target_window():
    """Ang window na makikita sa taskbar: ang console (conhost) o ang Windows Terminal na may-ari nito."""
    hwnd = _console()
    if not hwnd:
        return None
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        user32.GetAncestor.restype = wintypes.HWND
        user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        root = user32.GetAncestor(hwnd, 3)  # GA_ROOTOWNER
        if root and root != hwnd and _window_class(root) == WT_CLASS:
            return root
    except Exception:
        pass
    return hwnd


def _show(visible: bool):
    hwnd = _target_window()
    if not hwnd:
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        user32.ShowWindow(hwnd, 5 if visible else 0)  # SW_SHOW / SW_HIDE
        if visible:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE (kung naka-minimize)
            user32.SetForegroundWindow(hwnd)
        _state["hidden"] = not visible
    except Exception:
        pass


def set_console_icon(here: Path):
    """Ang icon ng terminal (taskbar at title bar) ay ang logo ng Smart Encoder, hindi ang icon ng cmd."""
    hwnd = _console()
    ico = here / "assets" / "icon.ico"
    if not hwnd or not ico.exists():
        return
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        user32.LoadImageW.restype = wintypes.HANDLE
        user32.LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT,
                                      ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        for which, size in ((0, 16), (1, 32)):  # ICON_SMALL, ICON_BIG
            h = user32.LoadImageW(None, str(ico), 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                user32.SendMessageW(hwnd, 0x80, which, h)  # WM_SETICON
    except Exception:
        pass


def close_console():
    """Isinasara ang terminal (kasama ang run.bat). Para sa Smart Encoder na pinalitan ng bagong bukas."""
    hwnd = _console()
    if not hwnd:
        return
    try:
        import ctypes
        icon = _state.get("icon")
        if icon is not None:
            try:
                icon.stop()
            except Exception:
                pass
        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
    except Exception:
        pass


def show_console():
    """Ipakita ulit ang terminal (hal. bago matapos ang program, para makita ang 'pause' ng run.bat)."""
    if _state["hidden"]:
        _show(True)


def _have_pystray() -> bool:
    try:
        import pystray  # noqa: F401
        from PIL import Image  # noqa: F401
        return True
    except Exception:
        return False


def _install_pystray():
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pystray", "Pillow"],
                           capture_output=True, timeout=300)
        if r.returncode:
            print("[tray] Hindi ma-install ang pystray. Mananatiling bukas ang terminal.")
    except Exception as e:
        print(f"[tray] Hindi ma-install ({e}). Mananatiling bukas ang terminal.")
    import importlib
    importlib.invalidate_caches()


def _load_pystray() -> bool:
    """Kapag wala pa ang pystray, ini-install ito sa LIKOD: hindi dapat hintayin ng pagbukas ng Smart Encoder."""
    if _have_pystray():
        return True
    if _state.get("installer") is None:
        print("[tray] Ini-install ang pystray at Pillow sa likod (isang beses lang). Bukas muna ang terminal.")
        _state["installer"] = threading.Thread(target=_install_pystray, daemon=True, name="tray-install")
        _state["installer"].start()
    return False


def _image(here: Path):
    from PIL import Image, ImageDraw
    for name in ("icon.ico", "icon.png", "panel-logo.png"):
        f = here / "assets" / name
        if f.exists():
            try:
                return Image.open(f).convert("RGBA").resize((64, 64))
            except Exception:
                continue
    img = Image.new("RGBA", (64, 64), (31, 56, 100, 255))
    ImageDraw.Draw(img).text((18, 22), "SE", fill="white")
    return img


def start(here: Path, cfg: dict, on_quit, title: str = "Smart Encoder") -> bool:
    """Inilalagay ang program sa notification area at itinatago ang terminal. Windows lang.
    on_quit: tinatawag kapag pinili ang Quit (hinto ang lahat). Ibinabalik kung naitago ang terminal."""
    if not sys.platform.startswith("win") or not _console():
        return False
    if _state["icon"] is not None:  # nasa notification area na: itago lang ulit ang terminal
        _show(False)
        return True
    set_console_icon(here)
    if cfg.get("tray") is False:
        return False
    if not _load_pystray():
        return False
    import pystray

    def toggle(icon=None, item=None):
        _show(_state["hidden"])

    def quit_(icon, item):
        _show(True)
        print("[tray] Quit: itinitigil ang Smart Encoder...")
        try:
            on_quit()
        finally:
            icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem("Show / hide terminal", toggle, default=True),
        pystray.MenuItem("Quit Smart Encoder", quit_),
    )
    icon = pystray.Icon("smart-encoder", _image(here), title, menu)
    _state["icon"] = icon
    ready = threading.Event()

    def run():
        try:
            icon.run(setup=lambda i: (setattr(i, "visible", True), ready.set()))
        except Exception as e:
            print(f"[tray] Hindi mailagay sa notification area: {e}")
            ready.set()

    threading.Thread(target=run, daemon=True, name="tray").start()
    ready.wait(10)
    if not getattr(icon, "visible", False):
        return False
    print("[tray] Nasa notification area na ang Smart Encoder (tabi ng orasan). I-click ang icon para makita ang terminal.")
    _show(False)
    try:
        icon.notify("Tumatakbo ang Smart Encoder. I-click ang icon para makita ang terminal.", title)
    except Exception:
        pass
    return True


def stop():
    show_console()
    icon = _state.get("icon")
    if icon is not None:
        try:
            icon.stop()
        except Exception:
            pass
