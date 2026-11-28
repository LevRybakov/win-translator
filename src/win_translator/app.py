"""Application entry point for WinTranslator."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from win_translator.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("WinTranslator")
    app.setOrganizationName("WinTranslator")
    app.setQuitOnLastWindowClosed(False)

    window = MainWindow()
    if "--startup" in sys.argv and window.should_start_minimized():
        pass
    else:
        window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
