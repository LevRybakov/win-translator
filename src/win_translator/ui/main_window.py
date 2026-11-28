"""Main window for WinTranslator."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, QPoint, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QIcon, QKeySequence, QMouseEvent, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QSizeGrip,
    QSplitter,
    QSystemTrayIcon,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from win_translator import __version__
from win_translator.hotkey import GlobalHotkeyManager
from win_translator.languages import (
    SUPPORTED_LANGUAGES,
    Language,
    get_language_name,
)
from win_translator.settings import AppSettings, SettingsStore, StartupManager
from win_translator.storage import HistoryEntry, HistoryStore
from win_translator.translator import TranslationResult, TranslationService
from win_translator.ui.icon import create_app_icon
from win_translator.ui.settings_dialog import SettingsDialog
from win_translator.ui.styles import DARK_THEME, LIGHT_THEME
from win_translator.updater import (
    UpdateInfo,
    check_for_updates,
    download_update,
    launch_installer,
    resolve_update_url,
)

AUTO_UPDATE_INTERVAL_MS = 4 * 60 * 60 * 1000
AUTO_TRANSLATE_DELAY_MS = 1000
COMPACT_WINDOW_SIZE = QSize(400, 300)
NORMAL_WINDOW_SIZE = QSize(560, 520)


class _WorkerSignals(QObject):
    finished = Signal(int, object)
    failed = Signal(int, str, str)


class _UpdateSignals(QObject):
    checked = Signal(bool, object)
    check_failed = Signal(bool, str)
    download_progress = Signal(int, int)
    downloaded = Signal(bool, object)
    download_failed = Signal(bool, str)


class _UpdateCheckWorker(QRunnable):
    """Checks for a newer release in a background thread."""

    def __init__(self, feed_url: str, manual: bool) -> None:
        super().__init__()
        self.feed_url = feed_url
        self.manual = manual
        self.signals = _UpdateSignals()

    def run(self) -> None:
        try:
            info = check_for_updates(self.feed_url, current_version=__version__)
            self.signals.checked.emit(self.manual, info)
        except Exception as exc:
            self.signals.check_failed.emit(self.manual, str(exc))


class _UpdateDownloadWorker(QRunnable):
    """Downloads the update installer in a background thread."""

    def __init__(self, info: UpdateInfo, manual: bool = True) -> None:
        super().__init__()
        self.info = info
        self.manual = manual
        self.signals = _UpdateSignals()

    def run(self) -> None:
        try:
            path = download_update(
                download_url=self.info.download_url,
                asset_name=self.info.asset_name,
                progress_callback=lambda done, total: self.signals.download_progress.emit(
                    done, total
                ),
            )
            self.signals.downloaded.emit(self.manual, path)
        except Exception as exc:
            self.signals.download_failed.emit(self.manual, str(exc))


class _TranslationWorker(QRunnable):
    """Runs translation in a background thread pool."""

    def __init__(
        self,
        request_id: int,
        service: TranslationService,
        text: str,
        source_lang: str,
        target_lang: str,
    ) -> None:
        super().__init__()
        self.request_id = request_id
        self.service = service
        self.text = text
        self.source_lang = source_lang
        self.target_lang = target_lang
        self.signals = _WorkerSignals()

    def run(self) -> None:
        try:
            result = self.service.translate(
                text=self.text,
                source_lang=self.source_lang,
                target_lang=self.target_lang,
            )
            self.signals.finished.emit(self.request_id, result)
        except Exception as exc:
            self.signals.failed.emit(self.request_id, self.target_lang, str(exc))


@dataclass
class _LanguagePaneWidgets:
    lang: Language
    card: QFrame
    edit: QPlainTextEdit


class _HistoryItemWidget(QWidget):
    """Compact card widget for a single history or favorite item."""

    def __init__(
        self,
        entry: HistoryEntry,
        on_toggle_fav,
        on_delete,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.entry = entry

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 6, 8, 6)
        root.setSpacing(4)

        header = QHBoxLayout()
        header.setSpacing(6)

        lang_pair = QLabel(
            f"{get_language_name(entry.source_lang)} → {get_language_name(entry.target_lang)}"
        )
        lang_pair.setObjectName("MutedLabel")
        header.addWidget(lang_pair)
        header.addStretch(1)

        fav_btn = QPushButton("★" if entry.is_favorite else "☆")
        fav_btn.setObjectName("IconButton")
        fav_btn.setToolTip("Добавить в избранное / убрать из избранного")
        fav_btn.clicked.connect(lambda: on_toggle_fav(entry.id))
        header.addWidget(fav_btn)

        del_btn = QPushButton("✕")
        del_btn.setObjectName("IconButton")
        del_btn.setToolTip("Удалить запись")
        del_btn.clicked.connect(lambda: on_delete(entry.id))
        header.addWidget(del_btn)

        root.addLayout(header)

        source_preview = entry.source_text.replace("\n", " ")
        if len(source_preview) > 70:
            source_preview = source_preview[:67] + "..."
        source_lbl = QLabel(source_preview)
        source_lbl.setWordWrap(True)
        root.addWidget(source_lbl)

        target_preview = entry.translated_text.replace("\n", " ")
        if len(target_preview) > 70:
            target_preview = target_preview[:67] + "..."
        target_lbl = QLabel(target_preview)
        target_lbl.setObjectName("MutedLabel")
        target_lbl.setWordWrap(True)
        root.addWidget(target_lbl)


class MainWindow(QMainWindow):
    """Main desktop window for WinTranslator."""

    def __init__(
        self,
        translator: TranslationService | None = None,
        store: HistoryStore | None = None,
        settings_store: SettingsStore | None = None,
        startup_manager: StartupManager | None = None,
    ) -> None:
        super().__init__()
        self.translator = translator or TranslationService()
        self.store = store or HistoryStore()
        self.settings_store = settings_store or SettingsStore()
        self.startup_manager = startup_manager or StartupManager()
        self._settings: AppSettings = self.settings_store.load()
        self.thread_pool = QThreadPool.globalInstance()

        self._dark_mode = True
        self._compact_mode = False
        self._normal_size = NORMAL_WINDOW_SIZE
        self._drag_pos: QPoint | None = None
        self._request_id = 0
        self._active_source_lang: str = SUPPORTED_LANGUAGES[0].code
        self._pending_targets: set[str] = set()
        self._current_entries: dict[str, HistoryEntry] = {}
        self._suppress_auto_translate = False
        self._force_quit = False
        self._tray_notified = False
        self._tray_icon: QSystemTrayIcon | None = None
        self._update_in_progress = False
        self._progress_dialog: QProgressDialog | None = None
        self._hotkey_manager = GlobalHotkeyManager()
        self._hotkey_id = 1

        self.panes: dict[str, _LanguagePaneWidgets] = {}

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(AUTO_TRANSLATE_DELAY_MS)
        self._debounce_timer.timeout.connect(self.translate_now)

        self._update_timer = QTimer(self)
        self._update_timer.setInterval(AUTO_UPDATE_INTERVAL_MS)
        self._update_timer.timeout.connect(lambda: self.check_updates(manual=False))

        app_icon = create_app_icon()
        self.setWindowIcon(app_icon)
        self.setWindowTitle("WinTranslator")
        self.setWindowFlags(
            Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(NORMAL_WINDOW_SIZE)
        self.setMinimumSize(360, 280)

        self._build_ui()
        self._setup_tray(app_icon)
        self._apply_theme()
        self._refresh_lists()
        self._register_global_hotkey(show_warning=False)

        self._configure_auto_update_timer(trigger_startup_check=True)

    def _build_ui(self) -> None:
        root = QWidget()
        root.setObjectName("RootWidget")
        self.setCentralWidget(root)

        self._main_layout = QVBoxLayout(root)
        self._main_layout.setContentsMargins(12, 10, 12, 10)
        self._main_layout.setSpacing(8)

        # Custom frameless title bar with embedded window controls
        self.top_bar = QFrame()
        self.top_bar.setObjectName("TopBar")
        top_layout = QHBoxLayout(self.top_bar)
        top_layout.setContentsMargins(12, 6, 8, 6)
        top_layout.setSpacing(6)

        title = QLabel("WinTranslator")
        title.setObjectName("AppTitle")
        top_layout.addWidget(title)
        top_layout.addStretch(1)

        self.menu_btn = QPushButton("☰")
        self.menu_btn.setObjectName("MenuButton")
        self.menu_btn.setToolTip("Меню")

        self.main_menu = QMenu(self)
        self.history_action = self.main_menu.addAction("🕘 История")
        self.history_action.setCheckable(True)
        self.history_action.triggered.connect(
            lambda checked: self._toggle_side_panel_tab(0, checked)
        )

        self.favorites_action = self.main_menu.addAction("★ Избранное")
        self.favorites_action.setCheckable(True)
        self.favorites_action.triggered.connect(
            lambda checked: self._toggle_side_panel_tab(1, checked)
        )

        self.main_menu.addSeparator()

        self.auto_translate_action = self.main_menu.addAction("Автоперевод")
        self.auto_translate_action.setCheckable(True)
        self.auto_translate_action.setChecked(True)

        self.theme_action = self.main_menu.addAction("☀ Светлая тема")
        self.theme_action.triggered.connect(self._toggle_theme)

        self.main_menu.addSeparator()

        self.settings_action = self.main_menu.addAction("⚙ Настройки...")
        self.settings_action.triggered.connect(self._open_settings)

        self.update_action = self.main_menu.addAction("↻ Проверить обновления...")
        self.update_action.triggered.connect(lambda: self.check_updates(manual=True))

        self.menu_btn.setMenu(self.main_menu)
        top_layout.addWidget(self.menu_btn)

        self.minimize_btn = QPushButton("─")
        self.minimize_btn.setObjectName("WindowButton")
        self.minimize_btn.setToolTip("Свернуть")
        self.minimize_btn.clicked.connect(self.showMinimized)
        top_layout.addWidget(self.minimize_btn)

        self.compact_btn = QPushButton("◱")
        self.compact_btn.setObjectName("WindowButton")
        self.compact_btn.setCheckable(True)
        self.compact_btn.setToolTip("Компактный режим")
        self.compact_btn.clicked.connect(self._toggle_compact_mode)
        top_layout.addWidget(self.compact_btn)

        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("CloseButton")
        self.close_btn.setToolTip("Закрыть")
        self.close_btn.clicked.connect(self.close)
        top_layout.addWidget(self.close_btn)

        self._main_layout.addWidget(self.top_bar)

        # Body splitter: 3 stacked translation rows + optional history/favorites panel
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.setHandleWidth(8)
        self._main_layout.addWidget(splitter, 1)

        # Left workspace: three stacked language panes (RU, EN, TR)
        workspace = QWidget()
        self._panes_layout = QVBoxLayout(workspace)
        self._panes_layout.setContentsMargins(0, 0, 0, 0)
        self._panes_layout.setSpacing(8)

        for lang in SUPPORTED_LANGUAGES:
            pane = self._create_language_pane(lang)
            self.panes[lang.code] = pane
            self._panes_layout.addWidget(pane.card, 1)

        splitter.addWidget(workspace)

        # Right side panel (History & Favorites) - hidden by default, opened via menu
        self.side_panel = QFrame()
        self.side_panel.setObjectName("SidePanel")
        self.side_panel.setMinimumWidth(260)
        self.side_panel.setVisible(False)
        side_layout = QVBoxLayout(self.side_panel)
        side_layout.setContentsMargins(10, 10, 10, 10)
        side_layout.setSpacing(8)

        side_header = QHBoxLayout()
        side_header_lbl = QLabel("История и избранное")
        side_header_lbl.setObjectName("MutedLabel")
        side_header.addWidget(side_header_lbl)
        side_header.addStretch(1)
        self.side_close_btn = QPushButton("✕")
        self.side_close_btn.setObjectName("IconButton")
        self.side_close_btn.setToolTip("Скрыть панель")
        self.side_close_btn.clicked.connect(self._close_side_panel)
        side_header.addWidget(self.side_close_btn)
        side_layout.addLayout(side_header)

        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Поиск по истории и избранному...")
        self.search_edit.textChanged.connect(self._refresh_lists)
        side_layout.addWidget(self.search_edit)

        self.tabs = QTabWidget()
        self.history_list = QListWidget()
        self.history_list.itemClicked.connect(self._on_list_item_clicked)
        self.favorites_list = QListWidget()
        self.favorites_list.itemClicked.connect(self._on_list_item_clicked)

        self.tabs.addTab(self.history_list, "История")
        self.tabs.addTab(self.favorites_list, "Избранное")
        self.tabs.currentChanged.connect(self._sync_menu_panel_state)
        side_layout.addWidget(self.tabs, 1)

        clear_hist_btn = QPushButton("Очистить историю")
        clear_hist_btn.clicked.connect(self._clear_history)
        side_layout.addWidget(clear_hist_btn)

        splitter.addWidget(self.side_panel)
        splitter.setSizes([540, 280])

        # Bottom-right resize grip for frameless window
        grip_row = QHBoxLayout()
        grip_row.setContentsMargins(0, 0, 0, 0)
        grip_row.addStretch(1)
        self._size_grip = QSizeGrip(root)
        grip_row.addWidget(self._size_grip, 0, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom)
        self._main_layout.addLayout(grip_row)

        # Shortcuts
        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.translate_now)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self.translate_now)

    def _create_language_pane(self, lang: Language) -> _LanguagePaneWidgets:
        card = QFrame()
        card.setObjectName("PaneCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 6, 10, 8)
        card_layout.setSpacing(2)

        title_lbl = QLabel(lang.name)
        title_lbl.setObjectName("PaneTitle")
        card_layout.addWidget(title_lbl)

        edit = QPlainTextEdit()
        edit.setPlaceholderText(f"Введите текст ({lang.name.lower()})...")
        edit.textChanged.connect(lambda c=lang.code: self._on_pane_text_changed(c))
        card_layout.addWidget(edit, 1)

        return _LanguagePaneWidgets(
            lang=lang,
            card=card,
            edit=edit,
        )

    def _apply_theme(self) -> None:
        if self._dark_mode:
            self.setStyleSheet(DARK_THEME)
            self.theme_action.setText("☀ Светлая тема")
        else:
            self.setStyleSheet(LIGHT_THEME)
            self.theme_action.setText("🌙 Тёмная тема")

    def _toggle_theme(self) -> None:
        self._dark_mode = not self._dark_mode
        self._apply_theme()

    def _toggle_side_panel_tab(self, tab_index: int, checked: bool) -> None:
        if checked:
            self.tabs.setCurrentIndex(tab_index)
            self.side_panel.setVisible(True)
        elif self.side_panel.isVisible() and self.tabs.currentIndex() == tab_index:
            self.side_panel.setVisible(False)
        else:
            self.tabs.setCurrentIndex(tab_index)
            self.side_panel.setVisible(True)
        self._sync_menu_panel_state()

    def _close_side_panel(self) -> None:
        self.side_panel.setVisible(False)
        self._sync_menu_panel_state()

    def _sync_menu_panel_state(self) -> None:
        visible = self.side_panel.isVisible()
        current_tab = self.tabs.currentIndex()
        self.history_action.setChecked(visible and current_tab == 0)
        self.favorites_action.setChecked(visible and current_tab == 1)

    def _toggle_compact_mode(self, checked: bool) -> None:
        self._compact_mode = checked
        if checked:
            self._normal_size = self.size()
            if self.side_panel.isVisible():
                self._close_side_panel()
            self._main_layout.setContentsMargins(8, 6, 8, 6)
            self._main_layout.setSpacing(6)
            self._panes_layout.setSpacing(6)
            self.compact_btn.setToolTip("Обычный режим")
            self.resize(COMPACT_WINDOW_SIZE)
        else:
            self._main_layout.setContentsMargins(12, 10, 12, 10)
            self._main_layout.setSpacing(8)
            self._panes_layout.setSpacing(8)
            self.compact_btn.setToolTip("Компактный режим")
            self.resize(self._normal_size)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            child = self.childAt(event.position().toPoint())
            if not isinstance(child, (QPushButton, QPlainTextEdit, QLineEdit, QSizeGrip)):
                self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_pos is not None and (event.buttons() & Qt.MouseButton.LeftButton):
            self.move(event.globalPosition().toPoint() - self._drag_pos)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_pos = None
        super().mouseReleaseEvent(event)

    def _on_pane_text_changed(self, lang_code: str) -> None:
        if self._suppress_auto_translate:
            return

        pane = self.panes[lang_code]
        text = pane.edit.toPlainText()
        self._active_source_lang = lang_code

        if not text.strip():
            self._debounce_timer.stop()
            self._request_id += 1
            self._pending_targets.clear()
            self._current_entries.clear()
            self._suppress_auto_translate = True
            try:
                for code, other in self.panes.items():
                    if code != lang_code:
                        other.edit.clear()
            finally:
                self._suppress_auto_translate = False
            return

        if self.auto_translate_action.isChecked():
            self._debounce_timer.start()

    def translate_now(self, target_langs: list[str] | None = None) -> None:
        source_lang = self._active_source_lang
        source_pane = self.panes.get(source_lang)
        if source_pane is None:
            return

        text = source_pane.edit.toPlainText().strip()
        if not text:
            return

        targets = (
            target_langs
            if target_langs is not None
            else [code for code in self.panes if code != source_lang]
        )
        if not targets:
            return

        self._request_id += 1
        req_id = self._request_id
        self._pending_targets = set(targets)
        self._current_entries.pop(source_lang, None)

        for target_lang in targets:
            worker = _TranslationWorker(
                request_id=req_id,
                service=self.translator,
                text=text,
                source_lang=source_lang,
                target_lang=target_lang,
            )
            worker.signals.finished.connect(self._on_translation_finished)
            worker.signals.failed.connect(self._on_translation_failed)
            self.thread_pool.start(worker)

    def _on_translation_finished(self, request_id: int, result: TranslationResult) -> None:
        if request_id != self._request_id:
            return

        pane = self.panes.get(result.target_lang)
        if pane is None:
            return

        self._suppress_auto_translate = True
        try:
            pane.edit.setPlainText(result.translated_text)
        finally:
            self._suppress_auto_translate = False

        source_pane = self.panes.get(self._active_source_lang)
        source_text = source_pane.edit.toPlainText().strip() if source_pane else ""
        if source_text and result.translated_text and result.engine != "none":
            entry = self.store.add_entry(
                source_text=source_text,
                translated_text=result.translated_text,
                source_lang=result.source_lang,
                target_lang=result.target_lang,
                engine=result.engine,
            )
            self._current_entries[result.target_lang] = entry
        else:
            self._current_entries.pop(result.target_lang, None)

        self._pending_targets.discard(result.target_lang)

        if not self._pending_targets:
            self._refresh_lists()

    def _on_translation_failed(
        self,
        request_id: int,
        target_lang: str,
        error_message: str,
    ) -> None:
        if request_id != self._request_id:
            return
        self._pending_targets.discard(target_lang)

    def _clear_all(self) -> None:
        self._debounce_timer.stop()
        self._request_id += 1
        self._pending_targets.clear()
        self._current_entries.clear()

        self._suppress_auto_translate = True
        try:
            for pane in self.panes.values():
                pane.edit.clear()
        finally:
            self._suppress_auto_translate = False

    def _toggle_entry_favorite(self, entry_id: int) -> None:
        new_state = self.store.toggle_favorite(entry_id)
        for code, entry in list(self._current_entries.items()):
            if entry.id == entry_id:
                self._current_entries[code] = HistoryEntry(
                    id=entry.id,
                    source_text=entry.source_text,
                    translated_text=entry.translated_text,
                    source_lang=entry.source_lang,
                    target_lang=entry.target_lang,
                    engine=entry.engine,
                    is_favorite=new_state,
                    created_at=entry.created_at,
                )
        self._refresh_lists()

    def _delete_entry(self, entry_id: int) -> None:
        self.store.delete_entry(entry_id)
        for code, entry in list(self._current_entries.items()):
            if entry.id == entry_id:
                del self._current_entries[code]
        self._refresh_lists()

    def _clear_history(self) -> None:
        answer = QMessageBox.question(
            self,
            "Очистить историю",
            "Удалить всю историю переводов? Избранные переводы сохранятся.",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.store.clear_history(keep_favorites=True)
            self._refresh_lists()

    def _refresh_lists(self) -> None:
        query = self.search_edit.text()
        self._populate_list(
            self.history_list,
            self.store.list_entries(favorites_only=False, search=query),
        )
        self._populate_list(
            self.favorites_list,
            self.store.list_entries(favorites_only=True, search=query),
        )

    def _populate_list(
        self,
        list_widget: QListWidget,
        entries: list[HistoryEntry],
    ) -> None:
        list_widget.clear()
        for entry in entries:
            item = QListWidgetItem(list_widget)
            item.setData(Qt.ItemDataRole.UserRole, entry)
            widget = _HistoryItemWidget(
                entry=entry,
                on_toggle_fav=self._toggle_entry_favorite,
                on_delete=self._delete_entry,
            )
            item.setSizeHint(widget.sizeHint())
            list_widget.addItem(item)
            list_widget.setItemWidget(item, widget)

    def _on_list_item_clicked(self, item: QListWidgetItem) -> None:
        entry: HistoryEntry | None = item.data(Qt.ItemDataRole.UserRole)
        if entry is None:
            return

        source_code = (
            entry.source_lang
            if entry.source_lang in self.panes
            else SUPPORTED_LANGUAGES[0].code
        )
        self._active_source_lang = source_code

        self._debounce_timer.stop()
        self._current_entries.clear()

        self._suppress_auto_translate = True
        try:
            for pane in self.panes.values():
                pane.edit.clear()

            self.panes[source_code].edit.setPlainText(entry.source_text)

            if entry.target_lang in self.panes and entry.target_lang != source_code:
                tgt_pane = self.panes[entry.target_lang]
                tgt_pane.edit.setPlainText(entry.translated_text)
                self._current_entries[entry.target_lang] = entry
        finally:
            self._suppress_auto_translate = False

        remaining = [
            code
            for code in self.panes
            if code != source_code and code != entry.target_lang
        ]
        if remaining:
            self.translate_now(target_langs=remaining)

    def _setup_tray(self, app_icon: QIcon) -> None:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return

        tray = QSystemTrayIcon(app_icon, self)
        tray.setToolTip("WinTranslator")

        menu = QMenu(self)
        open_action = menu.addAction("Открыть WinTranslator")
        open_action.triggered.connect(self._restore_from_tray)
        update_action = menu.addAction("Проверить обновления...")
        update_action.triggered.connect(lambda: self.check_updates(manual=True))
        settings_action = menu.addAction("Настройки...")
        settings_action.triggered.connect(self._open_settings)
        menu.addSeparator()
        quit_action = menu.addAction("Выход")
        quit_action.triggered.connect(self._quit_application)

        tray.setContextMenu(menu)
        tray.activated.connect(self._on_tray_activated)
        self._tray_icon = tray
        self._update_tray_visibility()

    def _update_tray_visibility(self) -> None:
        if self._tray_icon is None:
            return
        if self._settings.keep_in_tray:
            self._tray_icon.show()
        else:
            self._tray_icon.hide()

    def _on_tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            if self.isVisible() and not self.isMinimized():
                self.hide()
            else:
                self._restore_from_tray()

    def _restore_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()
        pane = self.panes.get(self._active_source_lang)
        if pane is not None:
            pane.edit.setFocus()

    def _register_global_hotkey(self, show_warning: bool = False) -> bool:
        """Register the configured system-wide hotkey."""
        hwnd = int(self.winId())
        ok = self._hotkey_manager.register(
            hwnd=hwnd,
            hotkey=self._settings.global_hotkey,
            hotkey_id=self._hotkey_id,
        )
        if not ok and show_warning:
            QMessageBox.warning(
                self,
                "Горячая клавиша",
                f"Не удалось зарегистрировать комбинацию {self._settings.global_hotkey}.\n"
                "Возможно, она уже занята другой программой.",
            )
        return ok

    def _toggle_window_from_hotkey(self) -> None:
        """Show/focus or hide/minimize the window when the global hotkey is pressed."""
        if self.isVisible() and not self.isMinimized() and self.isActiveWindow():
            if self._settings.keep_in_tray:
                self.hide()
            else:
                self.showMinimized()
        else:
            self._restore_from_tray()

    def nativeEvent(self, eventType: object, message: object) -> tuple[bool, int]:  # noqa: N802
        if eventType in (b"windows_generic_MSG", "windows_generic_MSG"):
            if self._hotkey_manager.is_hotkey_message(message, self._hotkey_id):
                self._toggle_window_from_hotkey()
                return True, 0
        return super().nativeEvent(eventType, message)  # type: ignore[arg-type]

    def _open_settings(self) -> None:
        dialog = SettingsDialog(
            self._settings,
            on_check_updates=lambda url: self.check_updates(manual=True, feed_url=url),
            parent=self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        new_settings = dialog.get_settings()
        startup_changed = new_settings.run_on_startup != self._settings.run_on_startup
        tray_flag_changed = (
            new_settings.run_on_startup
            and new_settings.keep_in_tray != self._settings.keep_in_tray
        )
        if startup_changed or tray_flag_changed:
            try:
                self.startup_manager.set_enabled(
                    new_settings.run_on_startup,
                    minimized=new_settings.keep_in_tray,
                )
            except OSError as exc:
                QMessageBox.warning(
                    self,
                    "Автозапуск Windows",
                    f"Не удалось изменить параметр автозапуска:\n{exc}",
                )
                new_settings.run_on_startup = self._settings.run_on_startup

        hotkey_changed = new_settings.global_hotkey != self._settings.global_hotkey
        self._settings = new_settings
        self.settings_store.save(self._settings)
        self._update_tray_visibility()
        self._configure_auto_update_timer(trigger_startup_check=False)
        if hotkey_changed:
            self._register_global_hotkey(show_warning=True)

    def _quit_application(self) -> None:
        self._force_quit = True
        self.close()

    def _configure_auto_update_timer(self, trigger_startup_check: bool = False) -> None:
        """Start or stop periodic background update checks according to settings."""
        url = resolve_update_url(self._settings.update_url)
        if self._settings.auto_check_updates and url:
            if not self._update_timer.isActive():
                self._update_timer.start()
            if trigger_startup_check:
                QTimer.singleShot(2500, lambda: self.check_updates(manual=False))
        else:
            self._update_timer.stop()

    def check_updates(self, manual: bool = False, feed_url: str | None = None) -> None:
        """Start a background check for application updates."""
        if self._update_in_progress:
            return

        configured = feed_url if feed_url is not None else self._settings.update_url
        url = resolve_update_url(configured)
        if not url:
            if manual:
                QMessageBox.information(
                    self,
                    "Обновления",
                    "Укажите источник обновлений (например, owner/repo на GitHub) в настройках.",
                )
            return

        self._update_in_progress = True

        worker = _UpdateCheckWorker(feed_url=url, manual=manual)
        worker.signals.checked.connect(self._on_update_checked)
        worker.signals.check_failed.connect(self._on_update_check_failed)
        self.thread_pool.start(worker)

    def _on_update_checked(self, manual: bool, info: UpdateInfo | None) -> None:
        if info is None:
            self._update_in_progress = False
            if manual:
                QMessageBox.information(
                    self,
                    "Обновления",
                    f"У вас установлена актуальная версия WinTranslator ({__version__}).",
                )
            return

        if not manual and self._settings.auto_install_updates:
            self._start_update_download(info, manual=False)
            return

        notes = f"\n\nЧто нового:\n{info.release_notes[:400]}" if info.release_notes else ""
        answer = QMessageBox.question(
            self,
            "Доступно обновление",
            f"Доступна новая версия WinTranslator {info.version} (текущая {__version__})."
            f"{notes}\n\nСкачать и установить обновление сейчас?",
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._start_update_download(info, manual=manual)
        else:
            self._update_in_progress = False

    def _on_update_check_failed(self, manual: bool, error_message: str) -> None:
        self._update_in_progress = False
        if manual:
            QMessageBox.warning(self, "Ошибка обновления", error_message)

    def _start_update_download(self, info: UpdateInfo, manual: bool = True) -> None:
        if manual:
            self._progress_dialog = QProgressDialog(
                f"Загрузка WinTranslator {info.version}...",
                "",
                0,
                100,
                self,
            )
            self._progress_dialog.setWindowTitle("Обновление WinTranslator")
            self._progress_dialog.setCancelButton(None)
            self._progress_dialog.setWindowModality(Qt.WindowModality.WindowModal)
            self._progress_dialog.setValue(0)
            self._progress_dialog.show()

        worker = _UpdateDownloadWorker(info, manual=manual)
        worker.signals.download_progress.connect(self._on_update_download_progress)
        worker.signals.downloaded.connect(self._on_update_downloaded)
        worker.signals.download_failed.connect(self._on_update_download_failed)
        self.thread_pool.start(worker)

    def _on_update_download_progress(self, downloaded: int, total: int) -> None:
        if self._progress_dialog is None:
            return
        if total > 0:
            self._progress_dialog.setMaximum(100)
            self._progress_dialog.setValue(int(downloaded * 100 / total))
        else:
            self._progress_dialog.setMaximum(0)

    def _on_update_downloaded(self, manual: bool, installer_path: object) -> None:
        if self._progress_dialog is not None:
            self._progress_dialog.close()
            self._progress_dialog = None
        try:
            launch_installer(installer_path, silent=True)  # type: ignore[arg-type]
            self._quit_application()
        except Exception as exc:
            self._update_in_progress = False
            if manual:
                QMessageBox.warning(
                    self,
                    "Ошибка установки",
                    f"Не удалось запустить установщик:\n{exc}",
                )

    def _on_update_download_failed(self, manual: bool, error_message: str) -> None:
        self._update_in_progress = False
        if self._progress_dialog is not None:
            self._progress_dialog.close()
            self._progress_dialog = None
        if manual:
            QMessageBox.warning(self, "Ошибка загрузки", error_message)

    def should_start_minimized(self) -> bool:
        """Return True when launched at startup with keep-in-tray enabled."""
        return self._settings.keep_in_tray

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._settings.keep_in_tray and not self._force_quit:
            event.ignore()
            self.hide()
            if (
                self._tray_icon is not None
                and self._tray_icon.isVisible()
                and not self._tray_notified
            ):
                self._tray_notified = True
                self._tray_icon.showMessage(
                    "WinTranslator",
                    "Приложение свёрнуто в трей и продолжает работать.",
                    QSystemTrayIcon.MessageIcon.Information,
                    2500,
                )
            return

        self._hotkey_manager.unregister(int(self.winId()), self._hotkey_id)
        if self._tray_icon is not None:
            self._tray_icon.hide()
        super().closeEvent(event)
        app = QApplication.instance()
        if app is not None:
            app.quit()
