from math import comb


def pass_hat_k(trials: dict[str, list[bool]], k: int) -> float:
    scores = []
    for runs in trials.values():
        n = len(runs)
        c = sum(runs)
        if n < k:
            raise ValueError(f"{n} runs < k={k}")
        scores.append(comb(c, k) / comb(n, k))
    return sum(scores) / len(scores)


def flaky(trials: dict[str, list[bool]]) -> list[str]:
    return [task_id for task_id, runs in trials.items() if any(runs) and not all(runs)]


def stable_pass(trials: dict[str, list[bool]]) -> list[str]:
    return [task_id for task_id, runs in trials.items() if all(runs)]
