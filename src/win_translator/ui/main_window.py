"""Main window for WinTranslator."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QObject, QPoint, QRunnable, QSize, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QIcon, QKeySequence, QMouseEvent, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QProgressDialog,
    QPushButton,
    QSizeGrip,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

from win_translator import __version__
from win_translator.hotkey import GlobalHotkeyManager
from win_translator.languages import (
    AUTO_LANGUAGE,
    SUPPORTED_LANGUAGES,
    Language,
    detect_language,
    get_language_name,
    get_target_languages,
)
from win_translator.settings import AppSettings, SettingsStore, StartupManager
from win_translator.storage import HistoryEntry, HistoryStore
from win_translator.translator import TranslationResult, TranslationService
from win_translator.ui.history_dialog import HistoryDialog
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
AUTO_TRANSLATE_DELAY_MS = 200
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


class _PrewarmWorker(QRunnable):
    """Warms up HTTP/TLS connection pool in the background."""

    def __init__(self, service: TranslationService) -> None:
        super().__init__()
        self.service = service

    def run(self) -> None:
        self.service.prewarm()


class _TranslationWorker(QRunnable):
    """Runs translation in a background thread pool."""

    def __init__(
        self,
        request_id: int,
        service: TranslationService,
        text: str,
        source_lang: str,
        target_lang: str,
        is_stale: Callable[[], bool] | None = None,
    ) -> None:
        super().__init__()
        self.request_id = request_id
        self.service = service
        self.text = text
        self.source_lang = source_lang
        self.target_lang = target_lang
        self._is_stale = is_stale
        self.signals = _WorkerSignals()

    def run(self) -> None:
        if self._is_stale is not None and self._is_stale():
            return
        try:
            result = self.service.translate(
                text=self.text,
                source_lang=self.source_lang,
                target_lang=self.target_lang,
            )
            if self._is_stale is not None and self._is_stale():
                return
            self.signals.finished.emit(self.request_id, result)
        except Exception as exc:
            if self._is_stale is not None and self._is_stale():
                return
            self.signals.failed.emit(self.request_id, self.target_lang, str(exc))


@dataclass
class _OutputPaneWidgets:
    target_lang: str
    card: QFrame
    title_label: QLabel
    copy_btn: QPushButton
    edit: QPlainTextEdit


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
        self._source_confident: bool = False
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

        self.output_panes: list[_OutputPaneWidgets] = []

        self._debounce_timer = QTimer(self)
        self._debounce_timer.setSingleShot(True)
        self._debounce_timer.setInterval(AUTO_TRANSLATE_DELAY_MS)
        self._debounce_timer.timeout.connect(self.translate_now)

        self._update_timer = QTimer(self)
        self._update_timer.setInterval(AUTO_UPDATE_INTERVAL_MS)
        self._update_timer.timeout.connect(lambda: self.check_updates(manual=False))

        self._startup_update_timer = QTimer(self)
        self._startup_update_timer.setSingleShot(True)
        self._startup_update_timer.setInterval(2500)
        self._startup_update_timer.timeout.connect(lambda: self.check_updates(manual=False))

        self._prewarm_timer = QTimer(self)
        self._prewarm_timer.setSingleShot(True)
        self._prewarm_timer.setInterval(250)
        self._prewarm_timer.timeout.connect(self._prewarm_translator)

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
        self._register_global_hotkey(show_warning=False)

        self._configure_auto_update_timer(trigger_startup_check=True)
        self._prewarm_timer.start()

    def _prewarm_translator(self) -> None:
        self.thread_pool.start(_PrewarmWorker(self.translator))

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
        self.history_action = self.main_menu.addAction("🕘 История...")
        self.history_action.triggered.connect(self._open_history)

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

        # Workspace: single input pane on top + two detected target output panes below
        workspace = QWidget()
        self._panes_layout = QVBoxLayout(workspace)
        self._panes_layout.setContentsMargins(0, 0, 0, 0)
        self._panes_layout.setSpacing(8)

        self.input_card = self._create_input_pane()
        self._panes_layout.addWidget(self.input_card, 1)

        for idx, lang in enumerate(get_target_languages(self._active_source_lang)):
            pane = self._create_output_pane(lang, idx)
            self.output_panes.append(pane)
            self._panes_layout.addWidget(pane.card, 1)

        self._main_layout.addWidget(workspace, 1)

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

    def _create_input_pane(self) -> QFrame:
        card = QFrame()
        card.setObjectName("PaneCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 6, 10, 8)
        card_layout.setSpacing(4)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)

        title_lbl = QLabel("Исходный текст")
        title_lbl.setObjectName("PaneTitle")
        header.addWidget(title_lbl)

        self.detected_lang_badge = QLabel(AUTO_LANGUAGE.name)
        self.detected_lang_badge.setObjectName("SourceBadge")
        header.addWidget(self.detected_lang_badge)
        header.addStretch(1)

        self.clear_btn = QPushButton("✕")
        self.clear_btn.setObjectName("PaneActionButton")
        self.clear_btn.setToolTip("Очистить")
        self.clear_btn.clicked.connect(self._clear_all)
        header.addWidget(self.clear_btn)

        card_layout.addLayout(header)

        self.input_edit = QPlainTextEdit()
        self.input_edit.setPlaceholderText("Введите или вставьте текст (RU / EN / TR)...")
        self.input_edit.textChanged.connect(self._on_input_text_changed)
        card_layout.addWidget(self.input_edit, 1)

        return card

    def _create_output_pane(self, lang: Language, index: int) -> _OutputPaneWidgets:
        card = QFrame()
        card.setObjectName("PaneCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(10, 6, 10, 8)
        card_layout.setSpacing(4)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(8)

        title_lbl = QLabel(lang.name)
        title_lbl.setObjectName("PaneTitle")
        header.addWidget(title_lbl)
        header.addStretch(1)

        copy_btn = QPushButton("Копировать")
        copy_btn.setObjectName("PaneActionButton")
        copy_btn.setToolTip("Копировать перевод")
        copy_btn.clicked.connect(lambda _checked=False, i=index: self._copy_output(i))
        header.addWidget(copy_btn)

        card_layout.addLayout(header)

        edit = QPlainTextEdit()
        edit.setReadOnly(True)
        edit.setPlaceholderText("Перевод появится здесь...")
        card_layout.addWidget(edit, 1)

        return _OutputPaneWidgets(
            target_lang=lang.code,
            card=card,
            title_label=title_lbl,
            copy_btn=copy_btn,
            edit=edit,
        )

    def _copy_output(self, index: int) -> None:
        if not (0 <= index < len(self.output_panes)):
            return
        pane = self.output_panes[index]
        text = pane.edit.toPlainText().strip()
        if not text:
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
            pane.copy_btn.setText("✓")
            QTimer.singleShot(
                1000,
                lambda i=index: self.output_panes[i].copy_btn.setText("Копировать"),
            )

    def _get_output_pane(self, lang_code: str) -> _OutputPaneWidgets | None:
        for pane in self.output_panes:
            if pane.target_lang == lang_code:
                return pane
        return None

    def _update_detected_badge(self, lang_code: str | None) -> None:
        if lang_code is None:
            self.detected_lang_badge.setText(AUTO_LANGUAGE.name)
        else:
            self.detected_lang_badge.setText(get_language_name(lang_code))

    def _set_output_targets(self, languages: list[Language]) -> None:
        self._suppress_auto_translate = True
        try:
            for pane, lang in zip(self.output_panes, languages):
                if pane.target_lang != lang.code:
                    pane.target_lang = lang.code
                    pane.title_label.setText(lang.name)
                    pane.edit.clear()
        finally:
            self._suppress_auto_translate = False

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

    def _toggle_compact_mode(self, checked: bool) -> None:
        self._compact_mode = checked
        if checked:
            self._normal_size = self.size()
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
            if not isinstance(child, (QPushButton, QPlainTextEdit, QSizeGrip)):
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

    def _on_input_text_changed(self) -> None:
        if self._suppress_auto_translate:
            return

        text = self.input_edit.toPlainText()
        if not text.strip():
            self._debounce_timer.stop()
            self._request_id += 1
            self._pending_targets.clear()
            self._current_entries.clear()
            self._active_source_lang = SUPPORTED_LANGUAGES[0].code
            self._source_confident = False
            self._update_detected_badge(None)
            self._set_output_targets(get_target_languages(self._active_source_lang))
            self._suppress_auto_translate = True
            try:
                for pane in self.output_panes:
                    pane.edit.clear()
            finally:
                self._suppress_auto_translate = False
            return

        detected_code, is_confident = detect_language(text)
        self._active_source_lang = detected_code
        self._source_confident = is_confident
        self._update_detected_badge(detected_code)
        self._set_output_targets(get_target_languages(detected_code))

        if self.auto_translate_action.isChecked():
            self._debounce_timer.start()

    def _dispatch_translation(
        self,
        req_id: int,
        text: str,
        source_lang: str,
        target_lang: str,
    ) -> None:
        cached = self.translator.get_cached(
            text=text,
            source_lang=source_lang,
            target_lang=target_lang,
        )
        if cached is not None:
            self._on_translation_finished(req_id, cached)
            return

        worker = _TranslationWorker(
            request_id=req_id,
            service=self.translator,
            text=text,
            source_lang=source_lang,
            target_lang=target_lang,
            is_stale=lambda expected_id=req_id: expected_id != self._request_id,
        )
        worker.signals.finished.connect(self._on_translation_finished)
        worker.signals.failed.connect(self._on_translation_failed)
        self.thread_pool.start(worker)

    def translate_now(self, target_langs: list[str] | None = None) -> None:
        text = self.input_edit.toPlainText().strip()
        if not text:
            return

        source_lang = self._active_source_lang
        targets = (
            target_langs
            if target_langs is not None
            else [pane.target_lang for pane in self.output_panes]
        )
        if not targets:
            return

        self._request_id += 1
        req_id = self._request_id
        self._pending_targets = set(targets)
        self._current_entries.clear()

        if not self._source_confident:
            probe_target = "ru" if "ru" in targets else targets[0]
            self._dispatch_translation(
                req_id=req_id,
                text=text,
                source_lang="auto",
                target_lang=probe_target,
            )
            return

        for target_lang in targets:
            self._dispatch_translation(
                req_id=req_id,
                text=text,
                source_lang=source_lang,
                target_lang=target_lang,
            )

    def _on_translation_finished(self, request_id: int, result: TranslationResult) -> None:
        if request_id != self._request_id:
            return

        source_text = self.input_edit.toPlainText().strip()
        detected = result.detected_source_lang
        if not self._source_confident:
            resolved_source = detected or self._active_source_lang
            self._source_confident = True
            self._active_source_lang = resolved_source
            self._update_detected_badge(resolved_source)
            new_targets = get_target_languages(resolved_source)
            self._set_output_targets(new_targets)
            self._pending_targets = {lang.code for lang in new_targets}
            for lang in new_targets:
                if lang.code != result.target_lang and source_text:
                    self._dispatch_translation(
                        req_id=request_id,
                        text=source_text,
                        source_lang=resolved_source,
                        target_lang=lang.code,
                    )

        pane = self._get_output_pane(result.target_lang)
        if pane is None:
            self._pending_targets.discard(result.target_lang)
            return

        self._suppress_auto_translate = True
        try:
            pane.edit.setPlainText(result.translated_text)
        finally:
            self._suppress_auto_translate = False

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
        self._active_source_lang = SUPPORTED_LANGUAGES[0].code
        self._source_confident = False
        self._update_detected_badge(None)
        self._set_output_targets(get_target_languages(self._active_source_lang))

        self._suppress_auto_translate = True
        try:
            self.input_edit.clear()
            for pane in self.output_panes:
                pane.edit.clear()
        finally:
            self._suppress_auto_translate = False

    def _open_history(self) -> None:
        dialog = HistoryDialog(
            store=self.store,
            on_select_entry=self._apply_history_entry,
            parent=self,
        )
        dialog.exec()

    def _apply_history_entry(self, entry: HistoryEntry) -> None:
        supported_codes = {lang.code for lang in SUPPORTED_LANGUAGES}
        if entry.source_lang in supported_codes:
            source_code = entry.source_lang
            confident = True
        else:
            source_code, confident = detect_language(entry.source_text)

        self._active_source_lang = source_code
        self._source_confident = confident
        self._debounce_timer.stop()
        self._current_entries.clear()

        self._update_detected_badge(source_code)
        self._set_output_targets(get_target_languages(source_code))

        self._suppress_auto_translate = True
        try:
            for pane in self.output_panes:
                pane.edit.clear()

            self.input_edit.setPlainText(entry.source_text)

            tgt_pane = self._get_output_pane(entry.target_lang)
            if tgt_pane is not None:
                tgt_pane.edit.setPlainText(entry.translated_text)
                self._current_entries[entry.target_lang] = entry
        finally:
            self._suppress_auto_translate = False

        remaining = [
            pane.target_lang
            for pane in self.output_panes
            if pane.target_lang != entry.target_lang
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
        self.input_edit.setFocus()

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
                self._startup_update_timer.start()
        else:
            self._update_timer.stop()
            self._startup_update_timer.stop()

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

        self._debounce_timer.stop()
        self._update_timer.stop()
        self._startup_update_timer.stop()
        self._prewarm_timer.stop()
        self._hotkey_manager.unregister(int(self.winId()), self._hotkey_id)
        if self._tray_icon is not None:
            self._tray_icon.hide()
            self._tray_icon.deleteLater()
            self._tray_icon = None
        super().closeEvent(event)
        app = QApplication.instance()
        if app is not None:
            app.quit()
