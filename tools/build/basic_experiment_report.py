"""Generate local presentation evidence from completed board acceptance results."""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "workdir/basic"
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.dry_run:
        print(json.dumps({"output": "workdir/basic/evidence.js", "hardware_access": False}))
        return
    evidence = {}
    for selector in ("snake-native", "snake-basic"):
        report = json.loads((OUT / (selector + "-board.json")).read_text())
        assert report["status"] == "PASS"
        folder = ROOT / "workdir/build/software_images" / selector
        sections = {}
        for line in (folder / (selector + ".size")).read_text().splitlines():
            columns = line.split()
            if len(columns) == 3 and columns[0].startswith("."):
                sections[columns[0]] = int(columns[1])
        report["sections"] = sections
        report["screen"] = list((OUT / (selector + "-food-paused.bin")).read_bytes())
        report["font"] = list((folder / (selector + ".vga_font.bin")).read_bytes())
        evidence[selector] = report
    (OUT / "evidence.js").write_text("window.snakeEvidence = " + json.dumps(evidence) + ";\n", encoding="ascii")
    print("Generated workdir/basic/evidence.js from real board readback and build reports")


if __name__ == "__main__":
    main()
