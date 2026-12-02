import asyncio
import unittest

from pmeet.protocol import AUDIO, VIDEO, SCREEN, REGISTER, decode, encode, packet, unpack
from pmeet.server import Server


class Client:
    async def open(self, server, name="Alice", room="test", resume=None):
        self.reader, self.writer = await asyncio.open_connection("127.0.0.1", server.port)
        self.writer.write(encode({"type": "join", "room": room, "name": name, "resume": resume}))
        await self.writer.drain()
        self.joined = await self.get()
        return self

    async def send(self, kind, **fields):
        self.writer.write(encode({"type": kind, **fields}))
        await self.writer.drain()

    async def get(self, kind=None):
        while True:
            raw = await asyncio.wait_for(self.reader.readline(), 2)
            if not raw:
                return {"type": "closed"}
            msg = decode(raw)
            if kind is None or msg["type"] == kind or msg["type"] == "closed":
                return msg

    async def close(self):
        self.writer.close()
        await self.writer.wait_closed()


class DatagramQueue(asyncio.DatagramProtocol):
    def __init__(self):
        self.q = asyncio.Queue()

    def datagram_received(self, data, addr):
        self.q.put_nowait(data)


class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.server = await Server("127.0.0.1", 0, 0, capacity=4, heartbeat=2).start()
        self.clients, self.datagrams = [], []

    async def asyncTearDown(self):
        for client in self.clients:
            await client.close()
        for transport, _ in self.datagrams:
            transport.close()
        await self.server.close()

    async def client(self, name="Alice", room="test", resume=None):
        c = await Client().open(self.server, name, room, resume)
        self.clients.append(c)
        return c

    async def udp(self, client):
        transport, proto = await asyncio.get_running_loop().create_datagram_endpoint(
            DatagramQueue, local_addr=("127.0.0.1", 0))
        self.datagrams.append((transport, proto))
        transport.sendto(packet(REGISTER, client.joined["id"], client.joined["media_token"]),
                         ("127.0.0.1", self.server.media_port))
        await asyncio.wait_for(proto.q.get(), 1)
        return transport, proto

    async def test_F11_F21_join_snapshot(self):
        a = await self.client()
        b = await self.client("Bob")
        self.assertEqual(a.joined["room"], "TEST")
        self.assertEqual([p["name"] for p in b.joined["members"]], ["Alice", "Bob"])

    async def test_F14_duplicate_name_case_insensitive(self):
        await self.client()
        b = await self.client("alice")
        self.assertEqual(b.joined["code"], "DUPLICATE_NAME")

    async def test_F14_F32_capacity_four(self):
        for name in ("A", "B", "C", "D"):
            self.assertEqual((await self.client(name)).joined["type"], "joined")
        self.assertEqual((await self.client("E")).joined["code"], "ROOM_FULL")

    async def test_F14_invalid_join(self):
        self.assertEqual((await self.client("A", "bad!")).joined["code"], "INVALID_ROOM")
        self.assertFalse(self.server.rooms)

    async def test_F22_F23_presence_join_leave(self):
        a = await self.client()
        await a.get("presence")
        b = await self.client("Bob")
        self.assertEqual(len((await a.get("presence"))["members"]), 2)
        await b.send("leave")
        self.assertEqual(len((await a.get("presence"))["members"]), 1)

    async def test_F15_F71_room_cleanup(self):
        a = await self.client()
        await a.send("leave")
        await a.get("closed")
        self.assertFalse(self.server.rooms)
        self.assertFalse(self.server.peers)

    async def test_F24_resume_replaces_connection(self):
        a = await self.client()
        b = await self.client(resume=a.joined["resume"])
        self.assertNotEqual(a.joined["id"], b.joined["id"])
        self.assertEqual(len(self.server.peers), 1)
        self.assertEqual((await a.get("closed"))["type"], "closed")

    async def test_F24_invalid_resume_cannot_hijack(self):
        await self.client()
        self.assertEqual((await self.client(resume="wrong")).joined["code"], "DUPLICATE_NAME")
        self.assertEqual((await self.client(resume="ع" * 64)).joined["code"], "DUPLICATE_NAME")

    async def test_F51_F53_chat_literal_and_timestamp(self):
        a, b = await self.client(), await self.client("Bob")
        text = '<script>alert("test")</script> سلام'
        await a.send("chat", text=text)
        received = await b.get("chat")
        self.assertEqual(received["text"], text)
        self.assertEqual(received["name"], "Alice")
        self.assertIn("+00:00", received["time"])

    async def test_F52_chat_limit(self):
        a = await self.client()
        await a.send("chat", text="x" * 2001)
        self.assertEqual((await a.get("error"))["code"], "INVALID_CHAT")
        await a.send("chat", text="x" * 2000)
        self.assertEqual(len((await a.get("chat"))["text"]), 2000)

    async def test_F54_large_history_uses_bounded_messages(self):
        a = await self.client()
        # Fill stored history directly to avoid deliberately tripping rate limits.
        peer = self.server.peers[a.joined["id"]]
        for i in range(50):
            self.server.chat(peer, "🙂" * 2000)
        b = await self.client("Bob")
        self.assertEqual(b.joined["type"], "joined")
        for _ in range(50):
            self.assertEqual(len((await b.get("chat"))["text"]), 2000)

    async def test_room_isolation(self):
        a = await self.client()
        b = await self.client("Bob", "other")
        await b.get("presence")
        await a.send("chat", text="private room")
        await b.send("ping")
        self.assertEqual((await b.get())["type"], "pong")

    async def test_F42_state_visibility(self):
        a, b = await self.client(), await self.client("Bob")
        await b.get("presence")
        await a.send("state", mic=True, camera=True)
        member = (await b.get("presence"))["members"][0]
        self.assertTrue(member["mic"])
        self.assertTrue(member["camera"])

    async def test_invalid_state(self):
        a = await self.client()
        await a.send("state", mic="true", camera=True)
        self.assertEqual((await a.get("error"))["code"], "INVALID_STATE")

    async def test_F63_screen_lock_and_release_on_exit(self):
        a, b = await self.client(), await self.client("Bob")
        await a.send("screen_start")
        # Wait until the server has processed the lock before the competing request.
        while (await a.get("presence"))["screen"] != a.joined["id"]:
            pass
        await b.send("screen_start")
        self.assertEqual((await b.get("error"))["code"], "SCREEN_BUSY")
        await a.send("leave")
        self.assertIsNone((await b.get("presence"))["screen"])

    async def test_F62_screen_stop(self):
        a = await self.client()
        await a.get("presence")
        await a.send("screen_start")
        self.assertEqual((await a.get("presence"))["screen"], a.joined["id"])
        await a.send("screen_stop")
        self.assertIsNone((await a.get("presence"))["screen"])

    async def test_F72_heartbeat_removes_silent_peer(self):
        a = await self.client()
        # Reaper runs once per second; allow one sweep after the timeout.
        for _ in range(80):
            if not self.server.peers:
                break
            await asyncio.sleep(.05)
        self.assertFalse(self.server.peers)
        self.assertEqual((await a.get("closed"))["type"], "closed")

    async def test_F72_ping_keeps_peer_alive(self):
        a = await self.client()
        await a.get("presence")
        for _ in range(4):
            await asyncio.sleep(.6)
            await a.send("ping")
            self.assertEqual((await a.get("pong"))["type"], "pong")
        self.assertEqual(len(self.server.peers), 1)

    async def test_F31_four_way_udp_relay(self):
        clients = [await self.client(n) for n in ("A", "B", "C", "D")]
        endpoints = [await self.udp(c) for c in clients]
        for c in clients:
            await c.send("state", mic=True, camera=True)
        await asyncio.sleep(.05)
        for sender, c in enumerate(clients):
            raw = packet(AUDIO, c.joined["id"], c.joined["media_token"], 10, payload=bytes(640))
            endpoints[sender][0].sendto(raw, ("127.0.0.1", self.server.media_port))
            for receiver, (_, proto) in enumerate(endpoints):
                if receiver != sender:
                    result = unpack(await asyncio.wait_for(proto.q.get(), 1))
                    self.assertEqual(result[1], c.joined["id"])
                    self.assertEqual(result[2], "00" * 16)
                    self.assertEqual(result[-1], bytes(640))

    async def test_udp_forged_token_and_mute_rejected(self):
        a, b = await self.client(), await self.client("Bob")
        ta, _ = await self.udp(a)
        _, pb = await self.udp(b)
        addr = ("127.0.0.1", self.server.media_port)
        ta.sendto(packet(AUDIO, a.joined["id"], "00" * 16, payload=bytes(640)), addr)
        ta.sendto(packet(AUDIO, a.joined["id"], a.joined["media_token"], payload=bytes(640)), addr)
        with self.assertRaises(asyncio.TimeoutError):
            await asyncio.wait_for(pb.q.get(), .15)

    async def test_udp_cross_room_isolation(self):
        a, b = await self.client(), await self.client("Bob", "other")
        ta, _ = await self.udp(a)
        _, pb = await self.udp(b)
        await a.send("state", mic=True, camera=False)
        await a.get("presence")
        await asyncio.sleep(.02)
        ta.sendto(packet(AUDIO, a.joined["id"], a.joined["media_token"], payload=bytes(640)),
                  ("127.0.0.1", self.server.media_port))
        with self.assertRaises(asyncio.TimeoutError):
            await asyncio.wait_for(pb.q.get(), .15)

    async def test_degraded_network_total_loss(self):
        a, b = await self.client(), await self.client("Bob")
        ta, _ = await self.udp(a)
        _, pb = await self.udp(b)
        await a.send("state", mic=True, camera=False)
        await asyncio.sleep(.03)
        self.server.loss = 1
        ta.sendto(packet(AUDIO, a.joined["id"], a.joined["media_token"], payload=bytes(640)),
                  ("127.0.0.1", self.server.media_port))
        with self.assertRaises(asyncio.TimeoutError):
            await asyncio.wait_for(pb.q.get(), .15)
        self.assertEqual(self.server.stats["dropped"], 1)
        # TCP control remains usable during complete UDP loss.
        await b.send("chat", text="control still alive")
        self.assertEqual((await b.get("chat"))["text"], "control still alive")

    async def test_degraded_network_delay(self):
        a, b = await self.client(), await self.client("Bob")
        ta, _ = await self.udp(a)
        _, pb = await self.udp(b)
        await a.send("state", mic=True, camera=False)
        await asyncio.sleep(.03)
        self.server.delay = .1
        start = asyncio.get_running_loop().time()
        ta.sendto(packet(AUDIO, a.joined["id"], a.joined["media_token"], payload=bytes(640)),
                  ("127.0.0.1", self.server.media_port))
        await asyncio.wait_for(pb.q.get(), 1)
        self.assertGreaterEqual(asyncio.get_running_loop().time() - start, .09)
        self.assertEqual(self.server.stats["forwarded"], 1)

    async def test_bandwidth_and_pending_queue_bounded(self):
        from pmeet.protocol import Bucket
        self.server.bandwidth = Bucket(.001, 10)
        self.server.forward(bytes(100), ("127.0.0.1", 9999))
        self.assertEqual(self.server.stats["dropped"], 1)
        self.server.bandwidth = None
        self.server.delay = 1
        for _ in range(600):
            self.server.forward(bytes(10), ("127.0.0.1", 9999))
        self.assertEqual(len(self.server.pending), 512)
        self.assertEqual(self.server.stats["dropped"], 89)

    async def test_oversized_control_and_rate_limits(self):
        a = await self.client()
        a.writer.write(b"x" * 17000 + b"\n")
        await a.writer.drain()
        self.assertEqual((await a.get("error"))["code"], "TOO_LARGE")
        b = await self.client("Bob")
        self.server.peers[b.joined["id"]].rate.tokens = 0
        await b.send("ping")
        self.assertEqual((await b.get("error"))["code"], "RATE_LIMIT")
