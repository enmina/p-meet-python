"""Four real client sessions and actual codecs on loopback; no physical devices."""
import asyncio
import importlib.util
import io
import queue
import unittest

from pmeet.media import Media
from pmeet.protocol import AUDIO, VIDEO, SCREEN
from pmeet.server import Server
from pmeet.transport import Session


@unittest.skipUnless(importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"), "Install media dependencies")
class EndToEndTests(unittest.IsolatedAsyncioTestCase):
    async def until(self, condition, timeout=5):
        end = asyncio.get_running_loop().time() + timeout
        while not condition():
            if asyncio.get_running_loop().time() > end:
                self.fail("Timed out waiting for end-to-end media")
            await asyncio.sleep(.02)

    async def test_F31_F32_F61_four_python_sessions(self):
        from PIL import Image
        import numpy as np
        server = await Server("127.0.0.1", 0, 0).start()
        events = [queue.Queue(maxsize=256) for _ in range(4)]
        media = [Media(e) for e in events]
        sessions = [Session("127.0.0.1", server.port, name, "E2E", e, m.receive)
                    for name, e, m in zip(("A", "B", "C", "D"), events, media)]
        try:
            for session in sessions:
                session.start()
            await self.until(lambda: all(s.credentials for s in sessions))
            ids = [s.credentials[0] for s in sessions]
            for m in media:
                m.set_members(ids)
            for s in sessions:
                s.send("state", mic=True, camera=True)
            await self.until(lambda: len(server.peers) == 4 and all(p.mic and p.camera and p.udp for p in server.peers.values()))
            buf = io.BytesIO()
            Image.new("RGB", (640, 360), "#537bfa").save(buf, "JPEG")
            audio = np.full(320, 1000, dtype="<i2").tobytes()
            for s in sessions:
                s.send_media(VIDEO, buf.getvalue())
                s.send_media(AUDIO, audio)
            await self.until(lambda: all(len(m.frames) == 3 and len(m.audio) == 3 for m in media))
            for index, m in enumerate(media):
                self.assertNotIn(ids[index], m.frames)
                self.assertEqual(next(iter(m.frames.values()))[2].size, (640, 360))
                self.assertTrue(all(int(q[0][0]) == 1000 for q in m.audio.values()))
            sessions[0].send("screen_start")
            await self.until(lambda: server.rooms["E2E"].screen == ids[0])
            sessions[0].send_media(SCREEN, buf.getvalue())
            await self.until(lambda: all(m.frames[ids[0]][1] == SCREEN for m in media[1:]))
            sessions[0].send("screen_stop")
            await self.until(lambda: server.rooms["E2E"].screen is None)
            sessions[0].send_media(VIDEO, buf.getvalue())
            await self.until(lambda: all(m.frames[ids[0]][1] == VIDEO for m in media[1:]))
        finally:
            await asyncio.gather(*(asyncio.to_thread(s.close) for s in sessions))
            await server.close()
