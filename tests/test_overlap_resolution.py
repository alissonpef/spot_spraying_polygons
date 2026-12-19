from __future__ import annotations

from itertools import combinations

import pytest
from shapely.affinity import rotate
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

from src.algorithms.engine import (
    _merge_overlapping_rectangles,
    generate_spray_geometry_for_field,
)
from src.core.config import AlgorithmConfig
from src.geo.geometry import to_polygon_list

FIELD = box(0, 0, 200, 200)


def _merge(shapes, allowed=FIELD):
    return _merge_overlapping_rectangles(
        shapes,
        lambda geometry: geometry.intersection(allowed),
        fix_invalid=True,
    )


# With overlap_resolution="trim", these weeds give one large rectangle and cut the one it overlaps.
OVERLAPPING_WEEDS = [
    Point(xy).buffer(1)
    for xy in [
        (4, 9), (54, 50), (15, 5), (3, 38), (8, 22), (45, 51),
        (42, 45), (25, 27), (32, 37), (14, 35), (30, 57), (35, 21),
    ]
]  # fmt: skip


def _generate(field, overlap_resolution="merge"):
    config = AlgorithmConfig(
        weed_buffer_m=0.0,
        merge_distance_m=12.0,
        negative_buffer_m=0.0,
        min_polygon_area_m2=0.0,
        overlap_resolution=overlap_resolution,
    )
    return to_polygon_list(generate_spray_geometry_for_field(OVERLAPPING_WEEDS, [], field, config))


def _touching_pairs(polygons):
    return [pair for pair in combinations(polygons, 2) if pair[0].intersects(pair[1])]


def test_rotated_corner_is_merged_into_one_rectangle():
    corner = rotate(box(95, 92, 105, 102), 45)
    (merged,) = _merge([box(50, 20, 150, 100), corner])

    assert len(merged.exterior.coords) == 5
    assert merged.buffer(1e-6).contains(corner)


def test_merge_cascades_until_nothing_overlaps():
    assert len(_merge([box(0, 0, 10, 10), box(9, 0, 19, 10), box(18, 0, 28, 10)])) == 1


def test_mostly_empty_rectangle_falls_back_to_the_union():
    bar_a, bar_b = box(0, 0, 100, 4), box(0, 0, 4, 100)
    (merged,) = _merge([bar_a, bar_b])

    assert merged.area == pytest.approx(bar_a.union(bar_b).area)


def test_disjoint_rectangles_stay_separate():
    assert len(_merge([box(0, 0, 10, 10), box(11, 0, 21, 10)])) == 2


def test_overlap_outside_the_field_does_not_merge():
    allowed = box(0, 0, 10, 100).union(box(12, 0, 30, 100))
    assert len(_merge([box(0, 0, 11.5, 10), box(10.5, 0, 25, 10)], allowed)) == 2


def test_trim_leaves_adjacent_polygons_and_merge_does_not():
    field = box(-20, -20, 80, 80)

    assert _touching_pairs(_generate(field, "trim"))
    assert not _touching_pairs(_generate(field))


def test_merged_polygons_cover_the_weeds_and_stay_inside_the_field():
    field = Polygon([(-5, -5), (70, -5), (70, 48), (40, 62), (-5, 45)])
    polygons = _generate(field)

    assert not _touching_pairs(polygons)
    assert all(polygon.difference(field).area < 1e-6 for polygon in polygons)
    covered = unary_union(polygons).buffer(1e-6)
    assert all(covered.contains(weed.intersection(field)) for weed in OVERLAPPING_WEEDS)


def test_invalid_overlap_resolution_is_rejected():
    with pytest.raises(ValueError, match="overlap_resolution"):
        AlgorithmConfig().with_overrides(overlap_resolution="cut")
