"""Column index constants for the feature table model.

Every piece of code that reads/writes model columns should reference these
constants instead of bare integers.
"""

from enum import IntEnum


class Col(IntEnum):
    NAME = 0
    FEATURE_TYPE = 1
    GEOMETRY_TYPE = 2
    PLATE_ID = 3
    START_TIME = 4
    END_TIME = 5
    FEATURE_ID = 6
    COLLECTION = 7


COLUMN_HEADERS = [
    "Feature Name",
    "Feature Type",
    "Geometry Type",
    "Plate ID",
    "Start Time",
    "End Time",
    "Feature ID",
    "Feature Collection",
]

COLUMN_COUNT = len(COLUMN_HEADERS)
