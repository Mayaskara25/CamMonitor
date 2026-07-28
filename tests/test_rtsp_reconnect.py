import threading
import time

from vae.input.rtsp import RTSPSource


class _AlwaysFailingCap:
    def isOpened(self):
        return True

    def read(self):
        return False, None

    def release(self):
        pass


def test_rtsp_backoff_wait_is_interrupted_by_stop_event():
    source = RTSPSource("cam_test", "rtsp://unreachable.invalid:554/stream")
    stop_event = threading.Event()
    source.set_stop_event(stop_event)
    source._cap = _AlwaysFailingCap()
    source._backoff_seconds = 20.0  # would block ~20s with a plain time.sleep

    def request_stop_soon():
        time.sleep(0.2)
        stop_event.set()

    threading.Thread(target=request_stop_soon).start()

    started = time.time()
    ret, _ = source.read()
    elapsed = time.time() - started

    assert ret is False
    assert elapsed < 2.0, f"stop_event did not interrupt the backoff wait (took {elapsed:.1f}s)"


def test_rtsp_backoff_wait_without_stop_event_still_waits():
    # No stop_event registered - falls back to the original blocking sleep,
    # confirming the interrupt path doesn't change behavior when unused.
    source = RTSPSource("cam_test", "rtsp://unreachable.invalid:554/stream")
    source._cap = _AlwaysFailingCap()
    source._backoff_seconds = 0.3

    started = time.time()
    ret, _ = source.read()
    elapsed = time.time() - started

    assert ret is False
    assert elapsed >= 0.3
