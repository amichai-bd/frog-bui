"""Snake board acceptance: replaces the current program and RAM session."""
import argparse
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
    command = [sys.executable, "tools/uart_ctrl/uart_ctrl.py", "--port", port,
               "--transport", "d2xx", "--json", "load-image", "--image-manifest",
               str(folder / (selector + ".image.json"))]
    loaded = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=120)
    (output / (selector + "-load.json")).write_text(loaded.stdout, encoding="utf-8")
    if loaded.returncode:
        raise RuntimeError(loaded.stderr + loaded.stdout[-3000:])
    symbols = (folder / (selector + ".symbols")).read_text().splitlines()
    address = next(int(s.split()[0], 16) for s in symbols if s.split()[-1] == "snake_metrics")
    vga = load_repo_model(ROOT).region("vga_text").base
    b = Board(port)
    report = {"selector": selector, "port": port, "baud": 1_000_000}
    with b.transport:
        def metrics():
            m = b.read(address, 16)
            assert m[10] == 0, "Interpreter error"
            assert m[9] == 0, "Input queue overflow"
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
        assert m[0] == int(selector == "snake-basic")
        assert b"READY" in screen("ready")
        b.key("enter")
        wait(lambda m: m[7] == 1)
        b.key("w")
        wait(lambda m: m[15] >= 3)
        report["steady_move_metrics"] = metrics()
        m = wait(lambda m: m[15] >= 5)
        assert m[15] == 5, "Missed turn deadline"
        b.key("a")
        m = wait(lambda m: m[15] >= 9)
        assert m[15] == 9 and m[6] == 1, "Failed first food"
        b.key("p")
        paused = wait(lambda m: m[7] == 2)
        raw = screen("food-paused")
        assert raw[(5+4)*80+8+18] == 178, "Incorrect head cell"
        assert raw[(14+4)*80+31+18] == 4, "Incorrect next food"
        assert b"PAUSED" in raw and b"SCORE 1" in raw
        time.sleep(0.65)
        still = metrics()
        assert still[15] == paused[15] and still[1] > paused[1], "Pause/fairness failed"
        report["paused_metrics"] = still
        # Resume straight into the left wall; the CPU keeps running throughout.
        b.key("p")
        wait(lambda m: m[7] == 3)
        assert b"GAME OVER" in screen("wall")
        b.key("q")
        wait(lambda m: m[7] == 4)
        assert b"STOPPED" in screen("quit")
        b.key("r")
        wait(lambda m: m[7] == 0 and m[6] == 0 and m[15] == 0)
        assert b"READY" in screen("restart")
        report["final_metrics"] = metrics()
    report["status"] = "PASS"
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
    for selector in selectors:
        test(selector, args.port)
    if len(selectors) == 2:
        boards = [(ROOT / "workdir/basic" / (s + "-food-paused.bin")).read_bytes()[4*80:25*80]
                  for s in selectors]
        assert boards[0] == boards[1], "C/BASIC rendered boards differ"
        print("PASS: complete C/BASIC board regions identical after food")


if __name__ == "__main__":
    main()
