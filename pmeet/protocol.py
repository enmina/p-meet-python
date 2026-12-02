"""Shared, bounded control framing and authenticated UDP media format."""
import json
import re
import secrets
import struct
import time
import unicodedata

VERSION = 1
MAX_CONTROL = 16384
MAX_CHAT = 2000
CHUNK = 1100
MAX_FRAME = 220000
# magic, kind, participant id, bearer token, sequence, fragment, fragment count
HEADER = struct.Struct("!2sB16s16sIHH")
MAGIC = b"PM"
REGISTER, AUDIO, VIDEO, SCREEN = 0, 1, 2, 3


class ProtocolError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


def room_code(value):
    if not isinstance(value, str) or len(value) > 128:
        raise ProtocolError("INVALID_ROOM", "Room code must be a short string")
    value = "".join(c for c in value if not c.isspace())
    value = value.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789"))
    if not re.fullmatch(r"[A-Za-z0-9]{1,32}", value):
        raise ProtocolError("INVALID_ROOM", "Use 1-32 Latin letters or digits")
    return value.upper()


def display_name(value):
    if not isinstance(value, str):
        raise ProtocolError("INVALID_NAME", "Name must be text")
    value = unicodedata.normalize("NFKC", value).strip()
    if not 1 <= len(value) <= 40 or any(unicodedata.category(c).startswith("C") for c in value):
        raise ProtocolError("INVALID_NAME", "Name must contain 1-40 printable characters")
    return value


def new_room():
    return secrets.token_hex(4).upper()


def encode(message):
    raw = json.dumps({"v": VERSION, **message}, ensure_ascii=False, allow_nan=False).encode("utf-8") + b"\n"
    if len(raw) > MAX_CONTROL:
        raise ProtocolError("TOO_LARGE", "Control frame exceeds limit")
    return raw


def decode(raw):
    if len(raw) > MAX_CONTROL:
        raise ProtocolError("TOO_LARGE", "Control frame exceeds limit")
    try:
        msg = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError) as exc:
        raise ProtocolError("BAD_JSON", "Expected UTF-8 JSON") from exc
    if not isinstance(msg, dict) or msg.get("v") != VERSION or not isinstance(msg.get("type"), str):
        raise ProtocolError("BAD_MESSAGE", "Expected version 1 and a type")
    return msg


class Bucket:
    """Monotonic token bucket. A single event loop/thread owns each bucket."""
    def __init__(self, rate, burst):
        self.rate, self.burst = rate, burst
        self.tokens, self.last = float(burst), time.monotonic()

    def take(self, amount=1):
        now = time.monotonic()
        self.tokens = min(self.burst, self.tokens + (now - self.last) * self.rate)
        self.last = now
        if amount > self.tokens:
            return False
        self.tokens -= amount
        return True


def packet(kind, pid, token, seq=0, index=0, count=1, payload=b""):
    return HEADER.pack(MAGIC, kind, bytes.fromhex(pid), bytes.fromhex(token), seq, index, count) + payload


def unpack(raw):
    if not HEADER.size <= len(raw) <= HEADER.size + CHUNK:
        raise ValueError("Invalid datagram size")
    magic, kind, pid, token, seq, index, count = HEADER.unpack_from(raw)
    if magic != MAGIC or kind not in (REGISTER, AUDIO, VIDEO, SCREEN):
        raise ValueError("Invalid media header")
    if not 1 <= count <= 200 or index >= count:
        raise ValueError("Invalid fragment count")
    payload = raw[HEADER.size:]
    if kind == REGISTER and (payload or count != 1 or index != 0):
        raise ValueError("Invalid registration")
    if kind == AUDIO and (len(payload) != 640 or count != 1):
        raise ValueError("Audio must be 20ms mono PCM16 at 16kHz")
    return kind, pid.hex(), token.hex(), seq, index, count, payload


class Reassembler:
    """Bounded frame cache; never retransmit stale real-time video."""
    def __init__(self):
        self.frames = {}
        self.latest = {}

    def add(self, raw):
        kind, pid, _, seq, index, count, payload = unpack(raw)
        if kind == REGISTER:
            return None
        now = time.monotonic()
        self.frames = {k: v for k, v in self.frames.items() if now - v[0] < .6}
        stream = (pid, kind)
        old = self.latest.get(stream)
        if old is not None and not 0 < ((seq - old) & 0xFFFFFFFF) < 0x80000000:
            return None
        key = (pid, kind, seq)
        if key not in self.frames:
            if len(self.frames) >= 64:
                self.frames.pop(next(iter(self.frames)))
            self.frames[key] = (now, count, {})
        _, expected, parts = self.frames[key]
        if count != expected:
            return None
        parts[index] = payload
        if len(parts) != count:
            return None
        del self.frames[key]
        data = b"".join(parts[i] for i in range(count))
        if len(data) > MAX_FRAME:
            return None
        self.latest[stream] = seq
        if len(self.latest) > 256:
            self.latest.pop(next(iter(self.latest)))
        return kind, pid, data
