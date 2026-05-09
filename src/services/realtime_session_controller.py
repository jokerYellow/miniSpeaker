"""Lifecycle controller for starting and stopping realtime sessions."""

from __future__ import annotations

from enum import Enum
import threading
from typing import Callable, Optional


class SessionControllerState(Enum):
    IDLE = "idle"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"


class RealtimeSessionController:
    """Manage realtime session lifecycle from external callers such as HTTP handlers."""

    def __init__(
        self,
        session_factory: Callable[[], object],
        auto_start: bool = False,
        before_start_callback: Callable[[], None] | None = None,
        after_stop_callback: Callable[[], None] | None = None,
    ):
        self._session_factory = session_factory
        self._before_start_callback = before_start_callback
        self._after_stop_callback = after_stop_callback
        self._lock = threading.RLock()
        self._session = None
        self._thread: Optional[threading.Thread] = None
        self._state = SessionControllerState.IDLE
        self._last_error: Optional[str] = None
        if auto_start:
            self.start_session()

    def start_session(self) -> bool:
        with self._lock:
            if self._state in {SessionControllerState.STARTING, SessionControllerState.RUNNING, SessionControllerState.STOPPING}:
                return False
            self._state = SessionControllerState.STARTING
            self._last_error = None
            if callable(self._before_start_callback):
                self._before_start_callback()
            self._session = self._session_factory()
            self._thread = threading.Thread(
                target=self._run_session,
                args=(self._session,),
                name="RealtimeSessionController",
                daemon=True,
            )
            self._thread.start()
            return True

    def stop_session(self) -> bool:
        with self._lock:
            if self._state not in {SessionControllerState.STARTING, SessionControllerState.RUNNING}:
                return False
            self._state = SessionControllerState.STOPPING
            session = self._session
        stop = getattr(session, "stop", None)
        if callable(stop):
            stop()
        return True

    def shutdown(self) -> None:
        self.stop_session()
        thread = None
        with self._lock:
            thread = self._thread
        if thread is not None and thread.is_alive():
            thread.join(timeout=5)

    def get_status(self) -> dict[str, Optional[str]]:
        with self._lock:
            return {
                "state": self._state.value,
                "active": self._state in {SessionControllerState.STARTING, SessionControllerState.RUNNING, SessionControllerState.STOPPING},
                "last_error": self._last_error,
            }

    def _run_session(self, session) -> None:
        try:
            with self._lock:
                self._state = SessionControllerState.RUNNING
            session.start()
            with self._lock:
                if self._state == SessionControllerState.STOPPING:
                    self._state = SessionControllerState.IDLE
                elif self._state == SessionControllerState.RUNNING:
                    self._state = SessionControllerState.IDLE
        except Exception as exc:
            with self._lock:
                self._state = SessionControllerState.ERROR
                self._last_error = str(exc)
        finally:
            if callable(self._after_stop_callback):
                self._after_stop_callback()
            with self._lock:
                self._session = None
                self._thread = None
