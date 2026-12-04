"""Additional algorithm correctness checks for the Phase 2.1 audit."""

from types import SimpleNamespace

import numpy as np
import pytest
from sklearn.cluster import DBSCAN

from intelligence.fire.clustering import EARTH_RADIUS_KM, haversine_km, run_dbscan_window


def _obs(lat: float, lon: float) -> SimpleNamespace:
    return SimpleNamespace(latitude=lat, longitude=lon)


def _partition(labels: np.ndarray) -> set[frozenset[int]]:
    return {frozenset(np.flatnonzero(labels == label).tolist()) for label in set(labels) if label >= 0}


@pytest.mark.parametrize(
    ("coordinates", "eps_km", "min_samples"),
    [
        ([(0, 0), (0, .009), (0, .018), (20, 20)], 1.1, 2),  # transitive density reachability
        ([(80, 0), (80, .1), (80, 1.0)], 2.0, 2),  # longitude distance contracts at high latitude
        ([(0, 179.99), (0, -179.99), (0, 170)], 3.0, 2),  # anti-meridian wrap
        ([(36.7, 3.0), (36.7, 3.0), (36.7, 3.1)], .01, 2),  # coincident points and noise
    ],
)
def test_custom_dbscan_partition_matches_independent_sklearn(
    coordinates: list[tuple[float, float]], eps_km: float, min_samples: int
) -> None:
    observations = [_obs(lat, lon) for lat, lon in coordinates]
    actual = run_dbscan_window(observations, eps_km=eps_km, min_samples=min_samples)
    oracle = DBSCAN(
        eps=eps_km / EARTH_RADIUS_KM,
        min_samples=min_samples,
        metric="haversine",
        algorithm="ball_tree",
    ).fit_predict(np.radians(np.asarray(coordinates, dtype=float)))
    assert _partition(actual) == _partition(oracle)
    assert set(np.flatnonzero(actual == -1)) == set(np.flatnonzero(oracle == -1))


def test_haversine_antipodal_distance_is_finite_and_bounded() -> None:
    distance = haversine_km(0, 0, 0, 180)
    assert np.isfinite(distance)
    assert distance == pytest.approx(np.pi * EARTH_RADIUS_KM, rel=1e-12)


def test_haversine_distance_is_symmetric() -> None:
    forward = haversine_km(36.7, 3.0, -22.4, 148.2)
    reverse = haversine_km(-22.4, 148.2, 36.7, 3.0)
    assert forward == pytest.approx(reverse, abs=1e-9)
