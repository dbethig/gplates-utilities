"""Split two line features at their intersection points."""

from __future__ import annotations

import pygplates
from pygplates import (
    Feature,
    FeatureCollection,
    ReconstructSnapshot,
    RotationModel,
    reverse_reconstruct,
)

from core.arc_geometry import get_arc_intersection


def split_line_features(
    line_a: Feature,
    line_b: Feature,
    rotation_model: RotationModel,
    split_time: float,
) -> FeatureCollection:
    """Split two line features at their intersections at *split_time*.

    Returns a FeatureCollection with all resulting line segments,
    reverse-reconstructed back to present-day coordinates.
    """
    fc = FeatureCollection([line_a, line_b])
    snapshot = ReconstructSnapshot(fc, rotation_model, split_time)
    recs = snapshot.get_reconstructed_geometries()

    segments_a, segments_b = _split_lines(
        recs[0].get_reconstructed_geometry(),
        recs[1].get_reconstructed_geometry(),
    )

    result = FeatureCollection()

    for idx, seg in enumerate(segments_a):
        feat = _create_split_feature(line_a, seg, idx, split_time)
        result.add(feat)

    for idx, seg in enumerate(segments_b):
        feat = _create_split_feature(line_b, seg, idx, split_time)
        result.add(feat)

    reverse_reconstruct(result, rotation_model, split_time)
    return result


def _create_split_feature(
    original: Feature,
    geometry: pygplates.PolylineOnSphere,
    index: int,
    split_time: float,
) -> Feature:
    """Create a new feature that inherits metadata from *original*."""
    feat = Feature.create_reconstructable_feature(
        original.get_feature_type(),
        geometry,
        f"{original.get_name()} [{index}]",
        "",
        (split_time, original.get_valid_time()[1]),
    )

    if original.get_reconstruction_method() == "ByPlateID":
        feat.set_reconstruction_plate_id(original.get_reconstruction_plate_id())
    else:
        feat.set_left_plate(original.get_left_plate())
        feat.set_right_plate(original.get_right_plate())

    feat.set_reconstruction_method(original.get_reconstruction_method())
    return feat


def _split_lines(
    line_a: pygplates.PolylineOnSphere,
    line_b: pygplates.PolylineOnSphere,
) -> tuple[list[pygplates.PolylineOnSphere], list[pygplates.PolylineOnSphere]]:
    """Find intersection points and split both lines at those points."""
    if not line_a or not line_b:
        return [line_a], [line_b]

    intersections: list[pygplates.PointOnSphere] = []

    # Shared vertices that already exist in both lines
    for pt in line_a:
        if pt in line_b:
            intersections.append(pt)

    # Walk line_a segments, inserting computed intersections into both lines
    new_a: list[pygplates.PointOnSphere] = []
    new_b: list[pygplates.PointOnSphere] = list(line_b)

    for i in range(len(line_a) - 1):
        a1 = line_a[i]
        a2 = line_a[i + 1]
        new_a.append(a1)

        if a1 not in intersections:
            for j in range(len(line_b) - 1):
                b1 = line_b[j]
                b2 = line_b[j + 1]
                ix = get_arc_intersection(
                    a1.to_lat_lon_point(), a2.to_lat_lon_point(),
                    b1.to_lat_lon_point(), b2.to_lat_lon_point(),
                )
                if ix:
                    ix_pt = ix.to_point_on_sphere()
                    intersections.append(ix_pt)
                    new_a.append(ix_pt)
                    new_b.insert(new_b.index(b1) + 1, ix_pt)

    # Don't forget the last point of line_a
    new_a.append(line_a[-1])

    if not intersections:
        return [line_a], [line_b]

    return _chop(new_a, intersections), _chop(new_b, intersections)


def _chop(
    points: list[pygplates.PointOnSphere],
    intersections: list[pygplates.PointOnSphere],
) -> list[pygplates.PolylineOnSphere]:
    """Split a list of points into polyline segments at each intersection."""
    segments: list[pygplates.PolylineOnSphere] = []
    current: list[pygplates.PointOnSphere] = []

    for pt in points:
        current.append(pt)
        if pt in intersections and len(current) > 1:
            segments.append(pygplates.PolylineOnSphere(current))
            current = [pt]

    if len(current) > 1:
        segments.append(pygplates.PolylineOnSphere(current))

    return segments
