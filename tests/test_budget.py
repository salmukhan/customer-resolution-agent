import threading

import pytest

from evals.budget import Budget, BudgetExceeded


def test_preflight_rejects_run_over_limit():
    with pytest.raises(BudgetExceeded):
        Budget(limit_usd=1.0, est_task_usd=0.3).preflight(n_runs=4)


def test_preflight_accepts_run_at_limit():
    Budget(limit_usd=1.0, est_task_usd=0.25).preflight(n_runs=4)


def test_reserve_counts_tasks_in_flight():
    budget = Budget(limit_usd=1.0, est_task_usd=0.4)
    assert budget.try_reserve()
    assert budget.try_reserve()
    assert not budget.try_reserve()
    assert budget.stopped


def test_settle_replaces_estimate_with_actual():
    budget = Budget(limit_usd=1.0, est_task_usd=0.4)
    budget.try_reserve()
    budget.settle(actual_usd=0.1)
    assert budget.spent == pytest.approx(0.1)
    assert budget.try_reserve()
    assert budget.try_reserve()


def test_stopped_budget_stays_stopped():
    budget = Budget(limit_usd=1.0, est_task_usd=0.6)
    budget.try_reserve()
    assert not budget.try_reserve()
    budget.settle(actual_usd=0.0)
    assert not budget.try_reserve()


def test_reserve_is_thread_safe():
    budget = Budget(limit_usd=10.0, est_task_usd=1.0)
    results = []
    threads = [
        threading.Thread(target=lambda: results.append(budget.try_reserve())) for _ in range(50)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results.count(True) == 10
