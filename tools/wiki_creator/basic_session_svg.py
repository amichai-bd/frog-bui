"""Render recorded 80x30 VGA text snapshots as a self-contained animated SVG."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import xml.etree.ElementTree as ET

SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)


def render(recording: dict, font: bytes) -> str:
    frames = recording.get("frames", [])
    if not frames or len(font) != 4096:
        raise ValueError("Need at least one frame and a complete 4096-byte VGA font")
    for frame in frames:
        if (len(frame["rows"]) != 30 or any(len(row) != 80 for row in frame["rows"])
                or any(type(c) is not int or not 0 <= c <= 255 for row in frame["rows"] for c in row)
                or type(frame["hold_ms"]) is not int or frame["hold_ms"] <= 0):
            raise ValueError("Each frame needs 30 rows of 80 bytes and a positive integer hold_ms")
    total = sum(f["hold_ms"] for f in frames)
    root = ET.Element(f"{{{SVG}}}svg", {"viewBox": "0 0 640 480", "role": "img", "aria-labelledby": "title description"})

    def add(parent, tag, attrs=None, text=None):
        node = ET.SubElement(parent, f"{{{SVG}}}{tag}", attrs or {})
        node.text = text
        return node

    add(root, "title", {"id": "title"}, "FROG BASIC: a recorded edit, save, open and run session")
    add(root, "desc", {"id": "description"}, "Full UART VGA text snapshots rendered with the captured font. Retimed playback, not a live session or camera video. Reduced motion shows the first frame.")
    metadata = {k: recording.get(k) for k in ("captured_utc", "firmware_sha256", "restored", "commands", "note")}
    metadata.update({"duration_ms": total, "font_sha256": hashlib.sha256(font).hexdigest(), "frames": []})
    elapsed = 0
    for frame in frames:
        raw = bytes(c for row in frame["rows"] for c in row)
        metadata["frames"].append({"start_ms": elapsed, "hold_ms": frame["hold_ms"], "chapter": frame["chapter"],
                                   "action": frame["action"], "capture_ms": frame.get("capture_ms"),
                                   "sha256": hashlib.sha256(raw).hexdigest()})
        elapsed += frame["hold_ms"]
    add(root, "metadata", {"id": "recording"}, json.dumps(metadata, ensure_ascii=True))
    add(root, "style", text="svg{background:#000}.poster{display:none} @media(prefers-reduced-motion:reduce){svg:not(.motion-enabled) .motion{display:none} svg:not(.motion-enabled) .poster{display:inline}}")
    add(root, "rect", {"width": "640", "height": "480", "fill": "#000"})
    defs = add(root, "defs")
    codes = sorted({c for f in frames for row in f["rows"] for c in row})
    for code in codes:
        runs = []
        for y, bits in enumerate(font[code*16:code*16+16]):
            x = 0
            while x < 8:
                if bits & (1 << x):
                    end = x + 1
                    while end < 8 and bits & (1 << end):
                        end += 1
                    runs.append(f"M{x} {y}h{end-x}v1h-{end-x}z")
                    x = end
                else:
                    x += 1
        add(defs, "path", {"id": f"glyph-{code}", "d": "".join(runs)})
    rows = {}
    for frame in frames:
        for row in frame["rows"]:
            key = bytes(row)
            if key in rows:
                continue
            row_id = f"row-{len(rows)}"
            rows[key] = row_id
            group = add(defs, "g", {"id": row_id})
            for x, code in enumerate(row):
                if any(font[code*16:code*16+16]):
                    add(group, "use", {"href": f"#glyph-{code}", "x": str(x*8)})
    for i, frame in enumerate(frames):
        group = add(defs, "g", {"id": f"frame-{i}", "fill": "#55ff55"})
        add(group, "title", text=frame["action"])
        readable = "\n".join(bytes(row).decode("cp437").translate({c: 32 for c in range(32)}) for row in frame["rows"])
        add(group, "desc", text=readable)
        for y, row in enumerate(frame["rows"]):
            add(group, "use", {"href": "#"+rows[bytes(row)], "y": str(y*16)})
    layer = add(root, "g", {"class": "motion"})
    for i, frame in enumerate(metadata["frames"]):
        start, end = frame["start_ms"]/total, (frame["start_ms"]+frame["hold_ms"])/total
        points = [(0, "visible" if start == 0 else "hidden")]
        if start > 0:
            points.append((start, "visible"))
        if end < 1:
            points.append((end, "hidden"))
        points.append((1, "hidden"))
        group = add(layer, "use", {"href": f"#frame-{i}", "visibility": "visible" if i == 0 else "hidden"})
        add(group, "animate", {"attributeName": "visibility", "calcMode": "discrete", "dur": f"{total/1000:g}s",
                              "repeatCount": "indefinite", "values": ";".join(v for _, v in points),
                              "keyTimes": ";".join(f"{t:.9f}" for t, _ in points)})
    add(root, "use", {"class": "poster", "href": "#frame-0"})
    ET.indent(root, space="  ")
    return ET.tostring(root, encoding="unicode") + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recording", type=Path, required=True)
    parser.add_argument("--font", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        workspace = Path(__file__).resolve().parents[2] / "workdir"
        output = args.output.resolve()
        if not output.is_relative_to(workspace.resolve()) or output.suffix.lower() != ".svg":
            raise ValueError("Output must be an .svg under this checkout's workdir")
        svg = render(json.loads(args.recording.read_text(encoding="utf-8")), args.font.read_bytes())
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
