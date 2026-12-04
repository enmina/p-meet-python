"""Tk widget regressions. No camera, microphone, speaker or network is opened."""
from types import SimpleNamespace
import tkinter as tk
import unittest

from pmeet.client import App


class UITests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        args = SimpleNamespace(host="127.0.0.1", port=8765, room="TEST", demo=False,
                               camera=0, input_device=None, output_device=None, ca=None)
        self.app = App(self.root, args)

    def tearDown(self):
        self.app.close()

    def test_F34_grid_does_not_reserve_inactive_rows(self):
        self.app.demo_room()
        self.assertEqual(len(self.app.tiles), 4)
        self.assertFalse(self.app.stage.grid_rowconfigure(2)["uniform"])
        self.assertEqual(self.app.stage.grid_columnconfigure(2)["weight"], 0)

    def test_F23_removes_tile(self):
        self.app.demo_room()
        members = list(self.app.members.values())[:3]
        self.app.presence({"members": members, "screen": None})
        self.assertEqual(len(self.app.tiles), 3)

    def test_F53_chat_is_literal(self):
        self.app.demo_room()
        self.app.append_chat({"name": "A", "text": "<script>alert(1)</script>", "time": ""})
        self.assertIn("<script>alert(1)</script>", self.app.chat.get("1.0", "end"))

    def test_F12_invite_copy(self):
        self.app.copy_invite()
        self.assertIn("Room: TEST", self.root.clipboard_get())

    def test_F14_bad_input_stays_in_lobby(self):
        self.app.name.set("")
        self.app.join()
        self.assertIsNone(self.app.session)
        self.assertIn("Name", self.app.status.get())

    def test_F71_leave_resets_members(self):
        self.app.demo_room()
        self.app.leave()
        self.assertFalse(self.app.members)
        self.assertFalse(self.app.tiles)
        self.assertIn("released", self.app.status.get())
