from datetime import UTC, datetime

import pytest

from weather_pipeline import run


def test_runs_steps_in_order(monkeypatch):
    calls = []
    monkeypatch.setattr(run.extract, "main", lambda run_hour: calls.append("extract"))
    monkeypatch.setattr(
        run.transform, "main", lambda run_hour: calls.append("transform")
    )
    monkeypatch.setattr(run.load, "main", lambda: calls.append("load"))

    run.main()
    assert calls == ["extract", "transform", "load"]


def test_failure_stops_later_steps(monkeypatch):
    calls = []

    def failing_extract(run_hour):
        raise SystemExit("Extraction failed for: Delhi")

    monkeypatch.setattr(run.extract, "main", failing_extract)
    monkeypatch.setattr(
        run.transform, "main", lambda run_hour: calls.append("transform")
    )
    monkeypatch.setattr(run.load, "main", lambda: calls.append("load"))

    with pytest.raises(SystemExit):
        run.main()
    assert calls == []


def test_extract_and_transform_get_the_same_floored_hour(monkeypatch):
    calls = []
    monkeypatch.setattr(
        run.extract, "main", lambda run_hour: calls.append(("extract", run_hour))
    )
    monkeypatch.setattr(
        run.transform, "main", lambda run_hour: calls.append(("transform", run_hour))
    )
    monkeypatch.setattr(run.load, "main", lambda: None)  # never touch S3 in tests

    run.main(datetime(2026, 12, 30, 9, 42, 17, tzinfo=UTC))

    floored = datetime(2026, 12, 30, 9, tzinfo=UTC)
    assert calls == [("extract", floored), ("transform", floored)]
