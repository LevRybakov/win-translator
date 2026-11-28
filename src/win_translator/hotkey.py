"""Windows global hotkey registration using user32 RegisterHotKey."""

from __future__ import annotations

import ctypes
import sys

DEFAULT_HOTKEY = "Ctrl+Alt+Q"

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

_SPECIAL_KEYS: dict[str, int] = {
    "SPACE": 0x20,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "RETURN": 0x0D,
    "ESC": 0x1B,
    "ESCAPE": 0x1B,
    "BACKSPACE": 0x08,
    "DELETE": 0x2E,
    "DEL": 0x2E,
    "INSERT": 0x2D,
    "INS": 0x2D,
    "HOME": 0x24,
    "END": 0x23,
    "PGUP": 0x21,
    "PAGEUP": 0x21,
    "PGDOWN": 0x22,
    "PAGEDOWN": 0x22,
    "UP": 0x26,
    "DOWN": 0x28,
    "LEFT": 0x25,
    "RIGHT": 0x27,
}


def parse_hotkey(hotkey: str) -> tuple[int, int]:
    """Parse a shortcut string like 'Ctrl+Alt+Q' into (modifiers, virtual_key)."""
    parts = [part.strip() for part in hotkey.split("+") if part.strip()]
    if len(parts) < 2:
        raise ValueError(f"Hotkey must include at least one modifier and a key: {hotkey!r}")

    modifiers = 0
    key_token: str | None = None

    for part in parts:
        upper = part.upper()
        if upper in ("CTRL", "CONTROL"):
            modifiers |= MOD_CONTROL
        elif upper == "ALT":
            modifiers |= MOD_ALT
        elif upper == "SHIFT":
            modifiers |= MOD_SHIFT
        elif upper in ("WIN", "META", "SUPER"):
            modifiers |= MOD_WIN
        elif key_token is None:
            key_token = upper
        else:
            raise ValueError(f"Multiple non-modifier keys in hotkey: {hotkey!r}")

    if modifiers == 0 or key_token is None:
        raise ValueError(f"Invalid hotkey specification: {hotkey!r}")

    if len(key_token) == 1 and ("A" <= key_token <= "Z" or "0" <= key_token <= "9"):
        vk = ord(key_token)
    elif key_token.startswith("F") and key_token[1:].isdigit():
        fn = int(key_token[1:])
        if not (1 <= fn <= 24):
            raise ValueError(f"Unsupported function key in hotkey: {hotkey!r}")
        vk = 0x70 + fn - 1
    elif key_token in _SPECIAL_KEYS:
        vk = _SPECIAL_KEYS[key_token]
    else:
        raise ValueError(f"Unsupported key in hotkey: {hotkey!r}")

    return modifiers, vk


class GlobalHotkeyManager:
    """Manages a single Win32 global hotkey bound to a window handle."""

    def __init__(self) -> None:
        self._registered = False

    def register(self, hwnd: int, hotkey: str, hotkey_id: int = 1) -> bool:
        """Register or replace the global hotkey. Returns True on success."""
        self.unregister(hwnd, hotkey_id)
        if sys.platform != "win32" or not hwnd:
            return False

        try:
            modifiers, vk = parse_hotkey(hotkey)
        except ValueError:
            return False

        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        ok = bool(user32.RegisterHotKey(int(hwnd), hotkey_id, modifiers | MOD_NOREPEAT, vk))
        self._registered = ok
        return ok

    def unregister(self, hwnd: int, hotkey_id: int = 1) -> None:
        """Unregister the global hotkey if currently registered."""
        if not self._registered or sys.platform != "win32" or not hwnd:
            self._registered = False
            return
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        user32.UnregisterHotKey(int(hwnd), hotkey_id)
        self._registered = False

    @staticmethod
    def is_hotkey_message(msg_ptr: object, hotkey_id: int = 1) -> bool:
        """Return True if the native Windows MSG pointer is WM_HOTKEY for hotkey_id."""
        if sys.platform != "win32" or msg_ptr is None:
            return False
        import ctypes.wintypes

        msg = ctypes.wintypes.MSG.from_address(int(msg_ptr))  # type: ignore[arg-type]
        return msg.message == WM_HOTKEY and int(msg.wParam) == hotkey_id
