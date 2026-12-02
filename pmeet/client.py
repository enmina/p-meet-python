"""Tkinter meeting client. Launch with python -m pmeet.client."""
import argparse
from datetime import datetime
import math
import queue
import time
import tkinter as tk
from tkinter import ttk

from .protocol import SCREEN, new_room
from .transport import Session

BG, PANEL, TILE, LINE = "#10141f", "#191f2e", "#222b3c", "#344057"
TEXT, MUTED, BLUE, GREEN, RED = "#edf2fb", "#a2afc5", "#537bfa", "#51d4aa", "#ed7385"


class App:
    def __init__(self, root, args):
        self.root, self.args = root, args
        root.title("P-Meet | Python meeting room")
        root.geometry("1180x780")
        root.minsize(940, 650)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.events = queue.Queue(maxsize=256)
        self.session = self.media = None
        self.members = {}
        self.tiles = {}
        self.my_id = None
        self.screen_owner = None
        self.online = False
        self.demo = args.demo
        self.last_size = None
        self.last_draw = {}
        self.status = tk.StringVar(value="Ready to connect")
        self.host = tk.StringVar(value=args.host)
        self.port = tk.StringVar(value=str(args.port))
        self.name = tk.StringVar(value="")
        self.room = tk.StringVar(value=args.room or new_room())
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure("TEntry", fieldbackground=TILE, foreground=TEXT, insertcolor=TEXT,
                        borderwidth=0, padding=10)
        style.configure("TCombobox", fieldbackground=TILE, foreground=TEXT, padding=6)
        self.lobby()
        self.timer = root.after(40, self.tick)
        if self.demo:
            self.name.set("You")
            self.room.set("PYTHON24")
            root.after(100, self.demo_room)

    def label(self, parent, text, size=11, color=TEXT, **kw):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
                        font=("Segoe UI", size), **kw)

    def button(self, parent, text, command, color=TILE):
        return tk.Button(parent, text=text, command=command, bg=color, fg=TEXT,
                         activebackground=LINE, activeforeground=TEXT,
                         relief="flat", bd=0, padx=16, pady=10,
                         cursor="hand2", font=("Segoe UI", 10))

    def clear(self):
        for widget in self.root.winfo_children():
            widget.destroy()

    def lobby(self):
        self.clear()
        header = tk.Frame(self.root, bg=BG, padx=36, pady=25)
        header.pack(fill="x")
        self.label(header, "P / MEET", 23).pack(side="left")
        self.label(header, "A meeting. Written in Python.", 11, MUTED).pack(side="right")
        body = tk.Frame(self.root, bg=PANEL, padx=42, pady=30)
        body.pack(expand=True, padx=80, pady=(0, 25), fill="both")
        self.label(body, "Your next conversation starts here.", 23).pack(anchor="w", pady=(0, 8))
        self.label(body, "Join a room or create a new code. Everyone connects through your server.", 11, MUTED).pack(anchor="w", pady=(0, 20))
        fields = tk.Frame(body, bg=PANEL)
        fields.pack(fill="x")
        for row, (title, var) in enumerate((("Server address", self.host), ("TCP port", self.port),
                                          ("Display name", self.name), ("Room code", self.room))):
            self.label(fields, title, 11, MUTED).grid(row=row, column=0, sticky="w", pady=7, padx=(0, 25))
            ttk.Entry(fields, textvariable=var, width=38).grid(row=row, column=1, sticky="ew", pady=7)
        fields.columnconfigure(1, weight=1)
        controls = tk.Frame(body, bg=PANEL)
        controls.pack(fill="x", pady=20)
        self.button(controls, "New code", lambda: self.room.set(new_room())).pack(side="left", padx=(0, 10))
        self.button(controls, "Copy invite", self.copy_invite).pack(side="left")
        self.button(controls, "Join meeting  →", self.join, BLUE).pack(side="right")
        self.label(body, "Microphone and camera start off. Enable them when you are ready.", 11, MUTED).pack(anchor="w", pady=5)
        self.label(body, "Use headphones to avoid echo. A missing device will not interrupt the meeting.", 10, MUTED).pack(anchor="w")
        self.footer = tk.Label(self.root, textvariable=self.status, bg=BG, fg=MUTED, font=("Segoe UI", 10), pady=16)
        self.footer.pack(fill="x")

    def join(self):
        if self.session:
            return
        try:
            from .protocol import display_name, room_code
            name, code = display_name(self.name.get()), room_code(self.room.get())
            port = int(self.port.get())
            if not 1 <= port <= 65535:
                raise ValueError("Port must be between 1 and 65535")
            if not self.host.get().strip():
                raise ValueError("Enter the server address")
            from .media import Media
            # Third-party media imports happen in workers; chat survives device/dependency errors.
            self.media = Media(self.events, self.args.camera, self.args.input_device, self.args.output_device)
            self.session = Session(self.host.get().strip(), port, name, code, self.events,
                                   self.media.receive, self.args.ca)
            self.media.session = self.session
            self.session.start()
            self.media.start()
            self.meeting()
        except (ValueError, OSError) as exc:
            self.status.set(str(exc))

    def meeting(self):
        self.clear()
        self.tiles = {}
        top = tk.Frame(self.root, bg=BG, padx=24, pady=18)
        top.pack(fill="x")
        self.label(top, "P / MEET", 18).pack(side="left", padx=(0, 30))
        self.room_label = self.label(top, f"ROOM  {self.room.get()}", 11, MUTED)
        self.room_label.pack(side="left")
        self.button(top, "Copy invite", self.copy_invite).pack(side="right")
        self.connection_label = self.label(top, "Connecting…", 10, MUTED)
        self.connection_label.pack(side="right", padx=20)
        center = tk.Frame(self.root, bg=BG)
        center.pack(fill="both", expand=True, padx=24)
        right = tk.Frame(center, bg=PANEL, width=290, padx=16, pady=16)
        right.pack(side="right", fill="y", padx=(18, 0))
        right.pack_propagate(False)
        self.label(right, "Room chat", 15).pack(anchor="w")
        self.label(right, "Messages stay in this room", 9, MUTED).pack(anchor="w", pady=(3, 12))
        self.chat = tk.Text(right, bg=PANEL, fg=TEXT, relief="flat", wrap="word", state="disabled",
                            font=("Segoe UI", 10), padx=2, pady=5, width=28, height=1)
        self.chat.pack(fill="both", expand=True)
        self.chat.tag_configure("sender", foreground=GREEN, spacing1=12)
        self.chat.tag_configure("body", spacing3=8)
        compose = tk.Frame(right, bg=PANEL)
        compose.pack(fill="x", pady=(10, 0))
        self.chat_input = ttk.Entry(compose)
        self.chat_input.pack(fill="x", pady=(0, 8))
        self.chat_input.bind("<Return>", lambda e: self.send_chat())
        self.button(compose, "Send message", self.send_chat, BLUE).pack(fill="x")
        self.stage = tk.Frame(center, bg=BG)
        self.stage.pack(side="left", fill="both", expand=True)
        self.stage.grid_propagate(False)
        self.stage.bind("<Configure>", lambda e: self.layout())
        bottom = tk.Frame(self.root, bg=BG, padx=24, pady=18)
        bottom.pack(fill="x")
        self.mic_button = self.button(bottom, "Mic off", self.toggle_mic)
        self.mic_button.pack(side="left", padx=(0, 8))
        self.camera_button = self.button(bottom, "Camera off", self.toggle_camera)
        self.camera_button.pack(side="left", padx=(0, 8))
        self.screen_button = self.button(bottom, "Share screen", self.toggle_screen)
        self.screen_button.pack(side="left", padx=(0, 8))
        self.button(bottom, "Leave", self.leave, "#8d3549").pack(side="right")
        self.status_label = tk.Label(self.root, textvariable=self.status, bg=BG, fg=MUTED,
                                     font=("Segoe UI", 9), anchor="w", padx=24, pady=7)
        self.status_label.pack(fill="x")

    def copy_invite(self):
        text = f"Server: {self.host.get()}:{self.port.get()} | Room: {self.room.get()}"
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.status.set("Invitation copied")

    def send_chat(self):
        text = self.chat_input.get()
        if not text.strip():
            return
        if not self.online:
            self.status.set("Wait for the connection before sending")
            return
        if self.session and self.session.send("chat", text=text):
            self.chat_input.delete(0, "end")
        elif self.demo:
            self.append_chat({"name": "You", "text": text, "time": ""})
            self.chat_input.delete(0, "end")

    def append_chat(self, msg):
        stamp = msg.get("time", "")
        try:
            stamp = datetime.fromisoformat(stamp).astimezone().strftime("%H:%M")
        except ValueError:
            stamp = "now"
        self.chat.configure(state="normal")
        # Text.insert treats every message as literal text, never HTML/code.
        self.chat.insert("end", f"{msg['name']}  ·  {stamp}\n", "sender")
        self.chat.insert("end", msg["text"] + "\n", "body")
        if int(self.chat.index("end-1c").split(".")[0]) > 1200:
            self.chat.delete("1.0", "300.0")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def update_state(self):
        if self.media:
            self.mic_button.configure(text="Mic on" if self.media.mic else "Mic off",
                                      bg=BLUE if self.media.mic else TILE)
            self.camera_button.configure(text="Camera on" if self.media.camera else "Camera off",
                                         bg=BLUE if self.media.camera else TILE)
            if self.online and self.session:
                self.session.send("state", mic=self.media.mic, camera=self.media.camera)

    def toggle_mic(self):
        if self.media:
            self.media.mic = not self.media.mic
            self.update_state()

    def toggle_camera(self):
        if self.media:
            self.media.camera = not self.media.camera
            self.update_state()

    def toggle_screen(self):
        if not self.session or not self.online:
            return
        if self.screen_owner == self.my_id:
            # Stop capture immediately; camera resumes on the next capture iteration.
            self.media.screen = False
            self.session.send("screen_stop")
        else:
            self.session.send("screen_start")

    def presence(self, msg):
        members = {p["id"]: p for p in msg["members"]}
        self.screen_owner = msg.get("screen")
        if self.media:
            self.media.set_members(members)
            self.media.screen = self.screen_owner == self.my_id
        self.screen_button.configure(text="Stop sharing" if self.screen_owner == self.my_id else "Share screen",
                                     bg=BLUE if self.screen_owner == self.my_id else TILE)
        for pid in list(self.tiles):
            if pid not in members:
                self.tiles.pop(pid)["frame"].destroy()
                self.last_draw.pop(pid, None)
        self.members = members
        for pid, member in members.items():
            if pid not in self.tiles:
                frame = tk.Frame(self.stage, bg=TILE, highlightthickness=2, highlightbackground=LINE)
                video = tk.Label(frame, bg=TILE, fg=MUTED, font=("Segoe UI", 30))
                video.pack(fill="both", expand=True)
                caption = self.label(frame, "", 10)
                caption.pack(fill="x", padx=10, pady=10)
                self.tiles[pid] = {"frame": frame, "video": video, "caption": caption, "image": None}
            badge = "Sharing screen" if pid == self.screen_owner else ("Camera on" if member["camera"] else "Camera off")
            name = member["name"] + (" (you)" if pid == self.my_id else "")
            self.tiles[pid]["caption"].configure(text=f"{name}   ·   {'Mic on' if member['mic'] else 'Muted'}   ·   {badge}")
        self.layout()

    def layout(self):
        if not hasattr(self, "stage") or not self.stage.winfo_exists():
            return
        count = len(self.tiles)
        cols = max(1, math.ceil(math.sqrt(count)))
        rows = max(1, math.ceil(count / cols))
        for i in range(32):
            self.stage.columnconfigure(i, weight=1 if i < cols else 0, uniform="tiles" if i < cols else "")
            self.stage.rowconfigure(i, weight=1 if i < rows else 0, uniform="tiles" if i < rows else "")
        for i, tile in enumerate(self.tiles.values()):
            tile["frame"].grid(row=i // cols, column=i % cols, sticky="nsew", padx=5, pady=5)

    def draw_frames(self):
        if not self.tiles:
            return
        from PIL import Image, ImageTk
        now = time.monotonic()
        frames, active = {}, {}
        if self.media:
            with self.media.lock:
                frames, active = self.media.frames.copy(), self.media.active.copy()
        for pid, tile in self.tiles.items():
            member = self.members[pid]
            item = frames.get("self" if pid == self.my_id else pid)
            sharing = pid == self.screen_owner
            visible = item and now - item[0] < 2 and ((sharing and item[1] == SCREEN) or (not sharing and member["camera"] and item[1] != SCREEN))
            speaking = member["mic"] and now - active.get(pid, 0) < .5
            tile["frame"].configure(highlightbackground=GREEN if speaking or sharing else LINE)
            if visible:
                width, height = tile["video"].winfo_width(), tile["video"].winfo_height()
                key = (item[0], width, height)
                if width > 10 and height > 10 and self.last_draw.get(pid) != key:
                    img = item[2].copy()
                    img.thumbnail((max(10, width - 8), max(10, height - 8)), Image.Resampling.LANCZOS)
                    tile["image"] = ImageTk.PhotoImage(img)
                    tile["video"].configure(image=tile["image"], text="")
                    self.last_draw[pid] = key
            else:
                tile["video"].configure(image="", text=member["name"][:1].upper())
                tile["image"] = None
                self.last_draw.pop(pid, None)

    def event(self, msg):
        kind = msg["type"]
        if kind == "connection":
            self.online = False
            self.status.set("Connecting to server…" if msg["status"] == "connecting" else "Connection lost. Reconnecting automatically…")
            self.connection_label.configure(text="Reconnecting…", fg=RED)
            if self.media:
                self.media.screen = False
        elif kind == "joined":
            self.online = True
            self.my_id = msg["id"]
            self.room.set(msg["room"])
            self.room_label.configure(text=f"ROOM  {msg['room']}")
            self.connection_label.configure(text="●  Connected", fg=GREEN)
            self.status.set("All media travels through the Python server · TCP control + UDP media")
            self.chat.configure(state="normal")
            self.chat.delete("1.0", "end")
            self.chat.configure(state="disabled")
            for entry in msg["history"]:
                self.append_chat(entry)
            self.presence(msg)
            self.update_state()
        elif kind == "presence":
            self.presence(msg)
        elif kind == "chat":
            self.append_chat(msg)
        elif kind == "error":
            self.status.set(f"{msg['code']}: {msg['message']}")
            if self.session and self.session.closed.is_set():
                self.leave(preserve_status=True)
        elif kind == "device_error":
            self.status.set(f"{msg['device']}: {msg['message']}")
            if self.session:
                if msg["device"] == "screen":
                    self.session.send("screen_stop")
                self.update_state()

    def tick(self):
        try:
            for _ in range(50):
                try:
                    msg = self.events.get_nowait()
                except queue.Empty:
                    break
                self.event(msg)
            if self.tiles:
                self.draw_frames()
        except Exception as exc:
            self.status.set(f"Display error: {exc}")
        self.timer = self.root.after(40, self.tick)

    def leave(self, preserve_status=False):
        self.online = False
        if self.media:
            self.media.close()
            self.media = None
        if self.session:
            self.session.close()
            self.session = None
        self.tiles, self.members, self.my_id = {}, {}, None
        while True:
            try:
                self.events.get_nowait()
            except queue.Empty:
                break
        if not preserve_status:
            self.status.set("You left the meeting. Capture devices have been released.")
        self.lobby()

    def close(self):
        self.root.after_cancel(self.timer)
        if self.media:
            self.media.close()
        if self.session:
            self.session.close()
        self.root.destroy()

    def demo_room(self):
        self.meeting()
        self.my_id = "demo1"
        self.online = True
        members = [{"id": f"demo{i}", "name": name, "mic": i in (2, 3), "camera": False}
                   for i, name in enumerate(("You", "Sara", "Ali", "Nima"), 1)]
        self.presence({"members": members, "screen": None})
        self.connection_label.configure(text="●  Interface preview", fg=GREEN)
        self.status.set("Preview mode · 4 participants · No camera, microphone or network is active")
        self.append_chat({"name": "Sara", "time": "", "text": "Everyone is here. Shall we start?"})
        self.append_chat({"name": "Ali", "time": "", "text": "Ready! I will share my screen in a moment."})
        self.append_chat({"name": "You", "time": "", "text": "Great. The room code is PYTHON24."})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--room", default="")
    parser.add_argument("--camera", type=int, default=0)
    parser.add_argument("--input-device", type=int)
    parser.add_argument("--output-device", type=int)
    parser.add_argument("--ca", help="CA PEM file for verified TLS control connection")
    parser.add_argument("--demo", action="store_true", help="Four-person UI preview; no devices or network")
    args = parser.parse_args()
    root = tk.Tk()
    App(root, args)
    root.mainloop()


if __name__ == "__main__":
    main()
