"""Prepare BASIC source, build comparison/stress images, or run host tests."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def prepare():
    source = (ROOT / "src/sw/assets/snake.bas").read_text(encoding="ascii")
    target = ROOT / "workdir/basic/snake_basic_source.c"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        "/* Generated from src/sw/assets/snake.bas; do not edit. */\n"
        'const char snake_basic_source[] __attribute__((section(".data.basic"))) =\n'
        + "\n".join(json.dumps(line + "\n") for line in source.splitlines())
        + ";\n", encoding="ascii"
    )


def run(command):
    print("+ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, check=True, timeout=300)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "test", "build"])
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()
    if args.dry_run:
        print(json.dumps({"action": args.action, "hardware_access": False,
                          "generated_source": "workdir/basic/snake_basic_source.c",
                          "selectors": ["snake-native", "snake-basic", "basic-stress", "basic-computer"]}))
        return
    prepare()
    if args.action == "build":
        for selector in ("snake-native", "snake-basic", "basic-stress", "basic-computer"):
            command = [sys.executable, "tools/build/frog_builder.py",
                       "-software_image", "-selector", selector]
            if os.name == "nt":
                command += ["-software_toolchain", "wsl"]
            run(command)
    if args.action == "test":
        if os.name == "nt":
            posix = "/mnt/" + ROOT.drive[0].lower() + ROOT.as_posix()[2:]
            run(["wsl.exe", "--cd", posix, "python3",
                 "tools/build/basic_experiment.py", "test"])
        else:
            run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                 "-fsanitize=address,undefined", "-Isrc/sw/include",
                 "tools/build/basic_experiment_test.c",
                 "src/sw/runtime/basic.c", "src/sw/runtime/cooperative.c",
                 "src/sw/runtime/snake_compare_c.c", "src/sw/runtime/snake_food.c",
                 "workdir/basic/snake_basic_source.c",
                 "-o", "workdir/basic/host-test"])
            run(["workdir/basic/host-test"])
            run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                 "-fsanitize=address,undefined", "-Isrc/sw/include",
                 "tools/build/basic_computer_test.c", "src/sw/runtime/basic.c",
                 "src/sw/runtime/basic_computer.c", "-o", "workdir/basic/computer-test"])
            run(["workdir/basic/computer-test"])
            run(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                 "-fsanitize=address,undefined", "-Isrc/sw/include",
                 "tools/build/basic_games_test.c", "src/sw/runtime/basic.c",
                 "src/sw/runtime/basic_computer.c", "-o", "workdir/basic/games-test"])
            run(["workdir/basic/games-test"])


if __name__ == "__main__":
    main()
