from __future__ import annotations

from pathlib import Path
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from src.services.realtime_session_controller import RealtimeSessionController


class FakeSession:
    def __init__(self):
        self.started = threading.Event()
        self.stopped = threading.Event()

    def start(self):
        self.started.set()
        self.stopped.wait(timeout=2)

    def stop(self):
        self.stopped.set()


def test_controller_starts_and_stops_session():
    created = []

    def factory():
        session = FakeSession()
        created.append(session)
        return session

    controller = RealtimeSessionController(factory)
    assert controller.start_session() is True
    assert created[0].started.wait(timeout=1)
    assert controller.get_status()["state"] == "running"
    assert controller.stop_session() is True
    time.sleep(0.05)
    controller.shutdown()
    assert controller.get_status()["state"] == "idle"


def test_controller_rejects_duplicate_start():
    created = []

    def factory():
        session = FakeSession()
        created.append(session)
        return session

    controller = RealtimeSessionController(factory)
    assert controller.start_session() is True
    assert created[0].started.wait(timeout=1)
    assert controller.start_session() is False
    controller.shutdown()
