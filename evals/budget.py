import threading


class BudgetExceeded(Exception):
    pass


class Budget:
    def __init__(self, limit_usd: float, est_task_usd: float):
        self.limit_usd = limit_usd
        self.est_task_usd = est_task_usd
        self.spent = 0.0
        self.reserved = 0.0
        self.stopped = False
        self._lock = threading.Lock()

    def preflight(self, n_runs: int) -> None:
        estimate = n_runs * self.est_task_usd
        if estimate > self.limit_usd:
            raise BudgetExceeded(f"estimated ${estimate:.2f} > limit ${self.limit_usd:.2f}")

    def try_reserve(self) -> bool:
        with self._lock:
            if self.stopped:
                return False
            if self.spent + self.reserved + self.est_task_usd > self.limit_usd:
                self.stopped = True
                return False
            self.reserved += self.est_task_usd
            return True

    def settle(self, actual_usd: float) -> None:
        with self._lock:
            self.reserved -= self.est_task_usd
            self.spent += actual_usd
