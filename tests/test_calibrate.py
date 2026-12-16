import pytest

from evals.calibrate import calibration_metrics


def test_perfect_agreement():
    m = calibration_metrics([("fail", "fail"), ("pass", "pass")])
    assert (m["tp"], m["fn"], m["tn"], m["fp"]) == (1, 0, 1, 0)
    assert m["tpr"] == 1.0
    assert m["tnr"] == 1.0


def test_mixed():
    pairs = [
        ("fail", "fail"),
        ("fail", "pass"),
        ("pass", "pass"),
        ("pass", "fail"),
        ("pass", "pass"),
    ]
    m = calibration_metrics(pairs)
    assert (m["tp"], m["fn"], m["tn"], m["fp"]) == (1, 1, 2, 1)
    assert m["tpr"] == 0.5
    assert m["tnr"] == pytest.approx(2 / 3)


def test_na_pairs_are_skipped():
    m = calibration_metrics([("na", "na"), ("na", "pass"), ("pass", "na"), ("fail", "fail")])
    assert (m["tp"], m["fn"], m["tn"], m["fp"]) == (1, 0, 0, 0)


def test_no_positives_gives_none():
    m = calibration_metrics([("pass", "pass")])
    assert m["tpr"] is None
    assert m["tnr"] == 1.0
