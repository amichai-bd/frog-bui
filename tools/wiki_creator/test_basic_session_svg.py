import json
import unittest
from pathlib import Path
import xml.etree.ElementTree as ET

from tools.wiki_creator.basic_session_svg import SVG, render


class BasicSessionSvgTests(unittest.TestCase):
    def test_vector_frames_and_discrete_loop(self):
        first = [[32] * 80 for _ in range(30)]
        second = [row[:] for row in first]
        second[0][0] = 65
        frames = [{"rows": rows, "hold_ms": 1000, "chapter": "Run", "action": '<PRINT "A">'}
                  for rows in (first, second)]
        font = bytearray(4096)
        font[65*16] = 3
        result = render({"frames": frames}, bytes(font))
        self.assertEqual(result, render({"frames": frames}, bytes(font)))
        root = ET.fromstring(result)
        ns = {"s": SVG}
        self.assertEqual(root.find("s:defs/s:path[@id='glyph-65']", ns).get("d"), "M0 0h2v1h-2z")
        self.assertEqual(len(root.findall(".//s:animate", ns)), 2)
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

    def test_invalid_geometry_font_and_duration(self):
        for rows, duration in (([[32]*80], 1), ([[32]*80 for _ in range(30)], 0),
                               ([[256]*80 for _ in range(30)], 1)):
            with self.assertRaises(ValueError):
                render({"frames": [{"rows": rows, "hold_ms": duration}]}, bytes(4096))
        with self.assertRaises(ValueError):
            render({"frames": []}, b"")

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
        for filename in ("frog-basic-computer.html", "frog-snake-execution-models.html"):
            source = (root_path / "wiki/presentations" / filename).read_text(encoding="utf-8")
            self.assertIn('data-deep-dive="recorded-session"', source)
            self.assertIn('src="assets/frog-basic-session.svg"', source)
            self.assertIn('src="assets/frog-svg-replay.js"', source)


if __name__ == "__main__":
    unittest.main()
