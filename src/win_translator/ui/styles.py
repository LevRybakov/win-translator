"""Modern Windows 11-inspired Light and Dark QSS themes."""

DARK_THEME = """
QMainWindow {
    background: transparent;
}

QDialog, QWidget#RootWidget {
    background-color: #181a1f;
    color: #e6e8ec;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QWidget#RootWidget {
    border: 1px solid #2e333d;
    border-radius: 12px;
}

QFrame#TopBar, QFrame#PaneCard {
    background-color: #21242b;
    border: 1px solid #2e333d;
    border-radius: 10px;
}

QFrame#TopBar {
    border-radius: 9px;
}

QLabel#AppTitle {
    font-size: 14px;
    font-weight: 600;
    color: #f3f4f6;
}

QLabel#PaneTitle {
    font-size: 11px;
    font-weight: 600;
    color: #9ca3af;
}

QLabel#SourceBadge {
    background-color: #253659;
    color: #93c5fd;
    border: 1px solid #3b6fd8;
    border-radius: 5px;
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#MutedLabel {
    color: #9ca3af;
    font-size: 12px;
}

QLabel#StatusLabel {
    color: #9ca3af;
    font-size: 12px;
}

QComboBox {
    background-color: #2a2e37;
    color: #f3f4f6;
    border: 1px solid #3a404d;
    border-radius: 7px;
    padding: 6px 12px;
    min-height: 22px;
}

QComboBox:hover {
    border-color: #5b8def;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #21242b;
    color: #f3f4f6;
    border: 1px solid #3a404d;
    selection-background-color: #3b6fd8;
}

QPlainTextEdit {
    background-color: transparent;
    color: #f3f4f6;
    border: none;
    font-size: 15px;
    selection-background-color: #3b6fd8;
}

QLineEdit {
    background-color: #2a2e37;
    color: #f3f4f6;
    border: 1px solid #3a404d;
    border-radius: 7px;
    padding: 6px 10px;
}

QLineEdit:focus {
    border-color: #5b8def;
}

QPushButton {
    background-color: #2a2e37;
    color: #e6e8ec;
    border: 1px solid #3a404d;
    border-radius: 7px;
    padding: 6px 12px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #343944;
    border-color: #4c5466;
}

QPushButton:pressed {
    background-color: #252932;
}

QPushButton:disabled {
    color: #6b7280;
    background-color: #22252c;
    border-color: #2c303a;
}

QPushButton#PrimaryButton {
    background-color: #3b6fd8;
    color: #ffffff;
    border: 1px solid #4a7ee6;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #4a7ee6;
}

QPushButton#PrimaryButton:pressed {
    background-color: #315ec0;
}

QPushButton#IconButton {
    padding: 5px 9px;
    min-width: 28px;
}

QPushButton#PaneActionButton {
    background-color: transparent;
    color: #6b7280;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 500;
}

QPushButton#PaneActionButton:hover {
    background-color: #e5e7eb;
    color: #111827;
    border-color: #d1d5db;
}

QPushButton#PaneActionButton:pressed {
    background-color: #d1d5db;
}

QPushButton#PaneActionButton {
    background-color: transparent;
    color: #9ca3af;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 500;
}

QPushButton#PaneActionButton:hover {
    background-color: #2e333d;
    color: #f3f4f6;
    border-color: #3a404d;
}

QPushButton#PaneActionButton:pressed {
    background-color: #252932;
}

QCheckBox {
    spacing: 6px;
    color: #d1d5db;
}

QTabWidget::pane {
    border: none;
}

QTabBar::tab {
    background-color: transparent;
    color: #9ca3af;
    padding: 7px 14px;
    border-bottom: 2px solid transparent;
    font-weight: 500;
}

QTabBar::tab:selected {
    color: #f3f4f6;
    border-bottom: 2px solid #5b8def;
}

QListWidget {
    background-color: transparent;
    border: none;
    outline: none;
}

QListWidget::item {
    background-color: #282c34;
    border: 1px solid #323742;
    border-radius: 8px;
    margin-bottom: 6px;
    padding: 4px;
}

QListWidget::item:selected {
    border-color: #5b8def;
    background-color: #2d3340;
}

QPushButton#MenuButton::menu-indicator {
    width: 0px;
}

QPushButton#MenuButton, QPushButton#WindowButton, QPushButton#CloseButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 4px 8px;
    min-width: 28px;
    min-height: 22px;
    font-size: 13px;
}

QPushButton#MenuButton:hover, QPushButton#WindowButton:hover {
    background-color: #2e333d;
    border-color: #3a404d;
}

QPushButton#WindowButton:checked {
    background-color: #253659;
    color: #93c5fd;
    border-color: #3b6fd8;
}

QPushButton#CloseButton:hover {
    background-color: #e81123;
    color: #ffffff;
    border-color: #e81123;
}

QPushButton#CloseButton:pressed {
    background-color: #b50d1c;
    color: #ffffff;
}

QSizeGrip {
    background: transparent;
    width: 12px;
    height: 12px;
}

QMenu {
    background-color: #21242b;
    color: #e6e8ec;
    border: 1px solid #3a404d;
    border-radius: 8px;
    padding: 6px;
}

QMenu::item {
    padding: 7px 24px 7px 14px;
    border-radius: 6px;
}

QMenu::item:selected {
    background-color: #3b6fd8;
    color: #ffffff;
}

QMenu::separator {
    height: 1px;
    background-color: #2e333d;
    margin: 5px 8px;
}
"""

LIGHT_THEME = """
QMainWindow {
    background: transparent;
}

QDialog, QWidget#RootWidget {
    background-color: #f3f5f8;
    color: #1f2937;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}

QWidget#RootWidget {
    border: 1px solid #d5dbe5;
    border-radius: 12px;
}

QFrame#TopBar, QFrame#PaneCard {
    background-color: #ffffff;
    border: 1px solid #e2e6ed;
    border-radius: 10px;
}

QFrame#TopBar {
    border-radius: 9px;
}

QLabel#AppTitle {
    font-size: 14px;
    font-weight: 600;
    color: #111827;
}

QLabel#PaneTitle {
    font-size: 11px;
    font-weight: 600;
    color: #6b7280;
}

QLabel#SourceBadge {
    background-color: #dbeafe;
    color: #1d4ed8;
    border: 1px solid #93c5fd;
    border-radius: 5px;
    padding: 2px 7px;
    font-size: 11px;
    font-weight: 600;
}

QLabel#MutedLabel {
    color: #6b7280;
    font-size: 12px;
}

QLabel#StatusLabel {
    color: #6b7280;
    font-size: 12px;
}

QComboBox {
    background-color: #f9fafb;
    color: #111827;
    border: 1px solid #d1d5db;
    border-radius: 7px;
    padding: 6px 12px;
    min-height: 22px;
}

QComboBox:hover {
    border-color: #3b6fd8;
}

QComboBox::drop-down {
    border: none;
    width: 24px;
}

QComboBox QAbstractItemView {
    background-color: #ffffff;
    color: #111827;
    border: 1px solid #d1d5db;
    selection-background-color: #e0ebff;
    selection-color: #111827;
}

QPlainTextEdit {
    background-color: transparent;
    color: #111827;
    border: none;
    font-size: 15px;
    selection-background-color: #bfdbfe;
}

QLineEdit {
    background-color: #f9fafb;
    color: #111827;
    border: 1px solid #d1d5db;
    border-radius: 7px;
    padding: 6px 10px;
}

QLineEdit:focus {
    border-color: #3b6fd8;
}

QPushButton {
    background-color: #f9fafb;
    color: #1f2937;
    border: 1px solid #d1d5db;
    border-radius: 7px;
    padding: 6px 12px;
    font-weight: 500;
}

QPushButton:hover {
    background-color: #eef2f7;
    border-color: #9ca3af;
}

QPushButton:pressed {
    background-color: #e5e7eb;
}

QPushButton:disabled {
    color: #9ca3af;
    background-color: #f3f4f6;
    border-color: #e5e7eb;
}

QPushButton#PrimaryButton {
    background-color: #2563eb;
    color: #ffffff;
    border: 1px solid #1d4ed8;
    font-weight: 600;
}

QPushButton#PrimaryButton:hover {
    background-color: #1d4ed8;
}

QPushButton#PrimaryButton:pressed {
    background-color: #1e40af;
}

QPushButton#IconButton {
    padding: 5px 9px;
    min-width: 28px;
}

QPushButton#PaneActionButton {
    background-color: transparent;
    color: #6b7280;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 500;
}

QPushButton#PaneActionButton:hover {
    background-color: #e5e7eb;
    color: #111827;
    border-color: #d1d5db;
}

QPushButton#PaneActionButton:pressed {
    background-color: #d1d5db;
}

QPushButton#PaneActionButton {
    background-color: transparent;
    color: #9ca3af;
    border: 1px solid transparent;
    border-radius: 5px;
    padding: 1px 7px;
    font-size: 11px;
    font-weight: 500;
}

QPushButton#PaneActionButton:hover {
    background-color: #2e333d;
    color: #f3f4f6;
    border-color: #3a404d;
}

QPushButton#PaneActionButton:pressed {
    background-color: #252932;
}

QCheckBox {
    spacing: 6px;
    color: #374151;
}

QTabWidget::pane {
    border: none;
}

QTabBar::tab {
    background-color: transparent;
    color: #6b7280;
    padding: 7px 14px;
    border-bottom: 2px solid transparent;
    font-weight: 500;
}

QTabBar::tab:selected {
    color: #111827;
    border-bottom: 2px solid #2563eb;
}

QListWidget {
    background-color: transparent;
    border: none;
    outline: none;
}

QListWidget::item {
    background-color: #f9fafb;
    border: 1px solid #e5e7eb;
    border-radius: 8px;
    margin-bottom: 6px;
    padding: 4px;
}

QListWidget::item:selected {
    border-color: #2563eb;
    background-color: #eff6ff;
}

QPushButton#MenuButton::menu-indicator {
    width: 0px;
}

QPushButton#MenuButton, QPushButton#WindowButton, QPushButton#CloseButton {
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 4px 8px;
    min-width: 28px;
    min-height: 22px;
    font-size: 13px;
}

QPushButton#MenuButton:hover, QPushButton#WindowButton:hover {
    background-color: #2e333d;
    border-color: #3a404d;
}

QPushButton#WindowButton:checked {
    background-color: #253659;
    color: #93c5fd;
    border-color: #3b6fd8;
}

QPushButton#CloseButton:hover {
    background-color: #e81123;
    color: #ffffff;
    border-color: #e81123;
}

QPushButton#CloseButton:pressed {
    background-color: #b50d1c;
    color: #ffffff;
}

QSizeGrip {
    background: transparent;
    width: 12px;
    height: 12px;
}

QMenu {
    background-color: #ffffff;
    color: #1f2937;
    border: 1px solid #d1d5db;
    border-radius: 8px;
    padding: 6px;
}

QMenu::item {
    padding: 7px 24px 7px 14px;
    border-radius: 6px;
}

QMenu::item:selected {
    background-color: #e0ebff;
    color: #111827;
}

QMenu::separator {
    height: 1px;
    background-color: #e2e6ed;
    margin: 5px 8px;
}
"""
