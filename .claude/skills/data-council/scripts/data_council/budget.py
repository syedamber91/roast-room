"""Hard caps: logical calls, HTTP attempts and (optional) a wall-clock deadline. Counted, never silently exceeded."""
import threading
import time


class BudgetExceeded(Exception):
    pass


class Budget:
    def __init__(self, max_calls=8, max_attempts=24, deadline_secs=None, clock=time.monotonic):
        self.max_calls, self.max_attempts = max_calls, max_attempts
        self._clock = clock
        self._deadline = None if deadline_secs is None else clock() + deadline_secs
        self.calls = 0
        self.attempts = 0
        self._lock = threading.Lock()

    def time_left(self):
        """Seconds until the deadline (inf when none). Callers clip each read timeout to this."""
        return float("inf") if self._deadline is None else self._deadline - self._clock()

    def take_call(self):
        with self._lock:
            if self.time_left() <= 0:
                raise BudgetExceeded("deadline")
            if self.calls >= self.max_calls:
                raise BudgetExceeded("call cap")
            self.calls += 1

    def take_attempt(self):
        with self._lock:
            if self.time_left() <= 0:
                raise BudgetExceeded("deadline")
            if self.attempts >= self.max_attempts:
                raise BudgetExceeded("attempt cap")
            self.attempts += 1

    def counting_post(self, post_fn):
        """Wrap a post_fn so every HTTP try is counted; past the cap it raises."""
        def wrapped(*a, **k):
            self.take_attempt()
            return post_fn(*a, **k)
        return wrapped
