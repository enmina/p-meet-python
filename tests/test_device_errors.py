"""Exercise device failure and release paths using fake hardware APIs."""
import queue
import sys
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pmeet.media import Media


class DeviceErrorTests(unittest.TestCase):
    def test_F33_camera_denied_keeps_app_alive_and_releases(self):
        events = queue.Queue()
        media = Media(events)
        media.camera = True
        released = threading.Event()
        fake_capture = SimpleNamespace(set=lambda *x: None,
                                       read=lambda: (False, None),
                                       release=released.set)
        fake_cv = SimpleNamespace(VideoCapture=lambda _: fake_capture,
                                  CAP_PROP_FRAME_WIDTH=3, CAP_PROP_FRAME_HEIGHT=4)
        with patch.dict(sys.modules, {"cv2": fake_cv}):
            thread = threading.Thread(target=media.capture)
            thread.start()
            try:
                msg = events.get(timeout=3)
                self.assertEqual(msg["device"], "camera")
                self.assertFalse(media.camera)
            finally:
                media.closed.set()
                thread.join(2)
        self.assertTrue(released.is_set())
        self.assertFalse(thread.is_alive())

    def test_F33_microphone_denied_is_reported(self):
        events = queue.Queue()
        media = Media(events)
        media.mic = True

        def denied(**kw):
            raise RuntimeError("Permission denied")

        fake_sd = SimpleNamespace(RawInputStream=denied)
        with patch.dict(sys.modules, {"sounddevice": fake_sd}):
            thread = threading.Thread(target=media.record)
            thread.start()
            try:
                self.assertEqual(events.get(timeout=3)["device"], "mic")
                self.assertFalse(media.mic)
            finally:
                media.closed.set()
                thread.join(2)
        self.assertFalse(thread.is_alive())

    def test_F71_microphone_stream_is_closed_on_exit(self):
        events = queue.Queue()
        media = Media(events)
        media.mic = True
        closed = threading.Event()

        def read(frames):
            media.closed.set()
            return bytes(640), False

        fake_stream = SimpleNamespace(start=lambda: None, close=closed.set, read=read)
        with patch.dict(sys.modules, {"sounddevice": SimpleNamespace(RawInputStream=lambda **kw: fake_stream)}):
            media.record()
        self.assertTrue(closed.is_set())
        self.assertFalse(media.streams)
