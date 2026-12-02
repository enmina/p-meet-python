"""Threaded client transport, independent of Tk and capture devices."""
import queue
import random
import select
import socket
import ssl
import threading
import time

from .protocol import (CHUNK, MAX_CONTROL, MAX_FRAME, REGISTER, Reassembler,
                       decode, encode, packet)


class Session:
    def __init__(self, host, port, name, room, events, on_media=None, ca=None):
        self.host, self.port, self.name, self.room = host, port, name, room
        self.events, self.on_media, self.ca = events, on_media, ca
        self.closed = threading.Event()
        self.out = queue.Queue(maxsize=64)
        self.lock = threading.Lock()
        self.credentials = None
        self.resume = None
        self.sock = None
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind(("0.0.0.0", 0))
        self.udp.settimeout(.3)
        self.seq = 0
        self.reassembler = Reassembler()

    def start(self):
        self.threads = [threading.Thread(target=self.control, daemon=True),
                        threading.Thread(target=self.media_loop, daemon=True)]
        for thread in self.threads:
            thread.start()

    def notify(self, message):
        try:
            self.events.put_nowait(message)
        except queue.Full:
            # Control events must not silently disappear and leave stale UI state.
            self.closed.set()

    def send(self, kind, **fields):
        try:
            self.out.put_nowait({"type": kind, **fields})
            return True
        except queue.Full:
            self.notify({"type": "error", "code": "LOCAL_BUSY", "message": "Outgoing queue is full"})
            return False

    def send_media(self, kind, data):
        if not data or len(data) > MAX_FRAME:
            return
        with self.lock:
            credentials = self.credentials
            seq = self.seq
            self.seq = (self.seq + 1) & 0xFFFFFFFF
        if not credentials:
            return
        pid, token, addr = credentials
        count = (len(data) + CHUNK - 1) // CHUNK
        try:
            for index in range(count):
                self.udp.sendto(packet(kind, pid, token, seq, index, count,
                                       data[index * CHUNK:(index + 1) * CHUNK]), addr)
        except OSError:
            pass

    def control(self):
        attempt = 0
        while not self.closed.is_set():
            sock = None
            try:
                self.notify({"type": "connection", "status": "connecting" if not self.resume else "reconnecting"})
                sock = socket.create_connection((self.host, self.port), timeout=5)
                if self.ca:
                    ctx = ssl.create_default_context(cafile=self.ca)
                    sock = ctx.wrap_socket(sock, server_hostname=self.host)
                self.sock = sock
                sock.settimeout(3)
                ip = sock.getpeername()[0]
                sock.sendall(encode({"type": "join", "room": self.room, "name": self.name, "resume": self.resume}))
                buf = b""
                last_rx = last_ping = time.monotonic()
                joined = False
                timeout = 12
                while not self.closed.is_set():
                    now = time.monotonic()
                    if now - last_rx > timeout:
                        raise OSError("Server heartbeat timed out")
                    if joined:
                        if now - last_ping >= min(2, timeout / 3):
                            sock.sendall(encode({"type": "ping"}))
                            last_ping = now
                        for _ in range(8):
                            try:
                                msg = self.out.get_nowait()
                            except queue.Empty:
                                break
                            sock.sendall(encode(msg))
                    ready, _, _ = select.select([sock], [], [], .08)
                    if not ready and not (self.ca and sock.pending()):
                        continue
                    data = sock.recv(8192)
                    if not data:
                        raise OSError("Server closed connection")
                    buf += data
                    while b"\n" in buf:
                        raw, buf = buf.split(b"\n", 1)
                        msg = decode(raw)
                        last_rx = time.monotonic()
                        if msg["type"] == "joined":
                            self.resume = msg["resume"]
                            self.room = msg["room"]
                            timeout = msg["heartbeat"]
                            with self.lock:
                                self.credentials = (msg["id"], msg["media_token"], (ip, msg["media_port"]))
                            joined, attempt = True, 0
                        if msg["type"] == "error" and not joined:
                            self.notify(msg)
                            self.closed.set()
                            break
                        self.notify(msg)
                    if len(buf) > MAX_CONTROL:
                        raise ValueError("Oversized server frame")
            except (OSError, ValueError) as exc:
                if not self.closed.is_set():
                    self.notify({"type": "connection", "status": "reconnecting", "detail": str(exc)})
            finally:
                with self.lock:
                    self.credentials = None
                self.sock = None
                if sock:
                    sock.close()
                # Do not replay old chat or screen requests after reconnection.
                while True:
                    try:
                        self.out.get_nowait()
                    except queue.Empty:
                        break
            delay = min(8, .5 * 2 ** min(attempt, 4)) + random.uniform(0, .25)
            attempt += 1
            self.closed.wait(delay)

    def media_loop(self):
        last_register = 0
        while not self.closed.is_set():
            with self.lock:
                credentials = self.credentials
            if not credentials:
                self.closed.wait(.1)
                continue
            pid, token, addr = credentials
            try:
                if time.monotonic() - last_register > 1:
                    self.udp.sendto(packet(REGISTER, pid, token), addr)
                    last_register = time.monotonic()
                raw, sender = self.udp.recvfrom(1500)
                if sender != addr:
                    continue
                result = self.reassembler.add(raw)
                if result and self.on_media:
                    self.on_media(*result)
            except (OSError, ValueError):
                pass

    def close(self):
        self.closed.set()
        sock = self.sock
        if sock:
            try:
                sock.sendall(encode({"type": "leave"}))
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        self.udp.close()
        for thread in getattr(self, "threads", []):
            if thread is not threading.current_thread():
                thread.join(timeout=.5)
