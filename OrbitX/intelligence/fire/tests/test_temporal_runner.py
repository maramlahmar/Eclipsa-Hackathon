from __future__ import annotations

import csv

import pytest

from scripts.run_p01_temporal_persistence import write_csv


def test_empty_csv_requires_and_writes_explicit_schema(tmp_path):
    output = tmp_path / "empty.csv"
    with pytest.raises(ValueError, match="schema is required"):
        write_csv(output, [])
    write_csv(output, [], ["detection_id", "source_row_number"])
    with output.open(encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        assert next(reader) == ["detection_id", "source_row_number"]
        assert list(reader) == []
    assert output.stat().st_size > 0


def test_csv_write_replaces_completed_file_atomically(tmp_path):
    output = tmp_path / "rows.csv"
    write_csv(output, [{"detection_id": "d1", "source_row_number": 7}])
    with output.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [{"detection_id": "d1", "source_row_number": "7"}]
    assert not list(tmp_path.glob("*.tmp"))
