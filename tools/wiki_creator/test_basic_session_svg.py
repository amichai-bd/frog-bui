import json
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

from tools.wiki_creator.basic_session_svg import SVG, render, transcript_recording


class BasicSessionSvgTests(unittest.TestCase):
    def test_transcript_pagination_and_execution_modes(self):
        transcript = {"title": "CLI", "steps": [{"label": "Inspect", "mode": "live",
            "command": "read <address>", "output": "\n".join(f"line {i}" for i in range(70)), "exit_code": 0}]}
        recording = transcript_recording(transcript)
        self.assertGreater(len(recording["frames"]), 2)
        self.assertTrue(all(len(f["rows"]) == 36 and all(len(r) == 96 for r in f["rows"])
                            for f in recording["frames"]))
        svg = render(transcript)
        self.assertIn("line 69", svg)
        self.assertIn("[LIVE] Inspect", svg)
        self.assertIn("[exit 0]", svg)
        self.assertIn("read &lt;address&gt;", svg)
        for mode in ("fake", None):
            transcript["steps"][0]["mode"] = mode
            with self.assertRaises(ValueError):
                render(transcript)
        for steps in ("wrong", [None], [{"output": None}], [],
                      [{"mode": "host", "label": "test", "command": "test", "output": "ok"}]):
            with self.assertRaises(ValueError):
                render({"steps": steps})

    def test_all_cli_replay_frames_and_links(self):
        base = Path(__file__).resolve().parents[2] / "wiki/presentations"
        ns = {"s": SVG}
        paths = list((base / "assets").glob("frog-cli-*.svg"))
        self.assertEqual(len(paths), 7)
        self.assertLess(sum(p.stat().st_size for p in paths), 220000)
        paths.append(base / 'assets/frog-basic-edit.svg')
        for path in paths:
            root = ET.parse(path).getroot()
            metadata = json.loads(root.find("s:metadata", ns).text)
            self.assertTrue(metadata["source_revision"])
            self.assertTrue(metadata["commands"])
            text = {e.get("id"): e.text for e in root.findall("s:defs/s:text", ns)}
            self.assertTrue(text)
            for tag in ("path", "image", "script"):
                self.assertEqual(root.findall(f".//s:{tag}", ns), [])
            for frame in metadata["frames"]:
                clock = (frame["start_ms"] + frame["hold_ms"]/2) / metadata["duration_ms"]
                rows = [" "*metadata["columns"] for _ in range(metadata["height"])]
                occupied = set()
                for use in root.findall("s:g[@class='motion']/s:use", ns):
                    visibility = use.get("visibility")
                    animation = use.find("s:animate", ns)
                    if animation is not None:
                        for t, state in zip(animation.get("keyTimes").split(";"), animation.get("values").split(";")):
                            if float(t) <= clock:
                                visibility = state
                    if visibility == "visible":
                        y = int(use.get("y"))//16
                        self.assertNotIn(y, occupied)
                        occupied.add(y)
                        rows[y] = text[use.get("href")[1:]].ljust(metadata["columns"])
                self.assertEqual(hashlib.sha256("".join(rows).encode()).hexdigest(), frame["sha256"])
            linked = [p for p in base.glob("*.html") if path.name in p.read_text(encoding="utf-8")]
            expected_decks = {
                "frog-cli-connect.svg": {"system-overview"},
                "frog-cli-memory.svg": {"chip-design"},
                "frog-cli-screen.svg": {"vga-architecture"},
                "frog-cli-load.svg": {"cpu-software-stack", "system-overview"},
                "frog-cli-keyboard.svg": {"stdio-hardware-software-architecture", "system-overview"},
                "frog-cli-validation.svg": {"devops-engineering-infrastructure", "system-overview"},
                "frog-cli-run-inspect.svg": {"devops-engineering-infrastructure"},
                "frog-basic-edit.svg": {"snake-execution-models"},
            }
            self.assertEqual({p.name for p in linked},
                             {f"frog-{name}.html" for name in expected_decks[path.name]})
            for deck in linked:
                source = deck.read_text(encoding="utf-8")
                self.assertTrue('data-replay-open=' in source or 'data-deep-dive="recorded-session"' in source)
                player = 'frog-system-overview.js' if deck.name == 'frog-system-overview.html' else 'frog-svg-replay.js'
                self.assertIn(f'src="assets/{player}"', source)
                self.assertIn('href="assets/frog-svg-replay.css"', source)

    def test_text_rows_and_discrete_loop(self):
        first = [[32] * 80 for _ in range(30)]
        second = [row[:] for row in first]
        second[0][0] = 65
        frames = [{"rows": rows, "hold_ms": 1000, "chapter": "Run", "action": '<PRINT "A">'}
                  for rows in (first, second)]
        result = render({"frames": frames})
        self.assertEqual(result, render({"frames": frames}))
        root = ET.fromstring(result)
        ns = {"s": SVG}
        self.assertEqual(root.find("s:defs/s:text", ns).text, "A")
        self.assertEqual(len(root.findall(".//s:animate", ns)), 1)
        for animation in root.findall(".//s:animate", ns):
            times = [float(t) for t in animation.get("keyTimes").split(";")]
            self.assertEqual(times, sorted(set(times)))
            self.assertEqual(animation.get("repeatCount"), "indefinite")
        metadata = json.loads(root.find("s:metadata", ns).text)
        self.assertEqual(metadata["duration_ms"], 2000)
        self.assertEqual(metadata["frames"][1]["start_ms"], 1000)
        self.assertIn("&lt;PRINT", result)
        self.assertIn("prefers-reduced-motion", result)
        self.assertNotIn("<script", result)

    def test_invalid_geometry_ascii_and_duration(self):
        for rows, duration in (([[32]*80], 1), ([[32]*80 for _ in range(30)], 0),
                               ([[256]*80 for _ in range(30)], 1), ([[0]*80 for _ in range(30)], 1)):
            with self.assertRaises(ValueError):
                render({"frames": [{"rows": rows, "hold_ms": duration}]})
        for recording in ({"frames": []}, [], None):
            with self.assertRaises(ValueError):
                render(recording)

    def test_spaces_escaping_and_unchanged_rows(self):
        rows = [[32]*80 for _ in range(30)]
        rows[0][:7] = b'  <A&> '
        frame = {"rows": rows, "hold_ms": 1000, "chapter": "Edit", "action": "type"}
        root = ET.fromstring(render({"frames": [frame, frame]}))
        ns = {"s": SVG}
        self.assertEqual(root.find("s:defs/s:text", ns).text, "  <A&>")
        self.assertEqual(len(root.findall(".//s:text", ns)), 1)
        self.assertEqual(len(root.findall(".//s:animate", ns)), 0)

    def test_malformed_root_returns_json_failure(self):
        root = Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            recording = Path(directory) / "recording.json"
            recording.write_text("null", encoding="utf-8")
            result = subprocess.run([sys.executable, str(root / "tools/wiki_creator/basic_session_svg.py"),
                                     "--recording", str(recording), "--output", str(root / "workdir/invalid.svg"),
                                     "--dry-run", "--json"], capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertEqual(json.loads(result.stdout)["status"], "FAIL")
        self.assertEqual(result.stderr, "")

    def test_curated_recording_and_deck_integration(self):
        root_path = Path(__file__).resolve().parents[2]
        path = root_path / "wiki/presentations/assets/frog-basic-session.svg"
        root = ET.fromstring(path.read_text(encoding="utf-8"))
        ns = {"s": SVG}
        metadata = json.loads(root.find("s:metadata", ns).text)
        self.assertEqual(len(metadata["frames"]), 101)
        self.assertEqual(len(metadata["commands"]), 19)
        self.assertTrue(metadata["restored"])
        self.assertEqual(metadata["duration_ms"], 67850)
        self.assertIn("EDIT 10", metadata["commands"])
        self.assertIn("OPEN TOUR", metadata["commands"])
        self.assertEqual(metadata["commands"].count("RUN"), 2)
        ids = [e.get("id") for e in root.iter() if e.get("id")]
        self.assertEqual(len(ids), len(set(ids)))
        for use in root.findall(".//s:use", ns):
            self.assertIn(use.get("href")[1:], ids)
        self.assertLess(path.stat().st_size, 110000)
        for tag in ("path", "image", "script"):
            self.assertEqual(root.findall(f".//s:{tag}", ns), [])
        text = {e.get("id"): e.text for e in root.findall("s:defs/s:text", ns)}
        for frame in metadata["frames"]:
            clock = (frame["start_ms"] + frame["hold_ms"]/2) / metadata["duration_ms"]
            rows = [" "*80 for _ in range(30)]
            occupied = set()
            for use in root.findall("s:g[@class='motion']/s:use", ns):
                visibility = use.get("visibility")
                animation = use.find("s:animate", ns)
                if animation is not None:
                    for t, state in zip(animation.get("keyTimes").split(";"), animation.get("values").split(";")):
                        if float(t) <= clock:
                            visibility = state
                if visibility == "visible":
                    y = int(use.get("y"))//16
                    self.assertNotIn(y, occupied)
                    occupied.add(y)
                    rows[y] = text[use.get("href")[1:]].ljust(80)
            self.assertEqual(hashlib.sha256("".join(rows).encode("ascii")).hexdigest(), frame["sha256"])
        for filename in ("frog-basic-computer.html",):
            source = (root_path / "wiki/presentations" / filename).read_text(encoding="utf-8")
            self.assertIn('data-deep-dive="recorded-session"', source)
            self.assertIn('src="assets/frog-basic-session.svg"', source)
            self.assertIn('src="assets/frog-svg-replay.js"', source)

    def test_replays_belong_to_their_teaching_slides(self):
        base = Path(__file__).resolve().parents[2] / "wiki/presentations"
        placements = {"system-overview": [17, 21, 23, 31, 33, 44], "chip-design": [7],
                      "cpu-software-stack": [10], "stdio-hardware-software-architecture": [10],
                      "vga-architecture": [4], "devops-engineering-infrastructure": [5, 13],
                      "snake-execution-models": [2], "basic-computer": [9]}
        for deck, expected in placements.items():
            source = (base / f"frog-{deck}.html").read_text(encoding="utf-8")
            slides = re.split(r'<section class="slide[" ]', source)[1:]
            actual = []
            for i, slide in enumerate(slides, 1):
                slide = slide.split('</main>')[0]
                if 'data-replay-open=' in slide or 'data-deep-dive="recorded-session"' in slide:
                    actual.append(i)
            self.assertEqual(actual, expected, deck)
        svg = (base / 'assets/frog-cli-run-inspect.svg').read_text(encoding='utf-8')
        self.assertIn('0x48454c4f', svg)
        self.assertIn('Hello Ada!', svg)
        self.assertIn('Stale Snake', svg)
        self.assertIn('CP437', svg)

    def test_evidence_sequences_keep_save_and_repeated_observations(self):
        assets = Path(__file__).resolve().parents[2] / 'wiki/presentations/assets'
        def metadata(name):
            return json.loads(ET.parse(assets / name).getroot().find(f'{{{SVG}}}metadata').text)
        basic = metadata('frog-basic-edit.svg')
        self.assertEqual(len(basic['frames']), 42)
        source = (assets.parent / 'frog-snake-execution-models.html').read_text(encoding='utf-8')
        fallback_max = re.search(r'data-replay-seek min="0" max="([\d.]+)"', source)
        self.assertEqual(float(fallback_max[1]) * 1000, basic['duration_ms'])
        self.assertIn(f'data-replay-time>0 / {(basic["duration_ms"] + 999) // 1000} s', source)
        saves = [f for f in basic['frames'] if f['chapter'] == 'Save']
        self.assertEqual([f['action'] for f in saves], ['Typing: SAVE', 'SAVE'])
        self.assertEqual([f['capture_ms'] for f in saves], [17336, 17533])
        chapters = [f['chapter'] for f in basic['frames']]
        self.assertLess(chapters.index('Protect'), chapters.index('Save'))
        self.assertLess(chapters.index('Save'), chapters.index('Reopen'))
        commands = metadata('frog-cli-run-inspect.svg')['commands']
        self.assertEqual(len(commands), 8)
        self.assertIn('--screen-only', commands[3])
        self.assertIn('read 0x10000000', commands[4])
        self.assertIn('input-key', commands[5])
        self.assertEqual(commands[3], commands[6])
        self.assertEqual(commands[4], commands[7])


if __name__ == "__main__":
    unittest.main()
