import importlib.util
import io
import queue
import unittest

from pmeet.protocol import AUDIO, VIDEO, SCREEN
from pmeet.media import Media


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"), "Install requirements.txt for media tests")
class MediaTests(unittest.TestCase):
    def setUp(self):
        self.media = Media(queue.Queue())
        self.media.set_members(["alice"])

    def jpeg(self, size=(640, 360)):
        from PIL import Image
        stream = io.BytesIO()
        Image.new("RGB", size, "#537bfa").save(stream, "JPEG")
        return stream.getvalue()

    def test_F31_decode_real_jpeg(self):
        self.media.receive(VIDEO, "alice", self.jpeg())
        self.assertEqual(self.media.frames["alice"][2].size, (640, 360))

    def test_F61_screen_jpeg(self):
        self.media.receive(SCREEN, "alice", self.jpeg((960, 540)))
        self.assertEqual(self.media.frames["alice"][1], SCREEN)

    def test_reject_oversized_resolution(self):
        self.media.receive(VIDEO, "alice", self.jpeg((1281, 720)))
        self.assertFalse(self.media.frames)

    def test_reject_corrupt_jpeg(self):
        self.media.receive(VIDEO, "alice", b"not an image")
        self.assertFalse(self.media.frames)

    def test_reject_unknown_participant(self):
        self.media.receive(VIDEO, "unknown", self.jpeg())
        self.assertFalse(self.media.frames)

    def test_F23_remove_media_resources(self):
        self.media.receive(VIDEO, "alice", self.jpeg())
        self.media.receive(AUDIO, "alice", bytes(640))
        self.media.set_members([])
        self.assertFalse(self.media.frames)
        self.assertFalse(self.media.audio)

    def test_audio_jitter_queue_is_bounded(self):
        for _ in range(100):
            self.media.receive(AUDIO, "alice", bytes(640))
        self.assertEqual(len(self.media.audio["alice"]), 8)

    def test_F37_active_speaker(self):
        self.media.receive(AUDIO, "alice", b"\x00\x10" * 320)
        self.assertIn("alice", self.media.active)
