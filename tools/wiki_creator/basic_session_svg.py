"""Render recorded ASCII screens or terminal transcripts as animated SVG text."""
from __future__ import annotations

import argparse
import hashlib
import json
import textwrap
from pathlib import Path
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)


def transcript_recording(transcript: dict) -> dict:
    """Paginate captured output; reveal lines with teaching holds, not fake timings."""
    if (not isinstance(transcript, dict) or not isinstance(transcript.get("steps"), list)
            or not transcript["steps"]):
        raise ValueError("Transcript needs a nonempty steps array")
    columns, height = 96, 36
    frames = []
    for step in transcript["steps"]:
        if (not isinstance(step, dict)
                or any(not isinstance(step.get(key), str) for key in ("mode", "label", "command", "output"))):
            raise ValueError("Each transcript step needs string mode, label, command and output")
        mode = step["mode"]
        if mode not in ("live", "dry-run", "host") or type(step.get("exit_code")) is not int:
            raise ValueError("Each step needs live/dry-run/host mode and integer exit_code")
        lines = [f"[{mode.upper()}] {step['label']}", "", "$ " + step["command"], ""]
        lines += step["output"].splitlines()
        lines += ["", f"[exit {step['exit_code']}]"]
        wrapped = []
        for line in lines:
            if any(not 32 <= ord(c) <= 126 for c in line):
                raise ValueError("Transcript must contain printable ASCII lines")
            wrapped.extend(textwrap.wrap(line, columns, replace_whitespace=False,
                                         drop_whitespace=False) or [""])
        pages = [wrapped[i:i+height-2] for i in range(0, len(wrapped), height-2)]
        for page_index, page in enumerate(pages):
            # Keep each page visible long enough to read; do not claim terminal timing.
            for visible in sorted(set([min(4, len(page)), len(page)])):
                screen = [f"FROG CLI / {page_index+1} of {len(pages)} / RETIMED CAPTURE", ""] + page[:visible]
                rows = [list(line.ljust(columns).encode("ascii")) for line in screen]
                rows += [[32]*columns for _ in range(height-len(rows))]
                frames.append({"rows": rows, "hold_ms": 1500 if visible < len(page) else 4500,
                               "chapter": mode.upper(), "action": step["label"],
                               "capture_ms": step.get("elapsed_ms")})
    return {**transcript, "columns": columns, "height": height, "frames": frames,
            "commands": [s["command"] for s in transcript["steps"]],
            "description": "Captured CLI output in editable ASCII. Commands and results are paginated and retimed, not a real-time terminal video. Each command identifies live, dry-run or host execution. Reduced motion shows the first frame."}


def render(recording: dict) -> str:
    if not isinstance(recording, dict):
        raise ValueError("Recording must be a JSON object")
    if "steps" in recording:
        recording = transcript_recording(recording)
    columns, height = recording.get("columns", 80), recording.get("height", 30)
    if (type(columns) is not int or type(height) is not int
            or not 1 <= columns <= 160 or not 1 <= height <= 60):
        raise ValueError("Screen dimensions must be integers: columns 1..160, height 1..60")
    frames = recording.get("frames", [])
    if not frames:
        raise ValueError("Need at least one frame")
    for frame in frames:
        if (len(frame["rows"]) != height or any(len(row) != columns for row in frame["rows"])
                or any(type(c) is not int or not 32 <= c <= 126 for row in frame["rows"] for c in row)
                or type(frame["hold_ms"]) is not int or frame["hold_ms"] <= 0):
            raise ValueError("Each frame needs the declared geometry of printable ASCII bytes and a positive integer hold_ms")
    total = sum(f["hold_ms"] for f in frames)
    root = ET.Element(f"{{{SVG}}}svg", {"viewBox": f"0 0 {columns*8} {height*16}", "role": "img", "aria-labelledby": "title description"})

    def add(parent, tag, attrs=None, text=None):
        node = ET.SubElement(parent, f"{{{SVG}}}{tag}", attrs or {})
        node.text = text
        return node

    add(root, "title", {"id": "title"}, recording.get("title", "FROG BASIC: a recorded edit, save, open and run session"))
    add(root, "desc", {"id": "description"}, recording.get("description", "Full UART VGA text snapshots rendered as editable ASCII text in a browser monospace font. Character-accurate, not pixel-identical to the FPGA font. Retimed playback, not a live session or camera video. Reduced motion shows the first frame."))
    metadata = {k: recording.get(k) for k in ("captured_utc", "firmware_sha256", "restored", "commands", "note", "source_revision")}
    metadata.update({"columns": columns, "height": height, "duration_ms": total, "frames": []})
    elapsed = 0
    for frame in frames:
        raw = bytes(c for row in frame["rows"] for c in row)
        metadata["frames"].append({"start_ms": elapsed, "hold_ms": frame["hold_ms"], "chapter": frame["chapter"],
                                   "action": frame["action"], "capture_ms": frame.get("capture_ms"),
                                   "sha256": hashlib.sha256(raw).hexdigest()})
        elapsed += frame["hold_ms"]
    add(root, "metadata", {"id": "recording"}, json.dumps(metadata, ensure_ascii=True, indent=2))
    add(root, "style", text="svg{background:#000}.poster{display:none} @media(prefers-reduced-motion:reduce){svg:not(.motion-enabled) .motion{display:none} svg:not(.motion-enabled) .poster{display:inline}}")
    add(root, "rect", {"width": str(columns*8), "height": str(height*16), "fill": "#000"})
    defs = add(root, "defs")
    rows = {}
    for frame in frames:
        for row in frame["rows"]:
            key = bytes(row).decode("ascii").rstrip(" ")
            if not key or key in rows:
                continue
            row_id = f"row-{len(rows)}"
            rows[key] = row_id
            add(defs, "text", {"id": row_id, "y": "13", "font-family": "monospace",
                               "font-size": "14", "textLength": str(len(key)*8),
                               "lengthAdjust": "spacingAndGlyphs", "{http://www.w3.org/XML/1998/namespace}space": "preserve"}, key)
    layer = add(root, "g", {"class": "motion", "fill": "#55ff55"})
    poster = add(root, "g", {"class": "poster", "fill": "#55ff55"})
    # Each row value has one instance per screen position, with only visibility changes.
    for y in range(height):
        sequence = [bytes(f["rows"][y]).decode("ascii").rstrip(" ") for f in frames]
        if sequence[0]:
            add(poster, "use", {"href": "#"+rows[sequence[0]], "y": str(y*16)})
        for key in dict.fromkeys(sequence):
            if not key:
                continue
            points = []
            for frame, value in zip(metadata["frames"], sequence):
                state = "visible" if value == key else "hidden"
                if not points or state != points[-1][1]:
                    points.append((frame["start_ms"]/total, state))
            group = add(layer, "use", {"href": "#"+rows[key], "y": str(y*16), "visibility": points[0][1]})
            if len(points) > 1:
                points.append((1, points[0][1]))
                add(group, "animate", {"attributeName": "visibility", "calcMode": "discrete", "dur": f"{total/1000:g}s",
                                      "repeatCount": "indefinite", "values": ";".join(v for _, v in points),
                                      "keyTimes": ";".join(f"{t:.9f}" for t, _ in points)})
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode") + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recording", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        workspace = Path(__file__).resolve().parents[2] / "workdir"
        output = args.output.resolve()
        if not output.is_relative_to(workspace.resolve()) or output.suffix.lower() != ".svg":
            raise ValueError("Output must be an .svg under this checkout's workdir")
        svg = render(json.loads(args.recording.read_text(encoding="utf-8")))
        if not args.dry_run:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(svg, encoding="utf-8")
        result = {"status": "PLANNED" if args.dry_run else "PASS", "output": str(output), "bytes": len(svg.encode("utf-8"))}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result = {"status": "FAIL", "error": str(exc)}
    print(json.dumps(result) if args.json else "\n".join(f"{k}: {v}" for k,v in result.items()))
    return int(result["status"] == "FAIL")


if __name__ == "__main__":
    raise SystemExit(main())
