"""Smoke tests for MainWindow UI."""

import os
from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QVBoxLayout

from win_translator.languages import SUPPORTED_LANGUAGES
from win_translator.settings import AppSettings, SettingsStore, StartupManager
from win_translator.storage import HistoryStore
from win_translator.translator import TranslationResult, TranslationService
from win_translator.ui.main_window import MainWindow
from win_translator.ui.settings_dialog import SettingsDialog


class _FakeTranslator(TranslationService):
    def translate(
        self,
        text: str,
        source_lang: str = "auto",
        target_lang: str = "ru",
    ) -> TranslationResult:
        return TranslationResult(
            translated_text=f"[{target_lang}] {text}",
            source_lang=source_lang,
            target_lang=target_lang,
            engine="FakeEngine",
        )


def test_only_three_languages_supported() -> None:
    assert [lang.code for lang in SUPPORTED_LANGUAGES] == ["ru", "en", "tr"]


def test_main_window_smoke(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    assert app is not None

    store = HistoryStore(db_path=tmp_path / "ui_test.db")
    settings_store = SettingsStore(settings_path=tmp_path / "settings.json")
    window = MainWindow(
        translator=_FakeTranslator(),
        store=store,
        settings_store=settings_store,
    )

    assert list(window.panes.keys()) == ["ru", "en", "tr"]
    assert all(not pane.edit.isReadOnly() for pane in window.panes.values())
    assert isinstance(window._panes_layout, QVBoxLayout)
    assert bool(window.windowFlags() & Qt.WindowType.FramelessWindowHint)
    assert window._debounce_timer.interval() == 1000
    assert not hasattr(window, "translate_btn")
    assert not hasattr(window, "clear_all_btn")
    assert not hasattr(window, "status_lbl")

    # Whitespace-only input must not start auto-translate timer or run translation
    window.panes["en"].edit.setPlainText("   ")
    assert window._debounce_timer.isActive() is False
    window.translate_now()
    window.thread_pool.waitForDone(2000)
    app.processEvents()
    assert window.panes["ru"].edit.toPlainText() == ""
    assert window.history_list.count() == 0

    # Type in English pane -> arms 1s timer and translates simultaneously to Russian and Turkish
    window.panes["en"].edit.setPlainText("Hello")
    assert window._active_source_lang == "en"
    assert window._debounce_timer.isActive() is True
    window.translate_now()
    window.thread_pool.waitForDone(2000)
    app.processEvents()

    assert window.panes["ru"].edit.toPlainText() == "[ru] Hello"
    assert window.panes["tr"].edit.toPlainText() == "[tr] Hello"
    assert window.history_list.count() == 2

    # Clear all panes
    window._clear_all()
    assert all(pane.edit.toPlainText() == "" for pane in window.panes.values())

    # Custom window buttons (minimize, compact, close) and side panel behavior
    window.show()
    assert window.minimize_btn.isVisible() is True
    assert window.compact_btn.isVisible() is True
    assert window.close_btn.isVisible() is True

    normal_size = window.size()
    window.compact_btn.click()
    assert window._compact_mode is True
    assert window.size() != normal_size
    window.compact_btn.click()
    assert window._compact_mode is False

    assert window.side_panel.isVisible() is False
    assert window.menu_btn.menu() is window.main_menu
    window.history_action.trigger()
    assert window.side_panel.isVisible() is True
    assert window.tabs.currentIndex() == 0
    window.favorites_action.trigger()
    assert window.side_panel.isVisible() is True
    assert window.tabs.currentIndex() == 1
    window.side_close_btn.click()
    assert window.side_panel.isVisible() is False

    window.close()


class _FakeStartupManager(StartupManager):
    def __init__(self) -> None:
        super().__init__()
        self.calls: list[tuple[bool, bool]] = []

    def is_enabled(self) -> bool:
        return bool(self.calls and self.calls[-1][0])

    def set_enabled(self, enabled: bool, minimized: bool = False) -> None:
        self.calls.append((enabled, minimized))


def test_settings_dialog_and_keep_in_tray_close_behavior(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    assert app is not None

    settings_store = SettingsStore(settings_path=tmp_path / "settings.json")
    settings_store.save(AppSettings(run_on_startup=True, keep_in_tray=True))
    startup_mgr = _FakeStartupManager()

    dialog = SettingsDialog(settings_store.load())
    assert dialog.startup_checkbox.isChecked() is True
    assert dialog.tray_checkbox.isChecked() is True
    assert dialog.hotkey_edit.keySequence().toString() == "Ctrl+Alt+Q"
    dialog.startup_checkbox.setChecked(False)
    assert dialog.get_settings() == AppSettings(
        run_on_startup=False,
        keep_in_tray=True,
        global_hotkey="Ctrl+Alt+Q",
    )
    dialog.close()

    window = MainWindow(
        translator=_FakeTranslator(),
        store=HistoryStore(db_path=tmp_path / "tray_test.db"),
        settings_store=settings_store,
        startup_manager=startup_mgr,
    )
    window.show()
    assert window.isVisible() is True

    # Closing with keep_in_tray=True hides the window instead of closing
    window.close()
    assert window.isVisible() is False

    # Force quit actually closes
    window._quit_application()
    assert window._force_quit is True


def test_silent_auto_update_installs_without_prompts(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    assert app is not None

    settings_store = SettingsStore(settings_path=tmp_path / "settings.json")
    settings_store.save(
        AppSettings(
            auto_check_updates=True,
            auto_install_updates=True,
            update_url="owner/repo",
        )
    )
    window = MainWindow(
        translator=_FakeTranslator(),
        store=HistoryStore(db_path=tmp_path / "auto_update.db"),
        settings_store=settings_store,
        startup_manager=_FakeStartupManager(),
    )

    from win_translator.ui import main_window as main_window_module
    from win_translator.updater import UpdateInfo

    launched: list[tuple[Path, bool]] = []
    monkeypatch.setattr(
        main_window_module,
        "launch_installer",
        lambda path, silent=True: launched.append((Path(path), silent)),
    )
    monkeypatch.setattr(
        main_window_module.QMessageBox,
        "question",
        lambda *args, **kwargs: pytest.fail("QMessageBox.question must not be called"),
    )

    started_downloads: list[tuple[UpdateInfo, bool]] = []
    monkeypatch.setattr(
        window,
        "_start_update_download",
        lambda info, manual=True: started_downloads.append((info, manual)),
    )

    info = UpdateInfo(version="2.0.0", download_url="https://example.com/Setup.exe")
    window._on_update_checked(manual=False, info=info)
    assert started_downloads == [(info, False)]

    fake_installer = tmp_path / "WinTranslatorSetup.exe"
    window._on_update_downloaded(manual=False, installer_path=fake_installer)
    assert launched == [(fake_installer, True)]
    assert window._force_quit is True
