"""Split polygon features along a polyline at a given reconstruction time."""

from dataclasses import dataclass

import pygplates
from pygplates import (
    Feature,
    FeatureCollection,
    ReconstructSnapshot,
    RotationModel,
    reverse_reconstruct,
)

from core.arc_geometry import get_arc_intersection


@dataclass
class _MetaPoint:
    """A line point annotated with whether it falls inside the polygon."""
    point: pygplates.PointOnSphere
    is_inside: bool


def split_plate_features(
    plates: list[Feature],
    splitting_feature: Feature,
    rotation_model: RotationModel,
    split_time: float,
) -> FeatureCollection:
    """Split *plates* using *splitting_feature* at *split_time*.

    Returns a new FeatureCollection with the resulting fragments,
    reverse-reconstructed back to present-day coordinates.
    """
    plate_fc = FeatureCollection(plates)
    splitter_fc = FeatureCollection([splitting_feature])

    snapshot = ReconstructSnapshot(plate_fc, rotation_model, split_time)
    splitter_snapshot = ReconstructSnapshot(splitter_fc, rotation_model, split_time)

    reconstructed_plates = snapshot.get_reconstructed_geometries()
    splitter_geom = splitter_snapshot.get_reconstructed_geometries()[0].get_reconstructed_geometry()

    result = FeatureCollection()

    for rec in reconstructed_plates:
        polygons = _split_polygon_by_line(rec.get_reconstructed_geometry(), splitter_geom)

        if not polygons:
            continue

        original = rec.get_feature()
        for i, poly in enumerate(polygons):
            new_feat = Feature.create_reconstructable_feature(
                original.get_feature_type(),
                poly,
                f"{original.get_name()} [{i}]",
                reconstruction_plate_id=original.get_reconstruction_plate_id(),
            )
            new_feat.set_valid_time(split_time, float("-inf"))
            result.add(new_feat)

    reverse_reconstruct(result, rotation_model, split_time)
    return result


def _split_polygon_by_line(
    polygon: pygplates.PolygonOnSphere,
    line: pygplates.PolylineOnSphere,
) -> list[pygplates.PolygonOnSphere]:
    """Core geometry: split *polygon* with *line*, returning resulting polygons."""
    plate_points = list(polygon.get_points())
    line_points = list(line.get_points())

    meta_points = [
        _MetaPoint(pt, polygon.is_point_in_polygon(pt)) for pt in line_points
    ]
    intersections: list[pygplates.PointOnSphere] = []

    # Collect line vertices that are exactly on the polygon boundary
    for mp in meta_points:
        if mp.is_inside and mp.point in polygon:
            intersections.append(mp.point)

    # If the first or last point of the line is inside but NOT on the boundary,
    # we can't cleanly split — return the polygon unchanged.
    for endpoint in (meta_points[0], meta_points[-1]):
        if endpoint.is_inside and endpoint.point not in polygon:
            return [polygon]

    # Walk the line, building splitting sub-lines and inserting intersection
    # points into the polygon boundary.
    new_plate_points = plate_points[:]
    splitting_lines: list[list[pygplates.PointOnSphere]] = []
    current_split: list[pygplates.PointOnSphere] = []
    insert_offsets: dict[int, int] = {}  # plate_point_index -> number of inserts after it

    for i in range(len(meta_points)):
        m1 = meta_points[i]
        m2 = meta_points[(i + 1) % len(meta_points)]

        if m1.is_inside:
            current_split.append(m1.point)

        if m1.point in intersections:
            pass  # boundary vertex — already tracked
        elif m2.point in intersections:
            if current_split:
                current_split.append(m2.point)
                splitting_lines.append(current_split)
                current_split = []
        elif m1.is_inside != m2.is_inside:
            # Crossing the polygon boundary — find the exact intersection.
            for j in range(len(plate_points)):
                p1 = plate_points[j]
                p2 = plate_points[(j + 1) % len(plate_points)]
                ix = get_arc_intersection(
                    m1.point.to_lat_lon_point(),
                    m2.point.to_lat_lon_point(),
                    p1.to_lat_lon_point(),
                    p2.to_lat_lon_point(),
                )
                if ix:
                    offset = insert_offsets.get(j, 0)
                    insert_offsets[j] = offset + 1
                    ix_sphere = ix.to_point_on_sphere()

                    new_plate_points.insert(
                        new_plate_points.index(p1) + 1 + offset, ix_sphere
                    )
                    current_split.append(ix_sphere)
                    if len(current_split) > 1:
                        splitting_lines.append(current_split)
                        current_split = []
                    intersections.append(ix_sphere)

    if not intersections:
        return [polygon]

    if current_split:
        splitting_lines.append(current_split)

    # Walk the augmented polygon points, switching between plates at
    # intersection points using the splitting sub-lines.
    finished: list[list[pygplates.PointOnSphere]] = []
    in_progress: list[list[pygplates.PointOnSphere]] = []
    current: list[pygplates.PointOnSphere] = []
    traversed: set[int] = set()  # track by id() to handle duplicate coords

    for point in new_plate_points:
        if point in intersections:
            split_line = next((sl for sl in splitting_lines if point in sl), None)
            if split_line is None:
                current.append(point)
                continue

            if point == split_line[0]:
                current.extend(split_line)
            else:
                current.extend(reversed(split_line))

            for sp in split_line:
                traversed.add(id(sp))

            # Switch to another plate
            if current[0] != current[-1]:
                in_progress.append(current)
            else:
                finished.append(current)

            current = next(
                (p for p in in_progress if p[-1] == point), [point]
            )
            if current in in_progress:
                in_progress.remove(current)
        elif id(point) not in traversed:
            current.append(point)
            traversed.add(id(point))

    finished.append(current)
    finished.extend(in_progress)

    return [pygplates.PolygonOnSphere(pts) for pts in finished if len(pts) >= 3]
