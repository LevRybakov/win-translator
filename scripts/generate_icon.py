"""Generate assets/WinTranslator.ico from the programmatic PySide6 app icon."""

from __future__ import annotations

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPixmap


def _render_png(size: int) -> bytes:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)

    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    margin = max(1, size // 16)
    rect_size = size - 2 * margin
    radius = max(3, size // 5)

    painter.setBrush(QColor("#3b6fd8"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawRoundedRect(margin, margin, rect_size, rect_size, radius, radius)

    painter.setPen(QColor("#ffffff"))
    font = QFont("Segoe UI", max(6, int(size * 0.34)), QFont.Weight.Bold)
    painter.setFont(font)
    painter.drawText(pixmap.rect(), Qt.AlignmentFlag.AlignCenter, "WT")
    painter.end()

    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    pixmap.save(buf, "PNG")
    return bytes(buf.data())


def write_ico(output_path: Path, sizes: tuple[int, ...] = (16, 32, 48, 256)) -> None:
    """Write a multi-resolution ICO container with PNG-compressed frames."""
    frames = [(s, _render_png(s)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(frames))
    offset = 6 + 16 * len(frames)

    directory = bytearray()
    payload = bytearray()
    for size, png in frames:
        dim = 0 if size >= 256 else size
        directory.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset))
        payload.extend(png)
        offset += len(png)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(header + directory + payload)


if __name__ == "__main__":
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication.instance() or QGuiApplication([])
    project_root = Path(__file__).resolve().parent.parent
    ico_path = project_root / "assets" / "WinTranslator.ico"
    write_ico(ico_path)
    print(f"Generated {ico_path}")
