"""Unit tests for SettingsStore and StartupManager."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from win_translator import settings as settings_module
from win_translator.settings import AppSettings, SettingsStore, StartupManager


def test_settings_store_defaults_and_roundtrip(tmp_path: Path) -> None:
    store = SettingsStore(settings_path=tmp_path / "settings.json")
    initial = store.load()
    assert initial == AppSettings(run_on_startup=False, keep_in_tray=False)

    updated = AppSettings(run_on_startup=True, keep_in_tray=True, global_hotkey="Ctrl+Alt+T")
    store.save(updated)
    assert store.load() == updated


def test_settings_store_handles_corrupt_json(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{bad json", encoding="utf-8")
    store = SettingsStore(settings_path=path)
    assert store.load() == AppSettings(run_on_startup=False, keep_in_tray=False)


def test_startup_manager_enable_and_disable(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_key = MagicMock()
    fake_winreg = MagicMock()
    fake_winreg.HKEY_CURRENT_USER = 1
    fake_winreg.KEY_SET_VALUE = 2
    fake_winreg.KEY_READ = 3
    fake_winreg.REG_SZ = 4
    fake_winreg.CreateKeyEx.return_value.__enter__.return_value = fake_key
    fake_winreg.OpenKey.return_value.__enter__.return_value = fake_key

    monkeypatch.setattr(settings_module, "winreg", fake_winreg)
    manager = StartupManager(value_name="WinTranslatorTest")

    manager.set_enabled(True, minimized=True)
    fake_winreg.CreateKeyEx.assert_called_once()
    set_args = fake_winreg.SetValueEx.call_args[0]
    assert set_args[1] == "WinTranslatorTest"
    assert "--startup" in set_args[4]

    manager.set_enabled(False)
    fake_winreg.DeleteValue.assert_called_once_with(fake_key, "WinTranslatorTest")
