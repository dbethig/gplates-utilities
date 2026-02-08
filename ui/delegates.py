"""Custom item delegates for feature table views."""

from PySide6.QtCore import QLocale, QObject
from PySide6.QtWidgets import QStyledItemDelegate


class TimeDelegate(QStyledItemDelegate):
    """Renders geological time values, replacing infinities with readable text."""

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)

    def displayText(self, value: str, _locale: QLocale) -> str:
        if value == "-inf":
            return "Distant Future"
        if value == "inf":
            return "Distant Past"
        return value
