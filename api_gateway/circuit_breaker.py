"""Thread-safe, asyncio-friendly circuit breaker. Standard library only."""
import functools
import inspect
import threading
import time
from collections import deque
from contextlib import contextmanager
from enum import Enum
from typing import Callable, Iterator
from api_gateway.logger import logging


class State(str, Enum):
    CLOSED = "closed"        # normal: calls pass, outcomes are tracked
    OPEN = "open"            # failing: calls are rejected immediately
    HALF_OPEN = "half_open"  # testing: a few probe calls are allowed


class CircuitOpenError(Exception):
    def __init__(self, name: str, retry_after: float):
        super().__init__(f"circuit '{name}' is open, retry in {retry_after:.1f}s")
        self.name = name
        self.retry_after = retry_after


class CircuitBreaker:
    def __init__(
        self,
        name: str,
        *,
        failure_rate: float = 0.5,       # open at this fraction of failures...
        window: int = 20,                # ...over the last N calls...
        min_calls: int = 10,             # ...once at least this many were seen
        recovery_timeout: float = 30.0,  # seconds to stay open
        probes: int = 3,                 # successes needed to close again
        is_failure: Callable[[Exception], bool] = lambda exc: True,
        clock: Callable[[], float] = time.monotonic,
    ):
        if not 0 < failure_rate <= 1:
            raise ValueError("failure_rate must be in (0, 1]")
        if not 1 <= min_calls <= window:
            raise ValueError("need 1 <= min_calls <= window")
        if probes < 1 or recovery_timeout < 0:
            raise ValueError("need probes >= 1 and recovery_timeout >= 0")

        self.name = name
        self._failure_rate = failure_rate
        self._min_calls = min_calls
        self._recovery_timeout = recovery_timeout
        self._probes = probes
        self._is_failure = is_failure
        self._clock = clock

        self._lock = threading.Lock()  # never held across user code or await
        self._outcomes: deque[bool] = deque(maxlen=window)  # True = failed
        self._state = State.CLOSED
        self._generation = 0  # lets us ignore results from an earlier state
        self._opened_at = 0.0
        self._probes_started = 0
        self._probes_ok = 0

    @property
    def state(self) -> State:
        """Last recorded state. OPEN moves to HALF_OPEN on the next call."""
        return self._state

    @contextmanager
    def guard(self) -> Iterator[None]:
        """`with breaker.guard():` works in both sync and async code."""
        generation = self._acquire()
        try:
            yield
        except Exception as exc:
            self._record(generation, self._is_failure(exc))
            raise
        except BaseException:  # cancellation, Ctrl-C: says nothing about health
            self._release(generation)
            raise
        else:
            self._record(generation, False)

    def __call__(self, func):
        """Decorator for sync and async functions."""
        if inspect.iscoroutinefunction(func):
            @functools.wraps(func)
            async def async_wrapper(*args, **kwargs):
                with self.guard():
                    return await func(*args, **kwargs)
            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            with self.guard():
                return func(*args, **kwargs)
        return wrapper

    # --- internals ---

    def _acquire(self) -> int:
        with self._lock:
            if self._state is State.OPEN:
                remaining = self._opened_at + self._recovery_timeout - self._clock()
                if remaining > 0:
                    raise CircuitOpenError(self.name, remaining)
                self._transition(State.HALF_OPEN)

            if self._state is State.HALF_OPEN:
                if self._probes_started >= self._probes:
                    raise CircuitOpenError(self.name, 0.0)
                self._probes_started += 1
            generation = self._generation
        return generation

    def _record(self, generation: int, failed: bool) -> None:
        with self._lock:
            if generation != self._generation:
                return  # stale result from a slow call
            if self._state is State.HALF_OPEN:
                if failed:
                    self._transition(State.OPEN)
                else:
                    self._probes_ok += 1
                    if self._probes_ok >= self._probes:
                        self._transition(State.CLOSED)
            else:
                self._outcomes.append(failed)
                seen = len(self._outcomes)
                if seen >= self._min_calls and sum(self._outcomes) / seen >= self._failure_rate:
                    self._transition(State.OPEN)

    def _release(self, generation: int) -> None:
        """Give back a probe slot when a call ends without a verdict."""
        with self._lock:
            if generation == self._generation and self._state is State.HALF_OPEN:
                self._probes_started -= 1

    def _transition(self, new: State) -> None:
        """Caller must hold the lock."""
        old, self._state = self._state, new
        self._generation += 1
        self._outcomes.clear()
        self._probes_started = self._probes_ok = 0
        if new is State.OPEN:
            self._opened_at = self._clock()
        logging.warning("circuit '%s': %s -> %s", self.name, old.value, new.value)
