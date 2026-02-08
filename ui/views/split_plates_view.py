"""View for splitting polygon features using a rift / subduction zone line."""

from os import path

from PySide6.QtCore import Slot
from PySide6.QtGui import QDoubleValidator, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from core.plate_splitter import split_plate_features
from core.session import Session
from models.columns import Col
from models.feature_filter_model import FeatureFilterModel
from models.feature_table_model import FeatureTableModel
from ui.delegates import TimeDelegate


class SplitPlatesView(QWidget):
    """Central widget for the polygon-splitting workflow."""

    def __init__(self, session: Session, feature_model: FeatureTableModel, parent=None):
        super().__init__(parent)
        self._session = session
        self._feature_model = feature_model
        self._save_location = ""

        # Splitter filter: only lines that are rifts or subduction zones
        self._splitter_filter = FeatureFilterModel(self)
        self._splitter_filter.set_geometry_types(["PolylineOnSphere"])
        self._splitter_filter.set_feature_types(["ContinentalRift", "SubductionZone"])
        self._splitter_filter.setSourceModel(feature_model)

        # Polygon filter: only polygons
        self._polygon_filter = FeatureFilterModel(self)
        self._polygon_filter.set_geometry_types(["PolygonOnSphere"])
        self._polygon_filter.setSourceModel(feature_model)

        self._build_ui()

    def _build_ui(self):
        # -- Controls --------------------------------------------------------
        split_time_label = QLabel("Split Time:")
        self._split_time = QLineEdit()
        self._split_time.setValidator(QDoubleValidator())
        self._split_time.editingFinished.connect(self._on_time_changed)

        plate_id_label = QLabel("Plate ID(s):")
        self._plate_filter = QLineEdit()
        self._plate_filter.setValidator(QRegularExpressionValidator(r"\d+(,\d*)*"))
        self._plate_filter.editingFinished.connect(self._on_plate_filter_changed)

        self._splitter_combo = QComboBox()
        self._splitter_combo.setModel(self._splitter_filter)
        self._splitter_combo.setModelColumn(Col.NAME)
        self._splitter_combo.setPlaceholderText("Select splitter feature ...")

        save_btn = QPushButton("Set Save Location")
        save_btn.clicked.connect(self._on_set_save_location)

        split_btn = QPushButton("Split")
        split_btn.clicked.connect(self._on_split)

        # -- Feature tree view -----------------------------------------------
        self._tree = QTreeView()
        self._tree.setModel(self._polygon_filter)
        self._tree.setColumnHidden(Col.GEOMETRY_TYPE, True)
        self._tree.setItemDelegateForColumn(Col.START_TIME, TimeDelegate(self._tree))
        self._tree.setItemDelegateForColumn(Col.END_TIME, TimeDelegate(self._tree))
        self._tree.setSelectionMode(QAbstractItemView.SelectionMode.MultiSelection)
        self._tree.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._tree.setStyleSheet(
            "QTreeView::branch { background: palette(base); }"
            "QTreeView::branch:selected { background-color: rgb(34, 177, 76); }"
        )

        # -- Layouts ---------------------------------------------------------
        time_row = QHBoxLayout()
        time_row.addWidget(split_time_label)
        time_row.addWidget(self._split_time, 1)

        plate_row = QHBoxLayout()
        plate_row.addWidget(plate_id_label)
        plate_row.addWidget(self._plate_filter, 1)

        sidebar = QVBoxLayout()
        sidebar.addLayout(time_row)
        sidebar.addLayout(plate_row)
        sidebar.addWidget(self._splitter_combo)
        sidebar.addWidget(QWidget(), 1)  # spacer
        sidebar.addWidget(save_btn)
        sidebar.addWidget(split_btn)

        main = QHBoxLayout()
        main.addWidget(self._tree, 1)
        main.addLayout(sidebar)
        self.setLayout(main)

    # -- Slots ---------------------------------------------------------------

    @Slot()
    def _on_time_changed(self):
        text = self._split_time.text()
        if not text:
            return
        t = float(text)
        self._splitter_filter.set_time(t)
        self._polygon_filter.set_time(t)

    @Slot()
    def _on_plate_filter_changed(self):
        text = self._plate_filter.text()
        ids = [s for s in text.split(",") if s] if text else []
        self._polygon_filter.set_plate_ids(ids)

    @Slot()
    def _on_set_save_location(self):
        loc, _ = QFileDialog.getSaveFileName(
            self,
            "Set Resulting Feature Collection",
            self._session.project_dir or ".",
            "GPlates Markup Language (*.gpml)",
        )
        if loc:
            self._save_location = loc

    @Slot()
    def _on_split(self):
        # Validate inputs
        if self._splitter_combo.currentIndex() < 0:
            QMessageBox.critical(self, "Error", "No splitter feature selected!")
            return

        if not self._split_time.text():
            QMessageBox.critical(self, "Error", "No split time set!")
            return

        if not self._session.rotation_model:
            QMessageBox.critical(self, "Error", "No rotation model loaded!")
            return

        if not self._save_location:
            QMessageBox.critical(self, "Error", "No save location set!")
            return

        # Resolve the splitter feature
        splitter_id_index = self._splitter_filter.index(
            self._splitter_combo.currentIndex(), Col.FEATURE_ID
        )
        splitter_id = self._splitter_filter.data(splitter_id_index)
        splitter = self._session.find_feature_by_id(splitter_id)
        if not splitter:
            QMessageBox.critical(self, "Error", "Could not find the selected splitter feature!")
            return

        # Resolve selected polygon features
        selected_ids = [
            idx.data()
            for idx in self._tree.selectedIndexes()
            if idx.column() == Col.FEATURE_ID
        ]
        features = [f for fid in selected_ids if (f := self._session.find_feature_by_id(fid))]

        if not features:
            QMessageBox.critical(self, "Error", "No features selected!")
            return

        split_time = float(self._split_time.text())
        fc = split_plate_features(features, splitter, self._session.rotation_model, split_time)
        fc.write(self._save_location)

        QMessageBox.information(
            self, "Success",
            f"Successfully saved split features: {path.realpath(self._save_location)}"
        )
