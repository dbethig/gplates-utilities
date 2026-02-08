"""Single, configurable filter proxy that replaces both PolygonFilterModel and
LineFilterModel from the old codebase.

Configure which geometry type(s), feature type(s), plate IDs, and time window
to accept.  Any filter left empty is treated as "accept all".
"""

from PySide6.QtCore import QSortFilterProxyModel

from models.columns import Col


class FeatureFilterModel(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._geometry_types: list[str] = []
        self._feature_types: list[str] = []
        self._plate_ids: list[str] = []
        self._time: float = float("inf")

    # -- Filter configuration ------------------------------------------------

    def set_geometry_types(self, types: list[str]) -> None:
        """e.g. ["PolygonOnSphere"] or ["PolylineOnSphere"]."""
        self._geometry_types = types
        self.invalidateFilter()

    def set_feature_types(self, types: list[str]) -> None:
        """e.g. ["ContinentalRift", "SubductionZone"]."""
        self._feature_types = types
        self.invalidateFilter()

    def set_plate_ids(self, ids: list[str]) -> None:
        self._plate_ids = ids
        self.invalidateFilter()

    def set_time(self, time: float) -> None:
        self._time = time
        self.invalidateFilter()

    # -- Qt override ---------------------------------------------------------

    def filterAcceptsRow(self, source_row: int, _parent) -> bool:
        model = self.sourceModel()
        if model is None:
            return False

        geo = model.item(source_row, Col.GEOMETRY_TYPE)
        feat = model.item(source_row, Col.FEATURE_TYPE)
        pid = model.item(source_row, Col.PLATE_ID)
        start = model.item(source_row, Col.START_TIME)
        end = model.item(source_row, Col.END_TIME)

        if not all([geo, feat, pid, start, end]):
            return False

        if self._geometry_types and geo.text() not in self._geometry_types:
            return False

        if self._feature_types and feat.text() not in self._feature_types:
            return False

        if self._plate_ids and pid.text() not in self._plate_ids:
            return False

        start_val = float(start.text())
        end_val = float(end.text())
        if not (start_val >= self._time >= end_val):
            return False

        return True
