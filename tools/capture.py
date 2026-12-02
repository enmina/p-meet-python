"""Capture real network traffic through an installed dumpcap (Wireshark)."""
import argparse
from pathlib import Path
import shutil
import subprocess


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="List available interfaces")
    parser.add_argument("--interface", help="Interface number from --list")
    parser.add_argument("--seconds", type=int, default=60)
    parser.add_argument("--output", default="captures/session.pcapng")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--media-port", type=int, default=8766)
    parser.add_argument("--dumpcap", help="Explicit path to dumpcap executable")
    args = parser.parse_args()
    exe = args.dumpcap or shutil.which("dumpcap")
    if not exe:
        candidate = Path(r"C:\Program Files\Wireshark\dumpcap.exe")
        if candidate.exists():
            exe = str(candidate)
    if not exe:
        parser.error("Install Wireshark/dumpcap and its capture driver first. No capture was created.")
    if args.list:
        raise SystemExit(subprocess.call([exe, "-D"]))
    if not args.interface or args.seconds <= 0:
        parser.error("Use --list, then supply --interface and a positive --seconds")
    output = Path(args.output)
    if output.exists():
        parser.error("Output already exists. Choose a new filename to preserve the earlier capture.")
    output.parent.mkdir(parents=True, exist_ok=True)
    cmd = [exe, "-i", args.interface, "-f", f"tcp port {args.port} or udp port {args.media_port}",
           "-a", f"duration:{args.seconds}", "-F", "pcapng", "-w", str(output)]
    raise SystemExit(subprocess.call(cmd))


if __name__ == "__main__":
    main()
