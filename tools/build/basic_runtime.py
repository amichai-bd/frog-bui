"""Build and execute the freestanding BASIC runtime's host sanitizer tests."""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["test"])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if os.name == "nt":
        posix = "/mnt/" + ROOT.drive[0].lower() + ROOT.as_posix()[2:]
        commands = [["wsl.exe", "--cd", posix, "python3", "tools/build/basic_runtime.py", "test"]]
    else:
        commands = [["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
                     "-fsanitize=address,undefined", "-Isrc/sw/include",
                     "tools/build/basic_runtime_test.c", "src/sw/runtime/basic.c",
                     "src/sw/runtime/cooperative.c", "-o", "workdir/basic/runtime-test"],
                    ["workdir/basic/runtime-test"]]
    if args.dry_run:
        print(json.dumps({"commands": commands, "hardware_access": False}, indent=2))
        return
    (ROOT / "workdir/basic").mkdir(parents=True, exist_ok=True)
    for command in commands:
        print("+ " + " ".join(command), flush=True)
        subprocess.run(command, cwd=ROOT, check=True, timeout=120)


if __name__ == "__main__":
    main()
