"""Central application state — owns data only, no Qt models."""

from __future__ import annotations

import os
from dataclasses import dataclass, field

import pygplates


@dataclass
class LoadedFeatureCollection:
    """A feature collection loaded from disk."""

    path: str
    feature_collection: pygplates.FeatureCollection
    shortname: str = ""

    def __post_init__(self):
        if not self.shortname:
            self.shortname = os.path.basename(self.path)


class Session:
    """Holds all application state: loaded collections, rotation model, project info."""

    def __init__(self) -> None:
        self._collections: list[LoadedFeatureCollection] = []
        self._rotation_model: pygplates.RotationModel | None = None
        self._rotation_model_path: str = ""
        self._project_file: str = ""
        self._project_dir: str = ""

    # -- Properties ----------------------------------------------------------

    @property
    def collections(self) -> list[LoadedFeatureCollection]:
        return self._collections

    @property
    def collection_names(self) -> list[str]:
        return [c.shortname for c in self._collections]

    @property
    def rotation_model(self) -> pygplates.RotationModel | None:
        return self._rotation_model

    @property
    def rotation_model_path(self) -> str:
        return self._rotation_model_path

    @property
    def project_file(self) -> str:
        return self._project_file

    @property
    def project_dir(self) -> str:
        return self._project_dir

    @property
    def all_features(self) -> list[pygplates.Feature]:
        """Flat list of every feature across all loaded collections."""
        return [f for c in self._collections for f in c.feature_collection]

    # -- Feature collections -------------------------------------------------

    def load_collections(self, paths: list[str]) -> list[LoadedFeatureCollection]:
        """Load feature collections from *paths*, skipping already-loaded ones.

        Returns the list of newly loaded collections (empty if all were duplicates).
        """
        existing_paths = {c.path for c in self._collections}
        new_paths = [p for p in paths if p not in existing_paths]

        added: list[LoadedFeatureCollection] = []
        for path in new_paths:
            lfc = LoadedFeatureCollection(path, pygplates.FeatureCollection(path))
            self._collections.append(lfc)
            added.append(lfc)

        return added

    def unload_collection(self, shortname: str) -> bool:
        """Remove a loaded collection by shortname. Returns True if found."""
        for i, c in enumerate(self._collections):
            if c.shortname == shortname:
                self._collections.pop(i)
                return True
        return False

    def reload_collections(self) -> None:
        """Re-read every loaded collection from disk."""
        for c in self._collections:
            c.feature_collection = pygplates.FeatureCollection(c.path)

    # -- Rotation model ------------------------------------------------------

    def load_rotation_model(self, path: str) -> None:
        self._rotation_model_path = path
        self._rotation_model = pygplates.RotationModel(path)

    def reload_rotation_model(self) -> None:
        if self._rotation_model_path:
            self._rotation_model = pygplates.RotationModel(self._rotation_model_path)

    # -- Project -------------------------------------------------------------

    def set_project(self, filepath: str) -> None:
        self._project_file = filepath
        self._project_dir = os.path.dirname(filepath)

    def reset(self) -> None:
        """Clear all state for a new project."""
        self._collections.clear()
        self._rotation_model = None
        self._rotation_model_path = ""
        self._project_file = ""
        self._project_dir = ""

    # -- Feature lookup helpers ----------------------------------------------

    def find_feature_by_id(self, feature_id: str) -> pygplates.Feature | None:
        """Find a single feature across all collections by its string ID."""
        for c in self._collections:
            for f in c.feature_collection:
                if f.get_feature_id().get_string() == feature_id:
                    return f
        return None
