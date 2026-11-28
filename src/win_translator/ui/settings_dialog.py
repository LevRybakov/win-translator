"""Settings dialog for WinTranslator."""

from __future__ import annotations

from typing import Callable

from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QKeySequenceEdit,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from win_translator import __version__
from win_translator.hotkey import DEFAULT_HOTKEY
from win_translator.settings import AppSettings


class SettingsDialog(QDialog):
    """Modal dialog for configuring startup, tray, and update behavior."""

    def __init__(
        self,
        settings: AppSettings,
        on_check_updates: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._on_check_updates = on_check_updates
        self.setWindowTitle("Настройки")
        self.setModal(True)
        self.setMinimumWidth(480)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        title = QLabel("Настройки приложения")
        title.setObjectName("AppTitle")
        root.addWidget(title)

        card = QFrame()
        card.setObjectName("PaneCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(14, 14, 14, 14)
        card_layout.setSpacing(10)

        self.startup_checkbox = QCheckBox("Запускать при старте Windows")
        self.startup_checkbox.setChecked(settings.run_on_startup)
        card_layout.addWidget(self.startup_checkbox)

        startup_hint = QLabel(
            "Автоматически запускать WinTranslator при входе в систему."
        )
        startup_hint.setObjectName("MutedLabel")
        startup_hint.setWordWrap(True)
        card_layout.addWidget(startup_hint)

        self.tray_checkbox = QCheckBox(
            "Постоянно держать запущенным (скрывать в трей)"
        )
        self.tray_checkbox.setChecked(settings.keep_in_tray)
        card_layout.addWidget(self.tray_checkbox)

        tray_hint = QLabel(
            "При закрытии окна приложение не завершится, а свернётся в системный трей."
        )
        tray_hint.setObjectName("MutedLabel")
        tray_hint.setWordWrap(True)
        card_layout.addWidget(tray_hint)

        hotkey_row = QHBoxLayout()
        hotkey_lbl = QLabel("Горячая клавиша вызова:")
        hotkey_row.addWidget(hotkey_lbl)

        self.hotkey_edit = QKeySequenceEdit(
            QKeySequence(settings.global_hotkey or DEFAULT_HOTKEY)
        )
        hotkey_row.addWidget(self.hotkey_edit, 1)

        reset_hotkey_btn = QPushButton("Сбросить")
        reset_hotkey_btn.clicked.connect(
            lambda: self.hotkey_edit.setKeySequence(QKeySequence(DEFAULT_HOTKEY))
        )
        hotkey_row.addWidget(reset_hotkey_btn)
        card_layout.addLayout(hotkey_row)

        root.addWidget(card)

        # Updates section
        updates_card = QFrame()
        updates_card.setObjectName("PaneCard")
        updates_layout = QVBoxLayout(updates_card)
        updates_layout.setContentsMargins(14, 14, 14, 14)
        updates_layout.setSpacing(10)

        self.auto_update_checkbox = QCheckBox(
            "Автоматически проверять обновления при запуске и в фоне"
        )
        self.auto_update_checkbox.setChecked(settings.auto_check_updates)
        updates_layout.addWidget(self.auto_update_checkbox)

        self.auto_install_checkbox = QCheckBox(
            "Скачивать и устанавливать обновления автоматически (без подтверждения)"
        )
        self.auto_install_checkbox.setChecked(settings.auto_install_updates)
        updates_layout.addWidget(self.auto_install_checkbox)

        url_label = QLabel("Источник обновлений (GitHub owner/repo или URL JSON):")
        url_label.setObjectName("MutedLabel")
        updates_layout.addWidget(url_label)

        self.update_url_edit = QLineEdit()
        self.update_url_edit.setPlaceholderText(
            "Например: username/win-translator или https://example.com/update.json"
        )
        self.update_url_edit.setText(settings.update_url)
        updates_layout.addWidget(self.update_url_edit)

        check_row = QHBoxLayout()
        version_lbl = QLabel(f"Текущая версия: {__version__}")
        version_lbl.setObjectName("MutedLabel")
        check_row.addWidget(version_lbl)
        check_row.addStretch(1)

        self.check_updates_btn = QPushButton("Проверить обновления")
        self.check_updates_btn.clicked.connect(self._handle_check_updates)
        check_row.addWidget(self.check_updates_btn)
        updates_layout.addLayout(check_row)

        root.addWidget(updates_card)

        buttons = QHBoxLayout()
        buttons.addStretch(1)

        cancel_btn = QPushButton("Отмена")
        cancel_btn.clicked.connect(self.reject)
        buttons.addWidget(cancel_btn)

        self.save_btn = QPushButton("Сохранить")
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.clicked.connect(self.accept)
        buttons.addWidget(self.save_btn)

        root.addLayout(buttons)

    def _handle_check_updates(self) -> None:
        if self._on_check_updates is not None:
            self._on_check_updates(self.update_url_edit.text().strip())

    def get_settings(self) -> AppSettings:
        """Return updated AppSettings from the dialog controls."""
        hotkey = self.hotkey_edit.keySequence().toString(QKeySequence.SequenceFormat.PortableText).strip()
        return AppSettings(
            run_on_startup=self.startup_checkbox.isChecked(),
            keep_in_tray=self.tray_checkbox.isChecked(),
            auto_check_updates=self.auto_update_checkbox.isChecked(),
            auto_install_updates=self.auto_install_checkbox.isChecked(),
            update_url=self.update_url_edit.text().strip(),
            global_hotkey=hotkey or DEFAULT_HOTKEY,
        )
