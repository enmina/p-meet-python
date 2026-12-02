"""JPEG video/screen and PCM audio. Device errors do not end a meeting."""
from collections import defaultdict, deque
import io
import threading
import time

from .protocol import AUDIO, VIDEO, SCREEN


class Media:
    def __init__(self, events, camera_index=0, input_device=None, output_device=None):
        self.events = events
        self.camera_index = camera_index
        self.input_device, self.output_device = input_device, output_device
        self.closed = threading.Event()
        self.camera = self.mic = self.screen = False
        self.session = None
        self.lock = threading.Lock()
        self.frames = {}
        self.audio = defaultdict(lambda: deque(maxlen=8))
        self.members = set()
        self.active = {}
        self.streams = []

    def notify(self, kind, message):
        try:
            self.events.put_nowait({"type": "device_error", "device": kind, "message": message})
        except Exception:
            pass

    def close_stream(self, stream):
        try:
            stream.close()
        finally:
            with self.lock:
                if stream in self.streams:
                    self.streams.remove(stream)

    def start(self):
        self.threads = [threading.Thread(target=f, daemon=True) for f in
                        (self.capture, self.record, self.play)]
        for thread in self.threads:
            thread.start()

    def set_members(self, members):
        with self.lock:
            self.members = set(members)
            self.frames = {k: v for k, v in self.frames.items() if k == "self" or k in self.members}
            for pid in list(self.audio):
                if pid not in self.members:
                    del self.audio[pid]
            self.active = {k: v for k, v in self.active.items() if k in self.members}

    def receive(self, kind, pid, data):
        with self.lock:
            if pid not in self.members:
                return
        if kind == AUDIO:
            import numpy as np
            samples = np.frombuffer(data, dtype="<i2")
            with self.lock:
                self.audio[pid].append(samples.copy())
                if float(np.mean(np.abs(samples.astype(np.float32)))) > 700:
                    self.active[pid] = time.monotonic()
        else:
            try:
                from PIL import Image
                with Image.open(io.BytesIO(data)) as img:
                    if img.width > 1280 or img.height > 720:
                        return
                    frame = img.convert("RGB")
                with self.lock:
                    self.frames[pid] = (time.monotonic(), kind, frame)
            except Exception:
                pass  # Incomplete/corrupt JPEG is disposable real-time data.

    def capture(self):
        cap = screen_capture = None
        try:
            while not self.closed.is_set():
                started = time.monotonic()
                if not (self.camera or self.screen):
                    if cap:
                        cap.release()
                        cap = None
                    if screen_capture:
                        screen_capture.close()
                        screen_capture = None
                    self.closed.wait(.1)
                    continue
                try:
                    import cv2
                    from PIL import Image
                    if self.screen:
                        import mss
                        if screen_capture is None:
                            screen_capture = mss.mss()
                        shot = screen_capture.grab(screen_capture.monitors[1])
                        img = Image.frombytes("RGB", shot.size, shot.rgb)
                        img.thumbnail((960, 540))
                        kind = SCREEN
                        if cap:
                            cap.release()
                            cap = None
                    else:
                        if screen_capture:
                            screen_capture.close()
                            screen_capture = None
                        if cap is None:
                            cap = cv2.VideoCapture(self.camera_index)
                            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 360)
                        ok, bgr = cap.read()
                        if not ok:
                            raise RuntimeError("Camera unavailable or permission denied")
                        img = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB))
                        img.thumbnail((640, 360))
                        kind = VIDEO
                    buffer = io.BytesIO()
                    img.save(buffer, format="JPEG", quality=55)
                    with self.lock:
                        self.frames["self"] = (time.monotonic(), kind, img)
                    if self.session:
                        self.session.send_media(kind, buffer.getvalue())
                except Exception as exc:
                    failed = "screen" if self.screen else "camera"
                    if self.screen:
                        self.screen = False
                    else:
                        self.camera = False
                    self.notify(failed, str(exc))
                    if cap:
                        cap.release()
                        cap = None
                    self.closed.wait(.1)
                self.closed.wait(max(0, 1 / 10 - (time.monotonic() - started)))
        finally:
            if cap:
                cap.release()
            if screen_capture:
                screen_capture.close()

    def record(self):
        stream = None
        try:
            while not self.closed.is_set():
                if not self.mic:
                    if stream:
                        self.close_stream(stream)
                        stream = None
                    self.closed.wait(.08)
                    continue
                try:
                    import sounddevice as sd
                    if stream is None:
                        stream = sd.RawInputStream(samplerate=16000, blocksize=320,
                                                   channels=1, dtype="int16", device=self.input_device)
                        stream.start()
                        with self.lock:
                            self.streams.append(stream)
                    data, overflow = stream.read(320)
                    if self.session and self.mic:
                        self.session.send_media(AUDIO, bytes(data))
                except Exception as exc:
                    self.mic = False
                    self.notify("mic", str(exc))
                    if stream:
                        self.close_stream(stream)
                        stream = None
        finally:
            if stream:
                self.close_stream(stream)

    def play(self):
        stream = None
        try:
            import numpy as np
            import sounddevice as sd
            while not self.closed.is_set():
                with self.lock:
                    blocks = [q.popleft() for q in self.audio.values() if q]
                if not blocks:
                    self.closed.wait(.01)
                    continue
                if stream is None:
                    stream = sd.RawOutputStream(samplerate=16000, blocksize=320,
                                                channels=1, dtype="int16", device=self.output_device)
                    stream.start()
                    with self.lock:
                        self.streams.append(stream)
                mixed = np.clip(np.sum(blocks, axis=0, dtype=np.int32), -32768, 32767).astype("<i2")
                stream.write(mixed.tobytes())
        except Exception as exc:
            self.notify("speaker", str(exc))
        finally:
            if stream:
                self.close_stream(stream)

    def close(self):
        self.closed.set()
        self.mic = self.camera = self.screen = False
        # Abort blocked PortAudio I/O before joining its worker threads.
        with self.lock:
            streams = self.streams.copy()
        for stream in streams:
            try:
                stream.abort()
            except Exception:
                pass
        for thread in getattr(self, "threads", []):
            thread.join(timeout=1.5)
