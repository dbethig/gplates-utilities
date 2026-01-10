"""
Constants for GPlates Utilities.

This module defines constants used throughout the application to avoid
magic strings and improve maintainability.
"""

from typing import Final

# Reconstruction methods
RECONSTRUCTION_BY_PLATE_ID: Final[str] = "ByPlateId"

HALF_STAGE_ROTATION: Final[str] = "HalfStageRotation"
HALF_STAGE_ROTATION_V2: Final[str] = "HalfStageRotationVersion2"
HALF_STAGE_ROTATION_V3: Final[str] = "HalfStageRotationVersion3"

# Set of all half-stage rotation methods for efficient membership testing
HALF_STAGE_METHODS: Final[frozenset[str]] = frozenset({
    HALF_STAGE_ROTATION,
    HALF_STAGE_ROTATION_V2,
    HALF_STAGE_ROTATION_V3,
})

# Feature model column headers
FEATURE_MODEL_HEADERS: Final[tuple[str, ...]] = (
    "Feature Name",
    "Feature Name (ID)",
    "Feature Type",
    "Geometry Type",
    "Plate ID",
    "Start Time",
    "End Time",
    "Feature ID",
    "Feature Collection",
    "Reconstruction Method",
    "Left Plate",
    "Right Plate",
)

FEATURE_MODEL_COLUMN_COUNT: Final[int] = len(FEATURE_MODEL_HEADERS)
