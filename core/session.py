import logging
import os
from dataclasses import dataclass
from typing import Any

import pygplates
from PyQt5.QtCore import QStringListModel, QModelIndex, Qt
from PyQt5.QtGui import QStandardItem, QStandardItemModel
from PyQt5.QtWidgets import QWidget

from .constants import FEATURE_MODEL_HEADERS, FEATURE_MODEL_COLUMN_COUNT

logger = logging.getLogger(__name__)


class LoadedFeatureCollection:
    """Wrapper for a loaded feature collection with path tracking."""

    def __init__(self, path: str, feature_collection: pygplates.FeatureCollection) -> None:
        self.path: str = path
        self.feature_collection: pygplates.FeatureCollection = feature_collection
        self.shortname: str = os.path.basename(path)


@dataclass
class FeatureData:
    feature_name: str
    feature_name_and_id: str
    feature_type: str
    geometry_type: str
    plate_id: str
    start_time: float
    end_time: float
    feature_id: str
    feature_collection: str
    reconstruction_method: str
    left_plate: str
    right_plate: str


class FeatureDataColumn:
    feature_name = 0
    feature_name_and_id = 1
    feature_type = 2
    geometry_type = 3
    plate_id = 4
    start_time = 5
    end_time = 6
    feature_id = 7
    feature_collection = 8
    reconstruction_method = 9
    left_plate = 10
    right_plate = 11


def extractFeatureDataFromRow(model: QStandardItemModel, row_num: int) -> FeatureData:
    """Extract feature data from a model row into a FeatureData dataclass.

    Optimized to minimize repeated method calls by caching item references.
    """
    # Get all items once to reduce repeated method calls
    items = [model.item(row_num, col) for col in range(FEATURE_MODEL_COLUMN_COUNT)]
    return FeatureData(
        items[0].text(),
        items[1].text(),
        items[2].text(),
        items[3].text(),
        items[4].text(),
        float(items[5].text()),
        float(items[6].text()),
        items[7].text(),
        items[8].text(),
        items[9].text(),
        items[10].text(),
        items[11].text(),
    )


def extractFeatureDataFromIndices(indices: list[QModelIndex]) -> FeatureData:
    """Extract feature data from model indices into a FeatureData dataclass."""
    return FeatureData(
        [i for i in indices if i.column() == 0][0],
        [i for i in indices if i.column() == 1][0],
        [i for i in indices if i.column() == 2][0],
        [i for i in indices if i.column() == 3][0],
        [i for i in indices if i.column() == 4][0],
        float([i for i in indices if i.column() == 5][0]),
        float([i for i in indices if i.column() == 6][0]),
        [i for i in indices if i.column() == 7][0],
        [i for i in indices if i.column() == 8][0],
        [i for i in indices if i.column() == 9][0],
        [i for i in indices if i.column() == 10][0],
        [i for i in indices if i.column() == 11][0],
    )


def create_feature_item(
    lfc: LoadedFeatureCollection, feature: pygplates.Feature
) -> list[QStandardItem]:
    """Create a list of QStandardItem from a pygplates Feature for the model."""
    feature_item: list[QStandardItem] = []

    feature_item.append(QStandardItem(feature.get_name()))  # Feature Name
    feature_item.append(
        QStandardItem(f"{feature.get_name()} ({feature.get_feature_id().get_string()})")
    )
    feature_item.append(
        QStandardItem(feature.get_feature_type().get_name())
    )  # Feature Type
    feature_item.append(
        QStandardItem(type(feature.get_geometry()).__name__)
    )  # Geometry Type
    feature_item.append(
        QStandardItem(str(feature.get_reconstruction_plate_id()))
    )  # Plate ID
    feature_item.append(QStandardItem(str(feature.get_valid_time()[0])))  # Start Time
    feature_item.append(QStandardItem(str(feature.get_valid_time()[1])))  # End Time
    feature_item.append(
        QStandardItem(feature.get_feature_id().get_string())
    )  # Feature ID
    feature_item.append(QStandardItem(lfc.shortname))  # Feature Collection (shortname)
    feature_item.append(
        QStandardItem(feature.get_reconstruction_method())
    )  # Feature Method
    feature_item.append(QStandardItem(str(feature.get_left_plate())))  # Left Plate
    feature_item.append(QStandardItem(str(feature.get_right_plate())))  # Right Plate
    return feature_item


class Session:
    def __init__(self) -> None:
        self.loaded_feature_collections: list[LoadedFeatureCollection] = []
        self.windows: list[QWidget] = []

        self._feature_collection_names = QStringListModel()
        self._feature_model = QStandardItemModel()
        self._feature_model.setColumnCount(FEATURE_MODEL_COLUMN_COUNT)
        self._feature_model.setHorizontalHeaderLabels(list(FEATURE_MODEL_HEADERS))

        self._rotationModel_path: str = ""
        self._rotationModel: pygplates.RotationModel = None
        self._rotationFeatureCollection: pygplates.FeatureCollection = None

        self._project_file: str = ""
        self._project_path: str = ""
        # TODO: Think about caring about dirty state
        # self._project_dirty: bool = False

        # Project settings for storing user preferences
        self.project_settings: dict = {}

    def reset_project(self) -> None:
        self._project_file = ""
        self.loaded_feature_collections.clear()
        self._rotationModel_path = ""
        self._rotationModel = None
        self.project_settings = {}

        self._feature_collection_names.setStringList([])
        self.reload_features()

    def set_project(self, project_file_path: str) -> None:
        self._project_file = project_file_path
        self._project_path = os.path.dirname(project_file_path)

    def load_rotation_model(self, path: str) -> None:
        """Load a rotation model from a file path (.rot or .grot format)."""
        try:
            self._rotationModel_path = path

            # Check if it's a GROT file and convert to FeatureCollection
            if path.lower().endswith('.grot'):
                from core.rotations import read_grot_file
                self._rotationFeatureCollection, _ = read_grot_file(path)
                # RotationModel expects a list of features
                rotation_features = [f for f in self._rotationFeatureCollection]
                self._rotationModel = pygplates.RotationModel(rotation_features)
            else:
                self._rotationFeatureCollection = pygplates.FeatureCollection(path)
                self._rotationModel = pygplates.RotationModel(path)
        except Exception as e:
            logger.error(f"Error loading rotation model: {e}", exc_info=True)
            raise

    def soft_reload_rotation_model(self) -> None:
        """Reload the rotation model from the in-memory feature collection."""
        if self._rotationModel_path == "":
            return

        self._rotationModel = pygplates.RotationModel(self._rotationFeatureCollection)

    def reload_rotation_model(self) -> None:
        """Reload the rotation model from disk."""
        if self._rotationModel_path == "":
            return

        self._rotationModel = pygplates.RotationModel(self._rotationModel_path)
        self._rotationFeatureCollection = pygplates.FeatureCollection(
            self._rotationModel_path
        )

    def get_feature_collection_model(self) -> QStringListModel:
        """Get the feature collection names model."""
        return self._feature_collection_names

    def get_feature_model(self) -> QStandardItemModel:
        """Get the feature model."""
        return self._feature_model

    @property
    def has_rotation_model(self) -> bool:
        """Check if a rotation model is loaded."""
        return self._rotationModel is not None

    def load_feature_collections(self, paths: list[str]) -> None:
        # Use set for O(1) lookup instead of O(n) list comprehension
        existing_paths = {lfc.path for lfc in self.loaded_feature_collections}
        new_paths = [p for p in paths if p not in existing_paths]

        if not new_paths:
            return

        for path in new_paths:
            lfc = LoadedFeatureCollection(path, pygplates.FeatureCollection(path))
            self.loaded_feature_collections.append(lfc)
            for feature in lfc.feature_collection:
                self._feature_model.appendRow(create_feature_item(lfc, feature))

        # Completely update our names model
        self._feature_collection_names.setStringList(
            [x.shortname for x in self.loaded_feature_collections]
        )

    def unload_feature_collection(self, shortname: str) -> None:
        """Unload a feature collection by its shortname."""
        lfc = next(
            filter(lambda x: x.shortname == shortname, self.loaded_feature_collections),
            None,
        )

        if not lfc:
            return

        self.loaded_feature_collections.remove(lfc)

        # Update Feature Collection name model
        index = self._feature_collection_names.stringList().index(shortname)
        self._feature_collection_names.removeRow(index)

        # Update Feature Model
        items = self._feature_model.findItems(
            shortname,
            Qt.MatchFlag.MatchFixedString,
            FeatureDataColumn.feature_collection,
        )
        for i in items:
            self._feature_model.removeRow(i.row())

    def reload_features(self) -> None:
        """Reload all feature collections from disk."""
        self._feature_model.removeRows(0, self._feature_model.rowCount())
        self._feature_model.setColumnCount(FEATURE_MODEL_COLUMN_COUNT)
        self._feature_model.setHorizontalHeaderLabels(list(FEATURE_MODEL_HEADERS))

        for lfc in self.loaded_feature_collections:
            lfc.feature_collection = pygplates.FeatureCollection(lfc.path)

            for feature in lfc.feature_collection:
                self._feature_model.appendRow(create_feature_item(lfc, feature))
