import pytest

from shapely.geometry import Point, Polygon, box, mapping, shape

from earth_intelligence.prediction.spread import (
    SpreadConfig,
    generate_spread_forecasts,
)


def _incident():
    return {
        "incident_id": "TEST-1",
        "latitude": 36.0,
        "longitude": 3.0,
    }


def _weather():
    return {
        "status": "matched",
        "wind_speed_kmh": 20.0,
        "wind_bearing_deg": 220.0,
        "terrain_slope_deg": 12.0,
        "fuel_dryness_index": 0.6,
        "source_type": "test",
    }


def _run(weather=None, incident=None, config=None):
    return generate_spread_forecasts(
        incident or _incident(),
        weather or _weather(),
        config,
    )


# --------------------------------------------------
# BASIC FORECAST TESTS
# --------------------------------------------------

def test_generates_three_valid_horizons():
    result = _run()

    assert result["status"] == "generated"

    assert [
        x["horizon_hours"] for x in result["forecasts"]
    ] == [1, 3, 6]

    assert all(
        shape(x["geometry"]).is_valid
        for x in result["forecasts"]
    )

    assert result["geometry_crs"] == "EPSG:4326"


def test_no_weather_returns_unavailable():
    result = _run(weather={"status": "out_of_coverage"})

    assert result["status"] == "unavailable"
    assert result["forecasts"] == []


def test_forecast_coordinates_are_wgs84():
    result = _run()

    for forecast in result["forecasts"]:
        geom = shape(forecast["geometry"])

        minx, miny, maxx, maxy = geom.bounds

        assert -180 <= minx <= 180
        assert -180 <= maxx <= 180
        assert -90 <= miny <= 90
        assert -90 <= maxy <= 90


# --------------------------------------------------
# INITIAL FOOTPRINT PRESERVATION
# --------------------------------------------------

def test_initial_p01_footprint_is_preserved():
    footprint = box(2.998, 35.998, 3.002, 36.002)

    incident = {
        **_incident(),
        "footprint": mapping(footprint),
    }

    result = _run(incident=incident)

    for forecast in result["forecasts"]:
        geom = shape(forecast["geometry"])

        assert geom.buffer(1e-8).covers(footprint)

        assert forecast["initial_footprint_preserved"] is True


def test_default_seed_is_reported():
    result = _run()

    assert (
        result["assumptions"]["initial_footprint_source"]
        == "assumed_circle"
    )


# --------------------------------------------------
# WIND DIRECTION
# --------------------------------------------------

def test_meteorological_from_direction_is_converted():
    result = _run(
        config=SpreadConfig(wind_direction_convention="from")
    )

    assert (
        result["forecasts"][0]["wind_direction_to_deg"]
        == 40.0
    )


def test_to_direction_is_not_reversed():
    result = _run(
        config=SpreadConfig(wind_direction_convention="to")
    )

    assert (
        result["forecasts"][0]["wind_direction_to_deg"]
        == 220.0
    )


# --------------------------------------------------
# ENVIRONMENTAL SENSITIVITY
# --------------------------------------------------

def test_higher_wind_increases_scenario_area():
    low = _weather()
    high = _weather()

    low["wind_speed_kmh"] = 10
    high["wind_speed_kmh"] = 30

    low_result = _run(weather=low)
    high_result = _run(weather=high)

    assert (
        high_result["forecasts"][0]["scenario_area_km2"]
        > low_result["forecasts"][0]["scenario_area_km2"]
    )


def test_higher_slope_increases_scenario_area():
    low = _weather()
    high = _weather()

    low["terrain_slope_deg"] = 5
    high["terrain_slope_deg"] = 30

    assert (
        _run(weather=high)["forecasts"][0]["scenario_area_km2"]
        > _run(weather=low)["forecasts"][0]["scenario_area_km2"]
    )


def test_higher_dryness_increases_scenario_area():
    low = _weather()
    high = _weather()

    low["fuel_dryness_index"] = 0.2
    high["fuel_dryness_index"] = 0.9

    assert (
        _run(weather=high)["forecasts"][0]["scenario_area_km2"]
        > _run(weather=low)["forecasts"][0]["scenario_area_km2"]
    )


# --------------------------------------------------
# ENVIRONMENTAL INPUT VALIDATION
# --------------------------------------------------

@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("wind_speed_kmh", float("inf")),
        ("wind_speed_kmh", -1),
        ("wind_bearing_deg", 360),
        ("terrain_slope_deg", 91),
        ("fuel_dryness_index", -0.1),
        ("fuel_dryness_index", 1.1),
    ],
)
def test_invalid_weather_inputs_are_rejected(field, value):
    weather = _weather()
    weather[field] = value

    with pytest.raises(ValueError):
        _run(weather=weather)


# --------------------------------------------------
# CONFIGURATION VALIDATION
# --------------------------------------------------

@pytest.mark.parametrize(
    "config",
    [
        SpreadConfig(initial_radius_m=float("nan")),
        SpreadConfig(wind_factor=-0.1),
        SpreadConfig(crosswind_ratio=0),
        SpreadConfig(max_rate_kmh=0),
    ],
)
def test_invalid_spread_configuration_is_rejected(config):
    with pytest.raises(ValueError):
        _run(config=config)


# --------------------------------------------------
# GEOMETRY AND COORDINATE VALIDATION
# --------------------------------------------------

def test_non_finite_coordinates_are_rejected():
    incident = {
        "incident_id": "BAD",
        "latitude": float("nan"),
        "longitude": 3.0,
    }

    with pytest.raises(ValueError):
        _run(incident=incident)


def test_invalid_initial_footprint_is_rejected():
    invalid_polygon = Polygon([
        (2.0, 35.0),
        (3.0, 36.0),
        (2.0, 36.0),
        (3.0, 35.0),
        (2.0, 35.0),
    ])

    incident = {
        **_incident(),
        "footprint": mapping(invalid_polygon),
    }

    with pytest.raises(ValueError):
        _run(incident=incident)


def test_point_cannot_be_used_as_fire_footprint():
    incident = {
        **_incident(),
        "footprint": mapping(Point(3.0, 36.0)),
    }

    with pytest.raises(ValueError):
        _run(incident=incident)


# --------------------------------------------------
# EXPLAINABILITY
# --------------------------------------------------

def test_environmental_contributions_are_reported():
    result = _run()

    components = result["rate_components_kmh"]

    assert components["base"] > 0
    assert components["wind"] > 0
    assert components["slope"] > 0
    assert components["dryness"] > 0

    assert components["effective_rate"] <= 5.0


def test_uncertainty_and_limitations_are_reported():
    result = _run()

    assert result["uncertainty"]
    assert (
        result["assumptions"]["slope_aspect_available"]
        is False
    )

    assert (
        result["assumptions"]["wind_direction_convention_status"]
        == "unverified_assumption_confirm_with_organizer"
    )
