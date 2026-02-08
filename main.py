import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from core.session import Session
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon("./media/logo.png"))

    session = Session()

    window = MainWindow(session)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
