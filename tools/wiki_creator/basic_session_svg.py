"""Render recorded 80x30 VGA text snapshots as a self-contained animated SVG."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)


def render(recording: dict) -> str:
    if not isinstance(recording, dict):
        raise ValueError("Recording must be a JSON object")
    frames = recording.get("frames", [])
    if not frames:
        raise ValueError("Need at least one frame")
    for frame in frames:
        if (len(frame["rows"]) != 30 or any(len(row) != 80 for row in frame["rows"])
                or any(type(c) is not int or not 32 <= c <= 126 for row in frame["rows"] for c in row)
                or type(frame["hold_ms"]) is not int or frame["hold_ms"] <= 0):
            raise ValueError("Each frame needs 30 rows of 80 printable ASCII bytes and a positive integer hold_ms")
    total = sum(f["hold_ms"] for f in frames)
    root = ET.Element(f"{{{SVG}}}svg", {"viewBox": "0 0 640 480", "role": "img", "aria-labelledby": "title description"})

    def add(parent, tag, attrs=None, text=None):
        node = ET.SubElement(parent, f"{{{SVG}}}{tag}", attrs or {})
        node.text = text
        return node

    add(root, "title", {"id": "title"}, "FROG BASIC: a recorded edit, save, open and run session")
    add(root, "desc", {"id": "description"}, "Full UART VGA text snapshots rendered as editable ASCII text in a browser monospace font. Character-accurate, not pixel-identical to the FPGA font. Retimed playback, not a live session or camera video. Reduced motion shows the first frame.")
    metadata = {k: recording.get(k) for k in ("captured_utc", "firmware_sha256", "restored", "commands", "note")}
    metadata.update({"duration_ms": total, "frames": []})
    elapsed = 0
    for frame in frames:
        raw = bytes(c for row in frame["rows"] for c in row)
        metadata["frames"].append({"start_ms": elapsed, "hold_ms": frame["hold_ms"], "chapter": frame["chapter"],
                                   "action": frame["action"], "capture_ms": frame.get("capture_ms"),
                                   "sha256": hashlib.sha256(raw).hexdigest()})
        elapsed += frame["hold_ms"]
    add(root, "metadata", {"id": "recording"}, json.dumps(metadata, ensure_ascii=True, indent=2))
    add(root, "style", text="svg{background:#000}.poster{display:none} @media(prefers-reduced-motion:reduce){svg:not(.motion-enabled) .motion{display:none} svg:not(.motion-enabled) .poster{display:inline}}")
    add(root, "rect", {"width": "640", "height": "480", "fill": "#000"})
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
    for y in range(30):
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
