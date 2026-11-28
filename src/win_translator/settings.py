"""Application settings persistence and Windows startup registration."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

try:
    import winreg
except ImportError:  # pragma: no cover - non-Windows fallback
    winreg = None  # type: ignore[assignment]

RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
STARTUP_VALUE_NAME = "WinTranslator"


@dataclass
class AppSettings:
    """User-configurable application settings."""

    run_on_startup: bool = False
    keep_in_tray: bool = False
    auto_check_updates: bool = True
    auto_install_updates: bool = True
    update_url: str = ""
    global_hotkey: str = "Ctrl+Alt+Q"


def default_settings_path() -> Path:
    """Return default settings JSON path under %LOCALAPPDATA%."""
    local_app_data = os.environ.get("LOCALAPPDATA")
    base_dir = Path(local_app_data) if local_app_data else Path.home() / ".win_translator"
    return base_dir / "WinTranslator" / "settings.json"


class SettingsStore:
    """Loads and saves AppSettings to a JSON file."""

    def __init__(self, settings_path: Path | None = None) -> None:
        self.settings_path = settings_path or default_settings_path()

    def load(self) -> AppSettings:
        """Load settings from disk, returning defaults if missing or invalid."""
        if not self.settings_path.exists():
            return AppSettings()
        try:
            raw = json.loads(self.settings_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return AppSettings()

        if not isinstance(raw, dict):
            return AppSettings()

        return AppSettings(
            run_on_startup=bool(raw.get("run_on_startup", False)),
            keep_in_tray=bool(raw.get("keep_in_tray", False)),
            auto_check_updates=bool(raw.get("auto_check_updates", True)),
            auto_install_updates=bool(raw.get("auto_install_updates", True)),
            update_url=str(raw.get("update_url", "")),
            global_hotkey=str(raw.get("global_hotkey", "Ctrl+Alt+Q")) or "Ctrl+Alt+Q",
        )

    def save(self, settings: AppSettings) -> None:
        """Persist settings to disk."""
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings_path.write_text(
            json.dumps(asdict(settings), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def build_startup_command(minimized: bool = False) -> str:
    """Build the command line stored in Windows Run registry key."""
    flag = " --startup" if minimized else ""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"{flag}'
    return f'"{sys.executable}" -m win_translator.app{flag}'


class StartupManager:
    """Manages Windows autostart entry in HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run."""

    def __init__(self, value_name: str = STARTUP_VALUE_NAME) -> None:
        self.value_name = value_name

    def is_enabled(self) -> bool:
        """Return True if the startup registry entry exists."""
        if winreg is None:
            return False
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_READ) as key:
                winreg.QueryValueEx(key, self.value_name)
                return True
        except FileNotFoundError:
            return False
        except OSError:
            return False

    def set_enabled(self, enabled: bool, minimized: bool = False) -> None:
        """Enable or disable Windows startup for WinTranslator."""
        if winreg is None:
            raise OSError("Windows Registry is not available on this platform.")

        if enabled:
            command = build_startup_command(minimized=minimized)
            with winreg.CreateKeyEx(
                winreg.HKEY_CURRENT_USER,
                RUN_KEY_PATH,
                0,
                winreg.KEY_SET_VALUE,
            ) as key:
                winreg.SetValueEx(key, self.value_name, 0, winreg.REG_SZ, command)
        else:
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    RUN_KEY_PATH,
                    0,
                    winreg.KEY_SET_VALUE,
                ) as key:
                    winreg.DeleteValue(key, self.value_name)
            except FileNotFoundError:
                pass
