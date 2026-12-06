import pytest

from weather_pipeline import run


def test_runs_steps_in_order(monkeypatch):
    calls = []
    monkeypatch.setattr(
        run,
        "STEPS",
        [(n, lambda n=n: calls.append(n)) for n in ("extract", "transform", "load")],
    )
    run.main()
    assert calls == ["extract", "transform", "load"]


def test_failure_stops_later_steps(monkeypatch):
    calls = []

    def failing_extract():
        raise SystemExit("Extraction failed for: Delhi")

    monkeypatch.setattr(
        run,
        "STEPS",
        [
            ("extract", failing_extract),
            ("transform", lambda: calls.append("transform")),
        ],
    )
    with pytest.raises(SystemExit):
        run.main()
    assert calls == []
