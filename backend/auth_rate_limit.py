import time
import threading
import math
from collections import deque


class AuthRateLimiter:

    def __init__(
        self,
        max_attempts=5,
        window_seconds=60,
        block_seconds=300,
        max_clients=10000
    ):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.block_seconds = block_seconds
        self.max_clients = max_clients

        self._clients = {}
        self._lock = threading.Lock()

    def _cleanup(self, now):
        expired = [
            key
            for key, state in self._clients.items()
            if state["blocked_until"] <= now
            and (
                not state["attempts"]
                or now - state["attempts"][-1]
                >= self.window_seconds
            )
        ]

        for key in expired:
            del self._clients[key]

    def retry_after(self, client_id):
        now = time.monotonic()

        with self._lock:
            state = self._clients.get(client_id)

            if state is None:
                return 0

            return max(
                0,
                math.ceil(state["blocked_until"] - now)
            )

    def record_failure(self, client_id):
        now = time.monotonic()

        with self._lock:
            self._cleanup(now)

            if client_id not in self._clients:
                if len(self._clients) >= self.max_clients:
                    return self.block_seconds

                self._clients[client_id] = {
                    "attempts": deque(),
                    "blocked_until": 0
                }

            state = self._clients[client_id]

            if state["blocked_until"] > now:
                return math.ceil(
                    state["blocked_until"] - now
                )

            attempts = state["attempts"]

            while (
                attempts
                and now - attempts[0]
                >= self.window_seconds
            ):
                attempts.popleft()

            attempts.append(now)

            if len(attempts) >= self.max_attempts:
                state["blocked_until"] = (
                    now + self.block_seconds
                )

                attempts.clear()

                return self.block_seconds

            return 0

    def record_success(self, client_id):
        with self._lock:
            self._clients.pop(client_id, None)
