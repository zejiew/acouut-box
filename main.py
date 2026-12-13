import ctypes
import sys
from pathlib import Path

from PySide6.QtGui import QFont, QIcon
from PySide6.QtWidgets import QApplication

from app.database import Database
from app.styles import WHITE_MINIMAL_QSS
from app.ui.main_window import MainWindow


def get_resource_path(relative_path: str) -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = Path(__file__).resolve().parent
    return base / relative_path


def main() -> int:
    if sys.platform == "win32":
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AccountMagicBox.Desktop.1")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName("账号魔盒")
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))
    app.setStyleSheet(WHITE_MINIMAL_QSS)

    icon_path = get_resource_path("assets/app_icon.ico")
    if not icon_path.exists():
        icon_path = get_resource_path("assets/app_icon.png")
    app_icon = QIcon(str(icon_path)) if icon_path.exists() else QIcon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    db = Database()
    window = MainWindow(db, icon_path=get_resource_path("assets/app_icon.png"))
    if not app_icon.isNull():
        window.setWindowIcon(app_icon)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
