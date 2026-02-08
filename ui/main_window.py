"""Main application window — menus, toolbar, and view switching."""

from PySide6.QtCore import QSize, Slot
from PySide6.QtGui import QActionGroup, QIcon
from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QWidget

from core.session import Session
from models.feature_table_model import FeatureTableModel
from ui.feature_collection_manager import FeatureCollectionManager
from ui.views.split_lines_view import SplitLinesView
from ui.views.split_plates_view import SplitPlatesView
from util.project_storage import load_project, save_project


class MainWindow(QMainWindow):
    def __init__(self, session: Session, parent=None):
        super().__init__(parent)
        self._session = session
        self._feature_model = FeatureTableModel(session)
        self._collection_manager = FeatureCollectionManager(session, self._feature_model)

        self.setWindowTitle("GPlates Utilities")

        self._build_menu()
        self._build_toolbar()

        # Default to the polygon-splitting view
        self._show_split_plates_view()

    # -- Menu ----------------------------------------------------------------

    def _build_menu(self):
        file_menu = self.menuBar().addMenu("File")

        file_menu.addAction("New Project", self._new_project)
        file_menu.addAction("Open Project", self._open_project)
        file_menu.addAction("Save Project", self._save_project)
        file_menu.addSeparator()
        file_menu.addAction("Manage Feature Collections", self._show_collection_manager)
        file_menu.addAction("Open Feature Collection(s)", self._open_collections)
        file_menu.addAction("Open Rotation Model", self._open_rotation_model)
        file_menu.addSeparator()
        file_menu.addAction("Reload Files", self._reload_files)

    # -- Toolbar -------------------------------------------------------------

    def _build_toolbar(self):
        toolbar = self.addToolBar("Views")
        toolbar.setIconSize(QSize(32, 32))

        split_plates = toolbar.addAction(
            QIcon("./media/icons/plate_split_256.png"), "Split Plates"
        )
        split_plates.triggered.connect(self._show_split_plates_view)

        split_lines = toolbar.addAction(
            QIcon("./media/icons/line_split_256.png"), "Split Lines"
        )
        split_lines.triggered.connect(self._show_split_lines_view)

        group = QActionGroup(self)
        group.addAction(split_plates)
        group.addAction(split_lines)
        group.setExclusive(True)

    # -- View switching ------------------------------------------------------

    @Slot()
    def _show_split_plates_view(self):
        self.resize(950, 400)
        self.setCentralWidget(SplitPlatesView(self._session, self._feature_model))

    @Slot()
    def _show_split_lines_view(self):
        self.resize(400, 400)
        self.setCentralWidget(SplitLinesView(self._session, self._feature_model))

    # -- File menu slots -----------------------------------------------------

    @Slot()
    def _new_project(self):
        self._session.reset()
        self._feature_model.clear_all()
        self._collection_manager.refresh_names()

    @Slot()
    def _open_project(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open Project", ".", "Project files (*.json)"
        )
        if not path:
            return
        error = load_project(self._session, path)
        if error:
            QMessageBox.critical(self, "Error", f"Failed to load project:\n{error}")
        else:
            self._feature_model.rebuild()
            self._collection_manager.refresh_names()

    @Slot()
    def _save_project(self):
        filepath = self._session.project_file
        if not filepath:
            filepath, _ = QFileDialog.getSaveFileName(
                self, "Save Project", ".", "Project files (*.json)"
            )
        if not filepath:
            return
        error = save_project(self._session, filepath)
        if error:
            QMessageBox.critical(self, "Error", f"Failed to save project:\n{error}")

    @Slot()
    def _show_collection_manager(self):
        self._collection_manager.refresh_names()
        self._collection_manager.show()
        self._collection_manager.raise_()

    @Slot()
    def _open_collections(self):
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
            self._collection_manager.refresh_names()

    @Slot()
    def _open_rotation_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Open Rotation Model",
            self._session.project_dir or ".",
            "PLATES4 rotation (*.rot)",
        )
        if path:
            self._session.load_rotation_model(path)

    @Slot()
    def _reload_files(self):
        self._session.reload_collections()
        self._session.reload_rotation_model()
        self._feature_model.rebuild()
