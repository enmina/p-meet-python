import asyncio
import queue
import unittest

from pmeet.server import Server
from pmeet.transport import Session


class ReconnectTests(unittest.IsolatedAsyncioTestCase):
    async def event(self, events, kind, timeout=8):
        end = asyncio.get_running_loop().time() + timeout
        while asyncio.get_running_loop().time() < end:
            try:
                msg = events.get_nowait()
                if msg["type"] == kind:
                    return msg
            except queue.Empty:
                pass
            await asyncio.sleep(.02)
        self.fail(f"Timed out waiting for {kind}")

    async def test_F73_client_recovers_without_duplicate(self):
        server = await Server("127.0.0.1", 0, 0).start()
        events = queue.Queue(maxsize=256)
        client = Session("127.0.0.1", server.port, "Alice", "REJOIN", events)
        client.start()
        try:
            first = await self.event(events, "joined")
            server.peers[first["id"]].writer.close()
            second = await self.event(events, "joined")
            self.assertNotEqual(first["id"], second["id"])
            self.assertEqual(second["room"], "REJOIN")
            self.assertEqual(len(server.peers), 1)
            client.send("chat", text="after reconnect")
            self.assertEqual((await self.event(events, "chat"))["text"], "after reconnect")
        finally:
            await asyncio.to_thread(client.close)
            await server.close()

    async def test_F73_server_restart_recovers(self):
        server = await Server("127.0.0.1", 0, 0).start()
        port = server.port
        events = queue.Queue(maxsize=256)
        client = Session("127.0.0.1", port, "Alice", "RESTART", events)
        client.start()
        try:
            await self.event(events, "joined")
            await server.close()
            await asyncio.sleep(.3)
            server = await Server("127.0.0.1", port, 0).start()
            self.assertEqual((await self.event(events, "joined"))["room"], "RESTART")
        finally:
            await asyncio.to_thread(client.close)
            await server.close()
