"""Dialog for adding / removing loaded feature collections."""

from PySide6.QtCore import QStringListModel, Slot
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListView,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.session import Session
from models.feature_table_model import FeatureTableModel


class FeatureCollectionManager(QWidget):
    """Standalone window listing loaded collections with Add / Remove buttons."""

    def __init__(self, session: Session, feature_model: FeatureTableModel, parent=None):
        super().__init__(parent)
        self._session = session
        self._feature_model = feature_model
        self._names_model = QStringListModel()

        self.setWindowTitle("Manage Feature Collections — GPlates Utilities")

        # List view
        self._list = QListView()
        self._list.setModel(self._names_model)
        self._list.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self._list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._list.clicked.connect(self._on_selection_changed)

        # Buttons
        add_btn = QPushButton("Add")
        add_btn.clicked.connect(self._on_add)

        self._remove_btn = QPushButton("Remove")
        self._remove_btn.setEnabled(False)
        self._remove_btn.clicked.connect(self._on_remove)

        btn_layout = QHBoxLayout()
        btn_layout.addWidget(add_btn)
        btn_layout.addWidget(self._remove_btn)

        layout = QVBoxLayout()
        layout.addWidget(QLabel("Loaded feature collections:"))
        layout.addWidget(self._list)
        layout.addLayout(btn_layout)
        self.setLayout(layout)

    # -- Keep name list in sync ----------------------------------------------

    def refresh_names(self) -> None:
        self._names_model.setStringList(self._session.collection_names)

    # -- Slots ---------------------------------------------------------------

    @Slot()
    def _on_selection_changed(self):
        self._remove_btn.setEnabled(True)

    @Slot()
    def _on_add(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Open Feature Collection(s)",
            self._session.project_dir or ".",
            "GPlates Markup Language (*.gpml)",
        )
        if not paths:
            return
        added = self._session.load_collections(paths)
        if added:
            self._feature_model.add_collections(added)
            self.refresh_names()

    @Slot()
    def _on_remove(self):
        index = self._list.currentIndex()
        if not index.isValid():
            return

        name = index.data()
        self._remove_btn.setEnabled(False)

        answer = QMessageBox.warning(
            self,
            "Remove Feature Collection",
            f"Are you sure you want to remove '{name}' from this project?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self._session.unload_collection(name)
            self._feature_model.remove_collection(name)
            self.refresh_names()
