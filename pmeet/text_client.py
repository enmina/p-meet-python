"""Phase 1 console client. Commands: /leave, /members, otherwise send chat."""
import argparse
import queue
import threading

from .transport import Session


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--name", required=True)
    parser.add_argument("--room", required=True)
    parser.add_argument("--ca")
    args = parser.parse_args()
    events = queue.Queue(maxsize=256)
    session = Session(args.host, args.port, args.name, args.room, events, ca=args.ca)
    members = []

    def show():
        nonlocal members
        while not session.closed.is_set():
            try:
                msg = events.get(timeout=.5)
            except queue.Empty:
                continue
            kind = msg["type"]
            if kind in ("joined", "presence"):
                members = msg["members"]
                print("\nMembers:", ", ".join(p["name"] for p in members))
            elif kind == "chat":
                print(f"\n[{msg['time']}] {msg['name']}: {msg['text']}")
            elif kind == "error":
                print(f"\n{msg['code']}: {msg['message']}")
            elif kind == "connection":
                print(msg["status"])

    session.start()
    threading.Thread(target=show, daemon=True).start()
    try:
        while not session.closed.is_set():
            text = input("> ")
            if text == "/leave":
                break
            if text == "/members":
                print(", ".join(p["name"] for p in members))
            elif text:
                session.send("chat", text=text)
    except (EOFError, KeyboardInterrupt):
        pass
    finally:
        session.close()


if __name__ == "__main__":
    main()
