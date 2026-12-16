from evals.compare import compare

BASELINE = {
    "agent_model": "luna",
    "simulator_model": "terra",
    "ci_task_ids": ["1", "2", "3"],
    "max_failed_runs": 1,
}


def summary(trials, agent="luna", sim="terra"):
    return {"agent_model": agent, "simulator_model": sim, "trials": trials}


def test_clean_run_has_no_problems():
    trials = {"1": [True] * 3, "2": [True] * 3, "3": [True, True, False]}
    assert compare(BASELINE, summary(trials)) == []


def test_task_failing_every_run_is_a_regression():
    trials = {"1": [True] * 3, "2": [False] * 3, "3": [True] * 3}
    assert any("task 2" in p for p in compare(BASELINE, summary(trials)))


def test_too_many_failed_runs_is_a_regression():
    trials = {"1": [True, True, False], "2": [True, False, True], "3": [True] * 3}
    assert compare(BASELINE, summary(trials))


def test_missing_task_is_a_problem():
    trials = {"1": [True] * 3, "2": [True] * 3}
    assert any("task 3" in p for p in compare(BASELINE, summary(trials)))


def test_different_model_requires_new_baseline():
    trials = {t: [True] * 3 for t in ["1", "2", "3"]}
    assert compare(BASELINE, summary(trials, agent="terra"))
