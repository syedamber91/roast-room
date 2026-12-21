"""Hard caps: 8 logical calls and 24 HTTP attempts per question. Counted, never silently exceeded."""
import threading


class BudgetExceeded(Exception):
    pass


class Budget:
    def __init__(self, max_calls=8, max_attempts=24):
        self.max_calls, self.max_attempts = max_calls, max_attempts
        self.calls = 0
        self.attempts = 0
        self._lock = threading.Lock()

    def take_call(self):
        with self._lock:
            if self.calls >= self.max_calls:
                raise BudgetExceeded("call cap")
            self.calls += 1

    def take_attempt(self):
        with self._lock:
            if self.attempts >= self.max_attempts:
                raise BudgetExceeded("attempt cap")
            self.attempts += 1

    def counting_post(self, post_fn):
        """Wrap a post_fn so every HTTP try is counted; past the cap it raises."""
        def wrapped(*a, **k):
            self.take_attempt()
            return post_fn(*a, **k)
        return wrapped
