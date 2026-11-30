"""History dialog for WinTranslator."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from win_translator.languages import get_language_name
from win_translator.storage import HistoryEntry, HistoryStore


class _HistoryItemWidget(QWidget):
    """Compact card widget for a single history entry."""

    def __init__(
        self,
        entry: HistoryEntry,
        on_delete: Callable[[int], None],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.entry = entry

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(6)

        lang_pair = QLabel(
            f"{get_language_name(entry.source_lang)} → {get_language_name(entry.target_lang)}"
        )
        lang_pair.setObjectName("MutedLabel")
        header.addWidget(lang_pair)
        header.addStretch(1)

        del_btn = QPushButton("✕")
        del_btn.setObjectName("IconButton")
        del_btn.setToolTip("Удалить запись")
        del_btn.clicked.connect(lambda: on_delete(entry.id))
        header.addWidget(del_btn)

        root.addLayout(header)

        source_preview = entry.source_text.replace("\n", " ")
        if len(source_preview) > 140:
            source_preview = source_preview[:137] + "..."
        source_lbl = QLabel(source_preview)
        source_lbl.setWordWrap(True)
        root.addWidget(source_lbl)

        target_preview = entry.translated_text.replace("\n", " ")
        if len(target_preview) > 140:
            target_preview = target_preview[:137] + "..."
        target_lbl = QLabel(target_preview)
        target_lbl.setObjectName("MutedLabel")
        target_lbl.setWordWrap(True)
        root.addWidget(target_lbl)


class HistoryDialog(QDialog):
    """Modal dialog for browsing, searching, and managing translation history."""

    def __init__(
        self,
        store: HistoryStore,
        on_select_entry: Callable[[HistoryEntry], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.store = store
        self._on_select_entry = on_select_entry
        self.selected_entry: HistoryEntry | None = None

        self.setWindowTitle("История переводов")
        self.setModal(True)
        self.resize(640, 520)
        self.setMinimumSize(520, 420)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        title = QLabel("История переводов")
        title.setObjectName("AppTitle")
        root.addWidget(title)

        card = QFrame()
        card.setObjectName("PaneCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 12, 12, 12)
        card_layout.setSpacing(10)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по истории...")
        self.search_edit.textChanged.connect(self.refresh)
        card_layout.addWidget(self.search_edit)

        self.history_list = QListWidget()
        self.history_list.itemClicked.connect(self._on_item_clicked)
        card_layout.addWidget(self.history_list, 1)

        root.addWidget(card, 1)

        buttons = QHBoxLayout()
        self.clear_btn = QPushButton("Очистить историю")
        self.clear_btn.clicked.connect(self._clear_history)
        buttons.addWidget(self.clear_btn)

        buttons.addStretch(1)

        self.close_btn = QPushButton("Закрыть")
        self.close_btn.clicked.connect(self.reject)
        buttons.addWidget(self.close_btn)

        root.addLayout(buttons)

        self.refresh()

    def refresh(self) -> None:
        """Reload history entries filtered by the current search query."""
        query = self.search_edit.text()
        entries = self.store.list_entries(search=query)
        self.history_list.clear()
        for entry in entries:
            item = QListWidgetItem(self.history_list)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            widget = _HistoryItemWidget(
                entry=entry,
                on_delete=self._delete_entry,
            )
            item.setSizeHint(widget.sizeHint())
            self.history_list.addItem(item)
            self.history_list.setItemWidget(item, widget)
        self.clear_btn.setEnabled(bool(entries) or bool(query.strip()))

    def _delete_entry(self, entry_id: int) -> None:
        self.store.delete_entry(entry_id)
        self.refresh()

    def _clear_history(self) -> None:
        answer = QMessageBox.question(
            self,
            "Очистить историю",
            "Удалить всю историю переводов?",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.store.clear_history()
            self.refresh()

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        entry: HistoryEntry | None = item.data(Qt.ItemDataRole.UserRole)
        if entry is None:
            return
        self.selected_entry = entry
        if self._on_select_entry is not None:
            self._on_select_entry(entry)
        self.accept()
