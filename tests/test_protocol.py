import unittest

from pmeet.protocol import (AUDIO, VIDEO, REGISTER, Bucket, CHUNK, ProtocolError,
                            Reassembler, decode, display_name, encode, packet,
                            room_code, unpack)


class ProtocolTests(unittest.TestCase):
    def test_F13_normalize(self):
        self.assertEqual(room_code(" ab ۱۲٣\t۴ "), "AB1234")

    def test_F14_bad_codes(self):
        for value in (None, "", "الف", "abc!", "a" * 33, 12, "ß", "ı"):
            with self.subTest(value=value), self.assertRaises(ProtocolError):
                room_code(value)

    def test_F14_bad_names(self):
        for value in (None, "  ", "x" * 41, "a\x00b", "a\nb"):
            with self.subTest(value=value), self.assertRaises(ProtocolError):
                display_name(value)

    def test_F11_persian_name(self):
        self.assertEqual(display_name("  سارا  "), "سارا")

    def test_control_round_trip(self):
        self.assertEqual(decode(encode({"type": "chat", "text": "سلام"}))["text"], "سلام")

    def test_bad_control(self):
        for data in (b"{}", b"[]", b"{", b"\xff", b'{"v":2,"type":"ping"}'):
            with self.subTest(data=data), self.assertRaises(ProtocolError):
                decode(data)

    def test_control_size_limit(self):
        with self.assertRaises(ProtocolError):
            encode({"type": "chat", "text": "x" * 20000})

    def test_rate_limit(self):
        b = Bucket(.001, 2)
        self.assertTrue(b.take())
        self.assertTrue(b.take())
        self.assertFalse(b.take())

    def test_udp_bad_header(self):
        for raw in (b"x", bytes(2000), b"XX" + bytes(41)):
            with self.subTest(length=len(raw)), self.assertRaises(ValueError):
                unpack(raw)

    def test_fragment_reorder(self):
        r = Reassembler()
        pid, token = "01" * 16, "02" * 16
        self.assertIsNone(r.add(packet(VIDEO, pid, token, 1, 1, 2, b"b")))
        self.assertEqual(r.add(packet(VIDEO, pid, token, 1, 0, 2, b"a")), (VIDEO, pid, b"ab"))

    def test_fragment_loss_and_late_frame(self):
        r = Reassembler()
        pid, token = "01" * 16, "02" * 16
        self.assertIsNone(r.add(packet(VIDEO, pid, token, 1, 0, 2, b"lost frame")))
        self.assertEqual(r.add(packet(VIDEO, pid, token, 2, 0, 1, b"new"))[2], b"new")
        self.assertIsNone(r.add(packet(VIDEO, pid, token, 1, 1, 2, b"late")))

    def test_duplicate_audio_and_sequence_wrap(self):
        r = Reassembler()
        pid, token = "01" * 16, "02" * 16
        raw = packet(AUDIO, pid, token, 0xFFFFFFFF, payload=bytes(640))
        self.assertIsNotNone(r.add(raw))
        self.assertIsNone(r.add(raw))
        self.assertIsNotNone(r.add(packet(AUDIO, pid, token, 0, payload=bytes(640))))

    def test_bounded_fragment_cache(self):
        r = Reassembler()
        for i in range(500):
            r.add(packet(VIDEO, "01" * 16, "02" * 16, i, 0, 2, b"x"))
        self.assertLessEqual(len(r.frames), 64)

    def test_invalid_audio_length(self):
        with self.assertRaises(ValueError):
            unpack(packet(AUDIO, "01" * 16, "02" * 16, payload=b"short"))

    def test_registration(self):
        self.assertEqual(unpack(packet(REGISTER, "01" * 16, "02" * 16))[0], REGISTER)
