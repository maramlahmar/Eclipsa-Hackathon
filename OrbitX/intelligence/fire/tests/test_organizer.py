"""Tests for organizer FIRMS thermal-detection validation."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from intelligence.fire.exceptions import EmptyRawFileError, MissingColumnsError
from intelligence.fire.organizer import (
    ORGANIZER_COLUMNS,
    STATUS_INVALID,
    STATUS_INVESTIGATION,
    STATUS_REJECTED,
    STATUS_VALID,
    OrganizerFirmsValidator,
    write_validation_outputs,
)

RAW_NAME = "firms_thermal_detections_15000.csv"


def _row(**overrides: str) -> dict[str, str]:
    row = {
        "detection_id": "FIRMS-TST-00001",
        "acq_datetime_utc": "2026-11-28T12:18:00Z",
        "acq_time_raw": "2026-11-28 12:18",
        "latitude": "36.0",
        "longitude": "3.0",
        "frp_mw": "4.76",
        "confidence_raw": "40",
        "confidence_class": "nominal",
        "confidence_score": "40",
        "satellite": "MODIS_TERRA",
        "daynight": "D",
        "source_file": RAW_NAME,
        "source_row_number": "2",
        "is_valid": "True",
        "quality_flags": "[]",
    }
    row.update(overrides)
    return row


def _frame(rows: list[dict[str, str]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=list(ORGANIZER_COLUMNS))


def _validate(
    rows: list[dict[str, str]],
    **kwargs: object,
):
    validator = OrganizerFirmsValidator()
    return validator.validate_frame(_frame(rows), **kwargs)


def test_valid_observation_is_kept_without_findings() -> None:
    validated = _validate([_row()])

    assert len(validated.frame) == 1
    assert validated.frame.loc[0, "validation_status"] == STATUS_VALID
    assert validated.frame.loc[0, "validation_hard_issues"] == ""
    assert validated.frame.loc[0, "validation_investigation_issues"] == ""
    assert validated.hard_issues == [()]
    assert validated.investigation_issues == [()]


def test_missing_required_column_raises() -> None:
    frame = _frame([_row()]).drop(columns=["latitude"])

    with pytest.raises(MissingColumnsError) as exc_info:
        OrganizerFirmsValidator().validate_frame(frame)

    assert "latitude" in exc_info.value.missing_columns


def test_missing_required_value_is_invalid() -> None:
    validated = _validate([_row(detection_id="")])

    assert validated.frame.loc[0, "validation_status"] == STATUS_INVALID
    assert "missing_detection_id" in validated.hard_issues[0]


@pytest.mark.parametrize(
    ("latitude", "longitude", "expected"),
    [
        ("999.0", "3.0", "latitude_out_of_range"),
        ("36.0", "-999.0", "longitude_out_of_range"),
        ("not-a-number", "3.0", "invalid_latitude"),
        ("36.0", "not-a-number", "invalid_longitude"),
    ],
)
def test_invalid_coordinates_are_invalid(
    latitude: str, longitude: str, expected: str
) -> None:
    validated = _validate([_row(latitude=latitude, longitude=longitude)])

    assert validated.frame.loc[0, "validation_status"] == STATUS_INVALID
    assert expected in validated.hard_issues[0]


@pytest.mark.parametrize(
    "timestamp",
    [
        "not-a-date",
        "2026-11-28T12:18:00",
        "2026-13-40T25:61:00Z",
    ],
)
def test_invalid_timestamp_is_invalid(timestamp: str) -> None:
    validated = _validate([_row(acq_datetime_utc=timestamp)])

    assert validated.frame.loc[0, "validation_status"] == STATUS_INVALID
    assert "invalid_acq_datetime_utc" in validated.hard_issues[0]


@pytest.mark.parametrize("frp", ["not-a-number", "inf", "-inf"])
def test_invalid_frp_is_invalid(frp: str) -> None:
    validated = _validate([_row(frp_mw=frp)])

    assert validated.frame.loc[0, "validation_status"] == STATUS_INVALID
    assert "invalid_frp" in validated.hard_issues[0]


def test_negative_frp_is_investigation_not_hard_invalid() -> None:
    validated = _validate([_row(frp_mw="-999")])

    assert validated.frame.loc[0, "validation_status"] == STATUS_INVESTIGATION
    assert "negative_frp" in validated.investigation_issues[0]
    assert "invalid_frp" not in validated.hard_issues[0]


def test_missing_confidence_is_investigation_and_unknown_class() -> None:
    validated = _validate(
        [
            _row(
                confidence_raw="",
                confidence_class="unknown",
                confidence_score="",
            )
        ]
    )

    assert validated.frame.loc[0, "validation_status"] == STATUS_INVESTIGATION
    assert "confidence_missing" in validated.investigation_issues[0]
    assert validated.frame.loc[0, "validation_hard_issues"] == ""


def test_confidence_inconsistency_is_invalid() -> None:
    validated = _validate(
        [
            _row(
                confidence_raw="",
                confidence_class="high",
                confidence_score="",
            )
        ]
    )

    assert validated.frame.loc[0, "validation_status"] == STATUS_INVALID
    assert "confidence_inconsistent" in validated.hard_issues[0]


def test_duplicate_detection_id_is_flagged_but_both_rows_are_kept() -> None:
    validated = _validate(
        [
            _row(source_row_number="2"),
            _row(source_row_number="3"),
        ]
    )

    assert len(validated.frame) == 2
    assert set(validated.frame["validation_status"]) == {STATUS_INVESTIGATION}
    assert all(
        "duplicate_detection_id" in issues
        for issues in validated.investigation_issues
    )
    assert all(
        "duplicate_payload" in issues for issues in validated.investigation_issues
    )
    assert (
        validated.frame["duplicate_detection_group_size"].tolist() == [2, 2]
    )
    assert (
        validated.frame["is_canonical_duplicate_record"].tolist() == [True, False]
    )


def test_duplicate_source_row_number_is_invalid() -> None:
    validated = _validate(
        [
            _row(source_row_number="2"),
            _row(source_row_number="2", detection_id="FIRMS-TST-00002"),
        ]
    )

    assert set(validated.frame["validation_status"]) == {STATUS_INVALID}
    assert all(
        "duplicate_source_row_number" in issues
        for issues in validated.hard_issues
    )


def test_rejected_frame_is_labeled_rejected() -> None:
    validated = _validate(
        [
            _row(
                detection_id="CORRUPT-0",
                acq_datetime_utc="",
                acq_time_raw="BAD_TS",
                latitude="999.0",
                longitude="-999.0",
                frp_mw="",
                confidence_raw="",
                confidence_class="unknown",
                confidence_score="",
                satellite="",
                daynight="",
                source_row_number="2",
                is_valid="False",
                quality_flags=json.dumps(
                    [
                        "latitude_out_of_range",
                        "longitude_out_of_range",
                        "confidence_missing",
                        "timestamp_unparseable",
                    ]
                ),
            )
        ],
        expected_is_valid=False,
        name="rejected",
    )

    assert validated.frame.loc[0, "validation_status"] == STATUS_REJECTED
    assert "timestamp_unparseable" in validated.hard_issues[0]
    assert "latitude_out_of_range" in validated.hard_issues[0]
    assert "confidence_missing" in validated.investigation_issues[0]


def test_source_row_traceability_mismatch_is_invalid() -> None:
    raw = _frame([_row(detection_id="SOME-OTHER-ID")])
    validated = _validate(
        [_row()],
        raw_frame=raw,
        raw_path=Path(RAW_NAME),
    )

    assert validated.frame.loc[0, "validation_status"] == STATUS_INVALID
    assert "source_row_id_mismatch" in validated.hard_issues[0]


def test_empty_input_raises() -> None:
    with pytest.raises(EmptyRawFileError):
        OrganizerFirmsValidator().validate_frame(
            pd.DataFrame(columns=list(ORGANIZER_COLUMNS))
        )


def test_validate_paths_and_write_outputs(tmp_path: Path) -> None:
    normalized_path = tmp_path / "normalized.csv"
    rejected_path = tmp_path / "rejected.csv"
    output_dir = tmp_path / "reports"
    _frame([_row(source_row_number="2"), _row(source_row_number="3")]).to_csv(
        normalized_path, index=False
    )
    _frame(
        [
            _row(
                detection_id="CORRUPT-0",
                acq_datetime_utc="",
                acq_time_raw="BAD_TS",
                latitude="999.0",
                longitude="-999.0",
                frp_mw="",
                confidence_raw="",
                confidence_class="unknown",
                confidence_score="",
                satellite="",
                daynight="",
                source_row_number="4",
                is_valid="False",
                quality_flags=json.dumps(
                    ["latitude_out_of_range", "longitude_out_of_range"]
                ),
            )
        ]
    ).to_csv(rejected_path, index=False)

    result = OrganizerFirmsValidator().validate_paths(
        normalized_path,
        rejected_path=rejected_path,
    )
    outputs = write_validation_outputs(result, output_dir)

    assert Path(outputs["summary"]).is_file()
    assert Path(outputs["issues"]).is_file()
    assert Path(outputs["duplicate_groups"]).is_file()

    summary = json.loads(Path(outputs["summary"]).read_text(encoding="utf-8"))
    assert summary["totals"]["normalized_rows"] == 2
    assert summary["totals"]["rejected_rows"] == 1
    assert summary["datasets"]["normalized"]["duplicates"][
        "detection_id_groups"
    ] == 1
    assert (
        summary["datasets"]["rejected"]["status_counts"][STATUS_REJECTED] == 1
    )
