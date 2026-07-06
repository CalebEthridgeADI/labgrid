# SPDX-License-Identifier: GPL-2.0-or-later
import threading
import time

import attr

from ..factory import target_factory
from ..protocol import DigitalOutputProtocol
from ..step import step
from .common import Driver


@target_factory.reg_driver
@attr.s(eq=False)
class GPIOTimerDriver(Driver):
    bindings = {
        "start": DigitalOutputProtocol,
        "end": DigitalOutputProtocol,
    }

    poll_interval = attr.ib(default=0.02, converter=float)

    def __attrs_post_init__(self):
        super().__attrs_post_init__()
        self._lock = threading.Lock()
        self._thread = None
        self._stop = None
        self._reset_state()

    def _reset_state(self):
        self._state = "idle"
        self._last = None
        self._measured_at = None
        self._history = []

    def on_activate(self):
        self._stop = threading.Event()
        self._reset_state()
        self._thread = threading.Thread(target=self._run, name="boot-timer", daemon=True)
        self._thread.start()

    def on_deactivate(self):
        if self._stop is not None:
            self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2)
        self._thread = None
        self._stop = None

    def _run(self):
        running = False
        t_start = None
        prev_start = bool(self.start.get())
        prev_end = bool(self.end.get())

        while not self._stop.is_set():
            cur_start = bool(self.start.get())
            cur_end = bool(self.end.get())
            now = time.monotonic()

            if cur_start and not prev_start:
                t_start = now
                running = True
                with self._lock:
                    self._state = "running"
                    self._last = None
                    self._measured_at = None

            if running and prev_end and not cur_end:
                elapsed = now - t_start
                running = False
                with self._lock:
                    self._state = "done"
                    self._last = elapsed
                    self._measured_at = time.time()
                    self._history.append(elapsed)

            if prev_start and not cur_start:
                running = False
                t_start = None
                with self._lock:
                    self._state = "idle"
                    self._last = None
                    self._measured_at = None

            prev_start, prev_end = cur_start, cur_end
            self._stop.wait(self.poll_interval)

    @Driver.check_active
    @step(result=True)
    def get(self):
        with self._lock:
            return self._last

    @Driver.check_active
    @step(result=True)
    def status(self):
        with self._lock:
            return {
                "state": self._state,
                "last_seconds": self._last,
                "measured_at": self._measured_at,
                "history": list(self._history),
            }

    @Driver.check_active
    @step(args=["timeout"], result=True)
    def wait_for_boot(self, timeout=120.0):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                if self._state == "done" and self._last is not None:
                    return self._last
            time.sleep(0.05)
        raise TimeoutError(f"end signal edge not seen within {timeout} s")
