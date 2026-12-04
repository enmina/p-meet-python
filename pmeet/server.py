"""Authoritative room state and UDP relay. Only the standard library is needed."""
import argparse
import asyncio
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
import random
import secrets
import ssl
import time

from .protocol import (AUDIO, VIDEO, SCREEN, REGISTER, HEADER, MAX_CHAT,
                       MAX_CONTROL, Bucket, ProtocolError, decode, encode,
                       display_name, room_code, unpack)

log = logging.getLogger("pmeet.server")


@dataclass
class Peer:
    id: str
    name: str
    room: str
    resume: str
    media_token: str
    writer: object
    ip: str
    mic: bool = False
    camera: bool = False
    udp: object = None
    last_seen: float = field(default_factory=time.monotonic)
    rate: object = field(default_factory=lambda: Bucket(12, 30))
    media_rate: object = field(default_factory=lambda: Bucket(400000, 500000))
    out: object = field(default_factory=lambda: asyncio.Queue(maxsize=128))

    def public(self):
        return {"id": self.id, "name": self.name, "mic": self.mic, "camera": self.camera}


@dataclass
class Room:
    peers: dict = field(default_factory=dict)
    history: object = field(default_factory=lambda: deque(maxlen=50))
    screen: object = None


class Relay(asyncio.DatagramProtocol):
    def __init__(self, server):
        self.server = server

    def connection_made(self, transport):
        self.transport = transport

    def datagram_received(self, raw, addr):
        try:
            kind, pid, token, seq, index, count, payload = unpack(raw)
        except ValueError:
            return
        p = self.server.peers.get(pid)
        if not p or not secrets.compare_digest(p.media_token, token) or p.ip != addr[0]:
            return
        if not p.media_rate.take(len(raw)):
            return
        if kind == REGISTER:
            p.udp = addr  # Authenticated NAT/address rebinding, same IP as control socket.
            self.transport.sendto(raw, addr)
            return
        if p.udp != addr:
            return
        room = self.server.rooms[p.room]
        if (kind == AUDIO and not p.mic) or (kind == VIDEO and not p.camera) or (kind == SCREEN and room.screen != pid):
            return
        # Never disclose the sender's bearer token to other participants.
        forwarded = raw[:19] + bytes(16) + raw[35:]
        for target in tuple(room.peers.values()):
            if target.id != pid and target.udp:
                self.server.forward(forwarded, target.udp)


class Server:
    def __init__(self, host="0.0.0.0", port=8765, media_port=8766,
                 capacity=8, heartbeat=12, max_connections=256, ssl_context=None,
                 loss=0, delay_ms=0, media_kbps=0):
        if not 4 <= capacity <= 32:
            raise ValueError("Capacity must be between 4 and 32")
        if not 1 <= heartbeat <= 300:
            raise ValueError("Heartbeat timeout must be between 1 and 300 seconds")
        self.host, self.port, self.media_port = host, port, media_port
        self.capacity, self.heartbeat = capacity, heartbeat
        self.max_connections, self.ssl_context = max_connections, ssl_context
        if not 0 <= loss <= 1 or not 0 <= delay_ms <= 5000 or media_kbps < 0:
            raise ValueError("Invalid media impairment settings")
        self.loss, self.delay = loss, delay_ms / 1000
        self.bandwidth = Bucket(media_kbps * 125, max(1200, media_kbps * 125)) if media_kbps else None
        self.pending = set()
        self.stats = {"forwarded": 0, "dropped": 0}
        self.rooms, self.peers = {}, {}
        self.connections = set()
        self.tasks = set()

    async def start(self):
        loop = asyncio.get_running_loop()
        self.udp, self.relay = await loop.create_datagram_endpoint(
            lambda: Relay(self), local_addr=(self.host, self.media_port))
        self.media_port = self.udp.get_extra_info("sockname")[1]
        try:
            self.tcp = await asyncio.start_server(self.handle, self.host, self.port,
                                                 limit=MAX_CONTROL, ssl=self.ssl_context)
        except BaseException:
            self.udp.close()
            raise
        self.port = self.tcp.sockets[0].getsockname()[1]
        self.reaper = asyncio.create_task(self.reap())
        log.info("TCP %s:%s, UDP %s:%s", self.host, self.port, self.host, self.media_port)
        return self

    async def close(self):
        self.tcp.close()
        self.reaper.cancel()
        for writer in tuple(self.connections):
            writer.close()
        for task in tuple(self.tasks):
            task.cancel()
        await asyncio.gather(self.reaper, *tuple(self.tasks), return_exceptions=True)
        await self.tcp.wait_closed()
        for handle in self.pending:
            handle.cancel()
        self.pending.clear()
        self.udp.close()

    def forward(self, raw, addr):
        """Optional application-level egress impairment, never an OS network change."""
        if random.random() < self.loss or (self.bandwidth and not self.bandwidth.take(len(raw))):
            self.stats["dropped"] += 1
            return
        if self.delay:
            if len(self.pending) >= 512:
                self.stats["dropped"] += 1
                return
            def deliver():
                self.pending.discard(handle)
                self.udp.sendto(raw, addr)
                self.stats["forwarded"] += 1
            handle = asyncio.get_running_loop().call_later(self.delay, deliver)
            self.pending.add(handle)
        else:
            self.udp.sendto(raw, addr)
            self.stats["forwarded"] += 1

    def emit(self, peer, message):
        try:
            peer.out.put_nowait(message)
        except asyncio.QueueFull:
            peer.writer.close()  # A slow client must not hold up an entire room.

    def broadcast(self, room, message):
        for peer in tuple(room.peers.values()):
            self.emit(peer, message)

    async def pump(self, peer):
        try:
            while True:
                message = await peer.out.get()
                peer.writer.write(encode(message))
                await asyncio.wait_for(peer.writer.drain(), 5)
        except (OSError, ValueError, asyncio.TimeoutError):
            peer.writer.close()

    def snapshot(self, room):
        return {"type": "presence", "members": [p.public() for p in room.peers.values()], "screen": room.screen}

    def join(self, msg, writer):
        code, name = room_code(msg.get("room")), display_name(msg.get("name"))
        room = self.rooms.get(code)
        old = next((p for p in room.peers.values() if p.name.casefold() == name.casefold()), None) if room else None
        resume = msg.get("resume")
        if old:
            if (not isinstance(resume, str) or len(resume) != 64 or not resume.isascii()
                    or not secrets.compare_digest(old.resume, resume)):
                raise ProtocolError("DUPLICATE_NAME", "This display name is already in the room")
            # Resume credentials are required to replace an apparently live connection.
            # Keep room history even when the sole participant resumes.
            del self.peers[old.id]
            del room.peers[old.id]
            if room.screen == old.id:
                room.screen = None
            old.writer.close()
        if room and len(room.peers) >= self.capacity:
            raise ProtocolError("ROOM_FULL", "Room is full")
        room = self.rooms.setdefault(code, Room())
        peer = Peer(secrets.token_hex(16), name, code, secrets.token_hex(32),
                    secrets.token_hex(16), writer, writer.get_extra_info("peername")[0])
        self.peers[peer.id] = room.peers[peer.id] = peer
        self.emit(peer, {"type": "joined", "id": peer.id, "room": code,
                         "resume": peer.resume, "media_token": peer.media_token,
                         "media_port": self.media_port, "heartbeat": self.heartbeat,
                         "members": [p.public() for p in room.peers.values()],
                         "screen": room.screen, "history": []})
        # History uses separate bounded frames, so 50 long messages cannot
        # overflow the maximum control-frame size during join.
        for entry in room.history:
            self.emit(peer, entry)
        self.broadcast(room, self.snapshot(room))
        return peer

    def remove(self, peer, notify=True):
        if self.peers.get(peer.id) is not peer:
            return
        del self.peers[peer.id]
        room = self.rooms[peer.room]
        del room.peers[peer.id]
        if room.screen == peer.id:
            room.screen = None
        if not room.peers:
            del self.rooms[peer.room]
        elif notify:
            self.broadcast(room, self.snapshot(room))

    def dispatch(self, peer, msg):
        room = self.rooms[peer.room]
        kind = msg["type"]
        if kind == "ping":
            self.emit(peer, {"type": "pong"})
        elif kind == "chat":
            text = msg.get("text")
            if not isinstance(text, str) or not text.strip() or len(text) > MAX_CHAT:
                raise ProtocolError("INVALID_CHAT", f"Message must contain 1-{MAX_CHAT} characters")
            self.broadcast(room, self.chat(peer, text))
        elif kind == "state":
            if type(msg.get("mic")) is not bool or type(msg.get("camera")) is not bool:
                raise ProtocolError("INVALID_STATE", "mic and camera must be booleans")
            peer.mic, peer.camera = msg["mic"], msg["camera"]
            self.broadcast(room, self.snapshot(room))
        elif kind == "screen_start":
            if room.screen not in (None, peer.id):
                raise ProtocolError("SCREEN_BUSY", "Another member is sharing their screen")
            room.screen = peer.id
            self.broadcast(room, self.snapshot(room))
        elif kind == "screen_stop":
            if room.screen == peer.id:
                room.screen = None
                self.broadcast(room, self.snapshot(room))
        elif kind != "leave":
            raise ProtocolError("UNKNOWN_TYPE", "Unknown control message")

    def chat(self, peer, text):
        msg = {"type": "chat", "id": peer.id, "name": peer.name, "text": text,
               "time": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        self.rooms[peer.room].history.append(msg)
        return msg

    async def handle(self, reader, writer):
        task = asyncio.current_task()
        self.tasks.add(task)
        peer = pump = None
        try:
            if len(self.connections) >= self.max_connections:
                return
            self.connections.add(writer)
            raw = await asyncio.wait_for(reader.readline(), 8)
            msg = decode(raw)
            if msg["type"] != "join":
                raise ProtocolError("JOIN_REQUIRED", "First message must be join")
            peer = self.join(msg, writer)
            pump = asyncio.create_task(self.pump(peer))
            while not reader.at_eof():
                raw = await reader.readline()
                if not raw:
                    break
                if not peer.rate.take():
                    raise ProtocolError("RATE_LIMIT", "Control message rate exceeded")
                try:
                    msg = decode(raw)
                    peer.last_seen = time.monotonic()
                    self.dispatch(peer, msg)
                    if msg["type"] == "leave":
                        break
                except ProtocolError as exc:
                    self.emit(peer, {"type": "error", "code": exc.code, "message": str(exc)})
        except ProtocolError as exc:
            try:
                writer.write(encode({"type": "error", "code": exc.code, "message": str(exc)}))
                await asyncio.wait_for(writer.drain(), 2)
            except (OSError, asyncio.TimeoutError):
                pass
        except ValueError:
            try:
                writer.write(encode({"type": "error", "code": "TOO_LARGE", "message": "Control frame exceeds limit"}))
                await asyncio.wait_for(writer.drain(), 2)
            except (OSError, asyncio.TimeoutError):
                pass
        except (OSError, asyncio.TimeoutError, asyncio.IncompleteReadError):
            pass
        finally:
            if peer:
                self.remove(peer)
            if pump:
                pump.cancel()
                await asyncio.gather(pump, return_exceptions=True)
            writer.close()
            try:
                await writer.wait_closed()
            except OSError:
                pass
            self.connections.discard(writer)
            self.tasks.discard(task)

    async def reap(self):
        while True:
            await asyncio.sleep(min(1, self.heartbeat / 2))
            for peer in tuple(self.peers.values()):
                if time.monotonic() - peer.last_seen > self.heartbeat:
                    self.remove(peer)
                    peer.writer.close()


async def run(args):
    ctx = None
    if bool(args.cert) != bool(args.key):
        raise ValueError("Supply both --cert and --key")
    if args.cert:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(args.cert, args.key)
    server = await Server(args.host, args.port, args.media_port, args.capacity,
                          args.timeout, ssl_context=ctx, loss=args.loss,
                          delay_ms=args.delay_ms, media_kbps=args.media_kbps).start()
    try:
        async with server.tcp:
            await server.tcp.serve_forever()
    finally:
        await server.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--media-port", type=int, default=8766)
    parser.add_argument("--capacity", type=int, default=8)
    parser.add_argument("--timeout", type=float, default=12)
    parser.add_argument("--cert")
    parser.add_argument("--key")
    parser.add_argument("--loss", type=float, default=0, help="Simulated server media egress loss, 0..1")
    parser.add_argument("--delay-ms", type=float, default=0, help="Simulated server media egress delay")
    parser.add_argument("--media-kbps", type=float, default=0, help="Global media egress token-bucket limit; 0=unlimited")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        asyncio.run(run(args))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
