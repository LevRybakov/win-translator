"""Programmatic application and system tray icon."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap


def create_app_icon(size: int = 64) -> QIcon:
    """Create a crisp WinTranslator icon without requiring external asset files."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    margin = max(2, size // 16)
    rect_size = size - 2 * margin
    radius = max(6, size // 5)

    painter.setBrush(QColor("#3b6fd8"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(margin, margin, rect_size, rect_size, radius, radius)

    painter.setPen(QColor("#ffffff"))
    font = QFont("Segoe UI", max(10, int(size * 0.34)), QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "WT")
    painter.end()

    return QIcon(pixmap)
