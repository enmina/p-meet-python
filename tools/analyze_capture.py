"""Summarize measured packets and observed media frames from a real pcap."""
import argparse
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pmeet.protocol import REGISTER, unpack


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture")
    parser.add_argument("--output", default="captures/analysis.json")
    parser.add_argument("--tshark")
    args = parser.parse_args()
    exe = args.tshark or shutil.which("tshark")
    if not exe and Path(r"C:\Program Files\Wireshark\tshark.exe").exists():
        exe = r"C:\Program Files\Wireshark\tshark.exe"
    if not exe:
        parser.error("Install tshark (included with Wireshark)")
    cmd = [exe, "-r", args.capture, "-T", "fields", "-E", "separator=,", "-E", "quote=d"]
    fields = ["frame.time_epoch", "frame.len", "ip.src", "ip.dst", "tcp.len", "udp.length",
              "udp.srcport", "udp.dstport", "udp.payload", "tcp.analysis.retransmission"]
    for field in fields:
        cmd += ["-e", field]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    rows = list(csv.reader(io.StringIO(result.stdout)))
    times, total_bytes, retransmits = [], 0, 0
    counts = {"tcp": 0, "udp": 0}
    streams = defaultdict(lambda: {"packets": 0, "sequences": set(), "bytes": 0})
    for row in rows:
        if len(row) != len(fields):
            continue
        stamp, length, src, dst, tcp, udp, sport, dport, payload, retry = row
        times.append(float(stamp))
        total_bytes += int(length)
        counts["tcp"] += bool(tcp)
        counts["udp"] += bool(udp)
        retransmits += bool(retry)
        if payload:
            try:
                kind, pid, _, seq, index, count, data = unpack(bytes.fromhex(payload.replace(":", "")))
            except ValueError:
                continue
            if kind == REGISTER:
                continue
            key = f"{src}:{sport}>{dst}:{dport}/participant={pid}/kind={kind}"
            stream = streams[key]
            stream["packets"] += 1
            stream["bytes"] += len(data)
            stream["sequences"].add(seq)
    duration = max(times) - min(times) if times else 0
    serial = {}
    for key, stream in streams.items():
        seqs = sorted(stream.pop("sequences"))
        # A participant uses one global sequence counter for audio/video/screen.
        # Gaps in one kind do NOT prove loss; only report observed frames here.
        stream["distinct_observed_frames"] = len(seqs)
        serial[key] = stream
    report = {"capture": str(Path(args.capture).resolve()), "packets": len(rows),
              "duration_seconds": duration, "bytes": total_bytes,
              "mean_mbps": total_bytes * 8 / duration / 1e6 if duration else 0,
              "transport_packets": counts, "tcp_retransmissions": retransmits,
              "media_streams": serial,
              "note": "Throughput is measured at this capture point; packet gaps alone do not measure end-to-end loss."}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
