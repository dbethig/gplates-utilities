"""View for splitting two line features at their intersection points."""

from os import path

from PySide6.QtCore import Slot
from PySide6.QtGui import QDoubleValidator, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.line_splitter import split_line_features
from core.session import Session
from models.columns import Col
from models.feature_filter_model import FeatureFilterModel
from models.feature_table_model import FeatureTableModel


class SplitLinesView(QWidget):
    """Central widget for the line-splitting workflow."""

    def __init__(self, session: Session, feature_model: FeatureTableModel, parent=None):
        super().__init__(parent)
        self._session = session
        self._feature_model = feature_model
        self._save_location = ""

        # Filter: only polyline features
        self._line_filter = FeatureFilterModel(self)
        self._line_filter.set_geometry_types(["PolylineOnSphere"])
        self._line_filter.setSourceModel(feature_model)

        self._build_ui()

    def _build_ui(self):
        # -- Controls --------------------------------------------------------
        time_label = QLabel("Split Time:")
        self._split_time = QLineEdit()
        self._split_time.setValidator(QDoubleValidator())
        self._split_time.editingFinished.connect(self._on_time_changed)

        plate_label = QLabel("Plate ID(s):")
        self._plate_filter = QLineEdit()
        self._plate_filter.setValidator(QRegularExpressionValidator(r"\d+(,\d*)*"))
        self._plate_filter.editingFinished.connect(self._on_plate_filter_changed)

        self._line_a_combo = QComboBox()
        self._line_a_combo.setModel(self._line_filter)
        self._line_a_combo.setModelColumn(Col.NAME)
        self._line_a_combo.setPlaceholderText("Select first line feature ...")

        self._line_b_combo = QComboBox()
        self._line_b_combo.setModel(self._line_filter)
        self._line_b_combo.setModelColumn(Col.NAME)
        self._line_b_combo.setPlaceholderText("Select second line feature ...")

        save_btn = QPushButton("Set Save Location")
        save_btn.clicked.connect(self._on_set_save_location)

        split_btn = QPushButton("Split")
        split_btn.clicked.connect(self._on_split)

        # -- Layouts ---------------------------------------------------------
        time_row = QHBoxLayout()
        time_row.addWidget(time_label)
        time_row.addWidget(self._split_time)

        plate_row = QHBoxLayout()
        plate_row.addWidget(plate_label)
        plate_row.addWidget(self._plate_filter)

        layout = QVBoxLayout()
        layout.addLayout(time_row)
        layout.addLayout(plate_row)
        layout.addSpacing(16)
        layout.addWidget(QLabel("Lines:"))
        layout.addWidget(self._line_a_combo)
        layout.addWidget(self._line_b_combo)
        layout.addWidget(QWidget(), 1)  # spacer
        layout.addWidget(save_btn)
        layout.addWidget(split_btn)
        self.setLayout(layout)

    # -- Slots ---------------------------------------------------------------

    @Slot()
    def _on_time_changed(self):
        text = self._split_time.text()
        if not text:
            return
        self._line_filter.set_time(float(text))

    @Slot()
    def _on_plate_filter_changed(self):
        text = self._plate_filter.text()
        ids = [s for s in text.split(",") if s] if text else []
        self._line_filter.set_plate_ids(ids)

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
        if self._line_a_combo.currentIndex() < 0 or self._line_b_combo.currentIndex() < 0:
            QMessageBox.critical(self, "Error", "Please select two lines to split.")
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

        # Resolve features
        id_a = self._line_filter.data(
            self._line_filter.index(self._line_a_combo.currentIndex(), Col.FEATURE_ID)
        )
        id_b = self._line_filter.data(
            self._line_filter.index(self._line_b_combo.currentIndex(), Col.FEATURE_ID)
        )

        line_a = self._session.find_feature_by_id(id_a)
        line_b = self._session.find_feature_by_id(id_b)

        if not line_a or not line_b:
            QMessageBox.critical(self, "Error", "Could not resolve the selected line features.")
            return

        split_time = float(self._split_time.text())
        fc = split_line_features(line_a, line_b, self._session.rotation_model, split_time)
        fc.write(self._save_location)

        QMessageBox.information(
            self, "Success",
            f"Successfully saved split lines: {path.realpath(self._save_location)}"
        )
