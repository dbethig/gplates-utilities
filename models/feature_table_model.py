"""QStandardItemModel that mirrors the Session's loaded features.

This is the single source-of-truth model that all views and filter proxies
read from.  It listens to Session changes and rebuilds rows as needed.
"""

from PySide6.QtGui import QStandardItem, QStandardItemModel

from core.session import LoadedFeatureCollection, Session
from models.columns import COLUMN_COUNT, COLUMN_HEADERS, Col


def _build_row(feature, collection_shortname: str) -> list[QStandardItem]:
    """Build one row of QStandardItems for a pygplates Feature."""
    start, end = feature.get_valid_time()
    return [
        QStandardItem(feature.get_name()),
        QStandardItem(feature.get_feature_type().get_name()),
        QStandardItem(type(feature.get_geometry()).__name__),
        QStandardItem(str(feature.get_reconstruction_plate_id())),
        QStandardItem(str(start)),
        QStandardItem(str(end)),
        QStandardItem(feature.get_feature_id().get_string()),
        QStandardItem(collection_shortname),
    ]


class FeatureTableModel(QStandardItemModel):
    """Flat table of every feature across all loaded collections."""

    def __init__(self, session: Session, parent=None):
        super().__init__(parent)
        self._session = session
        self._init_headers()

    def _init_headers(self):
        self.setColumnCount(COLUMN_COUNT)
        self.setHorizontalHeaderLabels(COLUMN_HEADERS)

    # -- Public API ----------------------------------------------------------

    def add_collections(self, collections: list[LoadedFeatureCollection]) -> None:
        """Append rows for newly loaded collections."""
        for lfc in collections:
            for feature in lfc.feature_collection:
                self.appendRow(_build_row(feature, lfc.shortname))

    def remove_collection(self, shortname: str) -> None:
        """Remove all rows belonging to *shortname*."""
        # Walk backwards so row indices stay valid during removal.
        for row in range(self.rowCount() - 1, -1, -1):
            item = self.item(row, Col.COLLECTION)
            if item and item.text() == shortname:
                self.removeRow(row)

    def rebuild(self) -> None:
        """Full rebuild from Session data (e.g. after reload from disk)."""
        self.removeRows(0, self.rowCount())
        self._init_headers()
        for lfc in self._session.collections:
            for feature in lfc.feature_collection:
                self.appendRow(_build_row(feature, lfc.shortname))

    def clear_all(self) -> None:
        """Remove every row (e.g. new project)."""
        self.removeRows(0, self.rowCount())
        self._init_headers()
