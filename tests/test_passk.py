import pytest

from evals.passk import flaky, pass_hat_k, stable_pass

TRIALS = {
    "0": [True, True, True],
    "1": [True, True, False],
    "2": [False, False, False],
    "3": [True, False, False],
}


def test_pass_hat_1_is_mean_success():
    assert pass_hat_k(TRIALS, 1) == pytest.approx(0.5)


def test_pass_hat_2_uses_combinations():
    assert pass_hat_k(TRIALS, 2) == pytest.approx((1 + 1 / 3) / 4)


def test_pass_hat_3_counts_only_tasks_passed_every_time():
    assert pass_hat_k(TRIALS, 3) == pytest.approx(0.25)


def test_task_with_fewer_runs_than_k_raises():
    with pytest.raises(ValueError):
        pass_hat_k({"0": [True, True]}, 3)


def test_flaky_and_stable_pass():
    assert flaky(TRIALS) == ["1", "3"]
    assert stable_pass(TRIALS) == ["0"]
