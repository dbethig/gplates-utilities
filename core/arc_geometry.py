"""Spherical arc intersection using great-circle math.

Reference: https://blog.mbedded.ninja/mathematics/geometry/spherical-geometry/
           finding-the-intersection-of-two-arcs-that-lie-on-a-sphere/
"""

import numpy as np
from pygplates import LatLonPoint


def _latlon_to_cartesian(point: LatLonPoint) -> np.ndarray:
    lat = np.radians(point.get_latitude())
    lon = np.radians(point.get_longitude())
    return np.array([
        np.cos(lat) * np.cos(lon),
        np.cos(lat) * np.sin(lon),
        np.sin(lat),
    ])


def _is_point_on_arc(
    point: np.ndarray, arc_start: np.ndarray, arc_end: np.ndarray, epsilon: float = 0.001
) -> bool:
    """Check whether *point* lies on the shorter arc between *arc_start* and *arc_end*."""
    def _angle(a, b):
        dot = np.clip(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)), -1.0, 1.0)
        return np.arccos(dot)

    return abs(_angle(arc_start, point) + _angle(arc_end, point) - _angle(arc_start, arc_end)) < epsilon


def _cartesian_to_latlon(xyz: np.ndarray) -> LatLonPoint:
    lat = np.degrees(np.arcsin(xyz[2]))
    lon = np.degrees(np.arctan2(xyz[1], xyz[0]))
    return LatLonPoint(lat, lon)


def get_arc_intersection(
    a1: LatLonPoint, a2: LatLonPoint, b1: LatLonPoint, b2: LatLonPoint
) -> LatLonPoint | None:
    """Return the intersection point of arcs (a1→a2) and (b1→b2), or None."""
    P_a1 = _latlon_to_cartesian(a1)
    P_a2 = _latlon_to_cartesian(a2)
    P_b1 = _latlon_to_cartesian(b1)
    P_b2 = _latlon_to_cartesian(b2)

    N1 = np.cross(P_a1, P_a2)
    N2 = np.cross(P_b1, P_b2)
    L = np.cross(N1, N2)

    norm = np.linalg.norm(L)
    if norm < 1e-12:
        # Arcs are parallel or coincident — no unique intersection.
        return None

    I1 = L / norm
    I2 = -I1

    if _is_point_on_arc(I1, P_a1, P_a2) and _is_point_on_arc(I1, P_b1, P_b2):
        return _cartesian_to_latlon(I1)
    if _is_point_on_arc(I2, P_a1, P_a2) and _is_point_on_arc(I2, P_b1, P_b2):
        return _cartesian_to_latlon(I2)

    return None
