"""Snake board acceptance: replaces the current program and RAM session."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools.build.memory_map import load_repo_model
from tools.uart_ctrl.d2xx_transport import D2XXTransport
from tools.uart_ctrl.protocol import Opcode, Request, Response
from tools.uart_ctrl.uart_ctrl import TransportError, TransportTimeoutError, set2_key_action
from tools.uart_ctrl.uart_ctrl import _resolve_manifest_artifact


def require(condition, message="FPGA acceptance check failed"):
    if not condition:
        raise AssertionError(message)


def read_symbols(path):
    result = {}
    for line in path.read_text().splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue
        try:
            result[parts[-1]] = int(parts[0], 16)
        except ValueError:
            continue
    return result


def image_fingerprint(manifest_path):
    raw = manifest_path.read_bytes()
    manifest = json.loads(raw)
    hashes = {"manifest": hashlib.sha256(raw).hexdigest()}
    for region in ("imem", "dmem", "vga_text", "vga_font"):
        path = _resolve_manifest_artifact(manifest_path, manifest["memory_outputs"][region])
        artifact = manifest["artifacts"][region + "_mif"]
        require(path == _resolve_manifest_artifact(manifest_path, artifact["path"]),
                "Loaded MIF differs from declared artifact")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        require(digest == artifact["sha256"], "MIF hash mismatch: " + str(path))
        hashes[region] = digest
    return hashes


class Board:
    def __init__(self, port):
        self.transport = D2XXTransport(port, 1_000_000, 2.0,
                                      error_type=TransportError,
                                      timeout_type=TransportTimeoutError)
        self.sequence = 0

    def request(self, opcode, count=1, **kwargs):
        request = Request(opcode, self.sequence, **kwargs)
        packets = self.transport.exchange(request.encode(), count)
        if len(packets) != count:
            raise RuntimeError("Short UART response")
        values = []
        for packet in packets:
            response = Response.decode(packet, expected_sequence=self.sequence)
            response.ensure_ok()
            values.append(response.data)
        self.sequence = (self.sequence + 1) & 255
        return values

    def read(self, address, words):
        result = []
        for offset in range(0, words, 16):
            count = min(16, words - offset)
            result.extend(self.request(Opcode.BURST_READ, count,
                                       address=address + offset * 4, burst_length=count))
        return result

    def key(self, key):
        for event in set2_key_action(key, "tap"):
            self.request(Opcode.APPLICATION_INPUT,
                         data=sum(v << (i * 8) for i, v in enumerate(event)),
                         byte_enable=(1 << len(event)) - 1)


def test(selector, port):
    output = ROOT / "workdir/basic"
    folder = ROOT / "workdir/build/software_images" / selector
    manifest_path = folder / (selector + ".image.json")
    loaded_hashes = image_fingerprint(manifest_path)
    address = read_symbols(folder / (selector + ".symbols"))["snake_metrics"]
    command = [sys.executable, "tools/uart_ctrl/uart_ctrl.py", "--port", port,
               "--transport", "d2xx", "--json", "load-image", "--image-manifest",
               str(folder / (selector + ".image.json"))]
    loaded = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
    (output / (selector + "-load.json")).write_text(loaded.stdout, encoding="utf-8")
    if loaded.returncode:
        raise RuntimeError(loaded.stderr + loaded.stdout[-3000:])
    vga = load_repo_model(ROOT).region("vga_text").base
    b = Board(port)
    report = {"selector": selector, "port": port, "baud": 1_000_000}
    with b.transport:
        def metrics():
            m = b.read(address, 16)
            require(m[10] == 0, "Interpreter error")
            require(m[9] == 0, "Input queue overflow")
            return m

        def wait(predicate, seconds=8):
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                m = metrics()
                if predicate(m):
                    return m
                time.sleep(0.015)
            raise AssertionError(f"Timeout, metrics={m}")

        def screen(label):
            start = time.perf_counter()
            raw = b"".join(v.to_bytes(4, "little") for v in b.read(vga, 600))
            report[label + "_read_ms"] = round((time.perf_counter() - start) * 1000, 3)
            (output / (selector + "-" + label + ".bin")).write_bytes(raw)
            text = "\n".join(raw[r*80:(r+1)*80].decode("cp437") for r in range(30))
            (output / (selector + "-" + label + ".txt")).write_text(text, encoding="utf-8")
            return raw

        time.sleep(0.4)
        m = wait(lambda m: m[7] == 0)
        require(m[0] == int(selector == "snake-basic"))
        require(b"READY" in screen("ready"))
        b.key("enter")
        wait(lambda m: m[7] == 1)
        b.key("w")
        wait(lambda m: m[15] >= 3)
        report["steady_move_metrics"] = metrics()
        m = wait(lambda m: m[15] >= 5)
        require(m[15] == 5, "Missed turn deadline")
        b.key("a")
        m = wait(lambda m: m[15] >= 9)
        require(m[15] == 9 and m[6] == 1, "Failed first food")
        b.key("p")
        paused = wait(lambda m: m[7] == 2)
        raw = screen("food-paused")
        require(raw[(5+4)*80+8+18] == 178, "Incorrect head cell")
        require(raw[(14+4)*80+31+18] == 4, "Incorrect next food")
        require(b"PAUSED" in raw and b"SCORE 1" in raw)
        time.sleep(0.65)
        still = metrics()
        require(still[15] == paused[15] and still[1] > paused[1], "Pause/fairness failed")
        report["paused_metrics"] = still
        # Resume straight into the left wall; the CPU keeps running throughout.
        b.key("p")
        wait(lambda m: m[7] == 3)
        require(b"GAME OVER" in screen("wall"))
        b.key("q")
        wait(lambda m: m[7] == 4)
        require(b"STOPPED" in screen("quit"))
        b.key("r")
        wait(lambda m: m[7] == 0 and m[6] == 0 and m[15] == 0)
        require(b"READY" in screen("restart"))
        report["final_metrics"] = metrics()
    report["status"] = "PASS"
    require(image_fingerprint(manifest_path) == loaded_hashes, "Image inputs changed during acceptance")
    report["loaded_mif_sha256"] = loaded_hashes
    (output / (selector + "-board.json")).write_text(json.dumps(report, indent=2), encoding="ascii")
    print(json.dumps(report), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="Connected FPGA UART port; loading resets its RAM session")
    parser.add_argument("--selector", choices=["snake-native", "snake-basic", "both"], default="both")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    selectors = ["snake-native", "snake-basic"] if args.selector == "both" else [args.selector]
    if args.dry_run:
        print(json.dumps({"port": args.port, "load_and_test": selectors,
                          "sequence": "load, start, up 5, left 4, pause, wall, quit, restart"}))
        return
    output = ROOT / "workdir/basic"
    output.mkdir(parents=True, exist_ok=True)
    pair_path = output / "paired-acceptance.json"
    pair_path.unlink(missing_ok=True)
    for selector in selectors:
        (output / (selector + "-board.json")).unlink(missing_ok=True)
    for selector in selectors:
        test(selector, args.port)
    if len(selectors) == 2:
        boards = [(ROOT / "workdir/basic" / (s + "-food-paused.bin")).read_bytes()[4*80:25*80]
                  for s in selectors]
        require(boards[0] == boards[1], "C/BASIC rendered boards differ")
        hashes = {}
        for selector in selectors:
            folder = ROOT / "workdir/build/software_images" / selector
            report = json.loads((output / (selector + "-board.json")).read_text())
            require(image_fingerprint(folder / (selector + ".image.json")) == report["loaded_mif_sha256"],
                    "Image inputs changed before paired evidence was finalized")
            paths = [output / (selector + "-board.json"),
                     output / (selector + "-food-paused.bin"),
                     folder / (selector + ".imem.bin"),
                     folder / (selector + ".dmem.bin"),
                     folder / (selector + ".vga_text.bin"),
                     folder / (selector + ".vga_font.bin"),
                     folder / (selector + ".image.json")]
            hashes[selector] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
            require(image_fingerprint(folder / (selector + ".image.json")) == report["loaded_mif_sha256"],
                    "Image inputs changed while paired evidence was hashed")
        pair_path.write_text(json.dumps({"status": "PASS", "sha256": hashes}, indent=2), encoding="ascii")
        print("PASS: complete C/BASIC board regions identical after food")


if __name__ == "__main__":
    main()
