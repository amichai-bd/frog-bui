"""Command-line control surface for the FROG UART/debug protocol."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.build import memory_map

try:  # Support both ``python file.py`` and package imports in unit tests.
    from .protocol import (
        MAX_BURST_WORDS,
        OPCODE_NAMES,
        PACKET_BYTES,
        Opcode,
        ProtocolError,
        Request,
        Response,
    )
except ImportError:  # pragma: no cover - exercised by CLI subprocess checks.
    from protocol import (  # type: ignore
        MAX_BURST_WORDS,
        OPCODE_NAMES,
        PACKET_BYTES,
        Opcode,
        ProtocolError,
        Request,
        Response,
    )


SCHEMA = "frog.uart_cli.v1"
DEFAULT_BAUD = 115200
DEFAULT_TIMEOUT_SECONDS = 1.0
DEFAULT_MEMORY_MAP = REPO_ROOT / "cfg" / "memory_map.yaml"


class UARTCLIError(Exception):
    kind = "operational-error"
    remediation = "Review the command inputs and retry explicitly."


class ImageError(UARTCLIError):
    kind = "image-error"
    remediation = (
        "Build the software image with frog-build, or pass valid explicit "
        "IMEM/DMEM MIF files and cfg/memory_map.yaml."
    )


class TransportError(UARTCLIError):
    kind = "serial-error"
    remediation = "Check --port, install tools/uart_ctrl/requirements.txt, and verify device access."


class TransportTimeoutError(TransportError):
    kind = "timeout"
    remediation = "Check --timeout and the target baud/clock settings, then retry explicitly."


class FrogArgumentParser(argparse.ArgumentParser):
    json_errors = False

    def error(self, message: str) -> None:
        if self.json_errors:
            print(
                json.dumps(
                    {
                        "schema": SCHEMA,
                        "ok": False,
                        "error": {
                            "kind": "usage-error",
                            "message": message,
                            "remediation": "Run frog-uart-ctrl --help and correct the command arguments.",
                        },
                    },
                    sort_keys=True,
                ),
                file=sys.stderr,
            )
        else:
            self.print_usage(sys.stderr)
            print(f"frog-uart-ctrl: error: {message}", file=sys.stderr)
        raise SystemExit(2)


def parse_integer(text: str) -> int:
    try:
        value = int(text, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not an integer") from exc
    if not 0 <= value <= 0xFFFFFFFF:
        raise argparse.ArgumentTypeError("integer must be in the range 0..0xffffffff")
    return value


def parse_byte_enable(text: str) -> int:
    value = parse_integer(text)
    if value not in {0x1, 0x2, 0x4, 0x8, 0x3, 0xC, 0xF}:
        raise argparse.ArgumentTypeError(
            "byte enable must be one byte lane, 0x3, 0xc, or 0xf"
        )
    return value


def positive_integer(text: str) -> int:
    try:
        value = int(text, 10)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not a decimal integer") from exc
    if value <= 0:
        raise argparse.ArgumentTypeError("value must be greater than zero")
    return value


def positive_float(text: str) -> float:
    try:
        value = float(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"{text!r} is not a number") from exc
    if not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("value must be a finite number greater than zero")
    return value


def build_parser(json_errors: bool = False) -> FrogArgumentParser:
    FrogArgumentParser.json_errors = json_errors
    parser = FrogArgumentParser(
        prog="frog-uart-ctrl",
        description=(
            "Inspect or change an already-running FROG system over the "
            "UART/debug transport. load-image replaces CPU-visible memory at "
            "runtime; it does not run Quartus, create a SOF, or use JTAG."
        ),
        allow_abbrev=False,
    )
    parser.add_argument(
        "--port",
        help="serial port for live commands, for example COM4 or /dev/ttyUSB0 (required unless --dry-run)",
    )
    parser.add_argument(
        "--baud", type=positive_integer, default=DEFAULT_BAUD,
        help=f"serial baud rate (default: {DEFAULT_BAUD})",
    )
    parser.add_argument(
        "--timeout",
        type=positive_float,
        default=DEFAULT_TIMEOUT_SECONDS,
        help=f"response timeout in seconds (default: {DEFAULT_TIMEOUT_SECONDS})",
    )
    parser.add_argument("--json", "-json", action="store_true", help="emit one JSON result envelope")
    parser.add_argument(
        "--dry-run",
        "-dry-run",
        "-dry_run",
        dest="dry_run",
        action="store_true",
        help="validate and print exact packets without importing or opening serial hardware",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("ping", help="read the target implementation ID")

    read_parser = subparsers.add_parser("read", help="read one 32-bit word")
    read_parser.add_argument("address", type=parse_integer)
    read_parser.add_argument("--byte-enable", type=parse_byte_enable, default=0xF)

    write_parser = subparsers.add_parser("write", help="write one 32-bit word")
    write_parser.add_argument("address", type=parse_integer)
    write_parser.add_argument("data", type=parse_integer)
    write_parser.add_argument("--byte-enable", type=parse_byte_enable, default=0xF)

    burst_read_parser = subparsers.add_parser("burst-read", help="read 1..16 ascending words")
    burst_read_parser.add_argument("address", type=parse_integer)
    burst_read_parser.add_argument("words", type=positive_integer)
    burst_read_parser.add_argument("--byte-enable", type=parse_byte_enable, default=0xF)

    burst_write_parser = subparsers.add_parser(
        "burst-write", help="write 1..16 ascending words with per-beat acknowledgements"
    )
    burst_write_parser.add_argument("address", type=parse_integer)
    burst_write_parser.add_argument("data", nargs="+", type=parse_integer)
    burst_write_parser.add_argument("--byte-enable", type=parse_byte_enable, default=0xF)

    subparsers.add_parser("halt", help="halt the CPU and wait for acknowledgement")
    subparsers.add_parser("reset-pc", help="reset the halted CPU PC to its fixed reset vector")
    subparsers.add_parser("resume", help="remove the CPU halt request")
    subparsers.add_parser(
        "terminal",
        help="bridge stdin/stdout to raw application UART bytes (set DE10-Lite SW9=1)",
        description=(
            "Bridge stdin and stdout to the CPU-visible raw UART terminal. "
            "Set DE10-Lite SW9=1 while the serial line is idle. This command "
            "does not packetize bytes, halt the CPU, or access target memory."
        ),
    )

    load_parser = subparsers.add_parser(
        "load-image",
        help=(
            "replace the running CPU software over UART; no Quartus compile, "
            "SOF creation, JTAG, or FPGA programming"
        ),
        description=(
            "Halt the already-running CPU, write initialized image words over "
            "UART/debug, reset the PC, and resume. This changes CPU-visible "
            "memory immediately. It does not change FPGA configuration logic, "
            "create a SOF, run Quartus, or program through JTAG."
        ),
        epilog=(
            "Recommended input: --image-manifest from frog-build "
            "-software_image. Put global flags such as --port, --dry-run, and "
            "--json before load-image."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    load_parser.add_argument(
        "--image-manifest",
        type=Path,
        help=(
            "recommended builder-generated frog.generated_software_image.v1 "
            "JSON manifest; cannot be combined with --imem/--dmem"
        ),
    )
    load_parser.add_argument(
        "--imem", type=Path,
        help="advanced fallback: explicit initialized IMEM MIF",
    )
    load_parser.add_argument(
        "--dmem", type=Path,
        help="advanced fallback: explicit initialized DMEM MIF",
    )
    load_parser.add_argument(
        "--cfg",
        type=Path,
        default=DEFAULT_MEMORY_MAP,
        help=(
            "memory-map YAML used only with explicit --imem/--dmem inputs "
            "(default: cfg/memory_map.yaml)"
        ),
    )
    return parser


@dataclass(frozen=True)
class PlannedExchange:
    request: Request
    response_count: int = 1

    def to_dict(self) -> dict:
        result = self.request.to_dict()
        result["expected_responses"] = self.response_count
        return result


class Planner:
    def __init__(self) -> None:
        self.sequence = 0
        self.exchanges: list[PlannedExchange] = []

    def add(
        self,
        opcode: Opcode,
        *,
        address: int = 0,
        data: int = 0,
        byte_enable: int = 0xF,
        burst_length: int = 1,
        response_count: int = 1,
    ) -> None:
        request = Request(
            opcode=opcode,
            sequence=self.sequence,
            address=address,
            data=data,
            byte_enable=byte_enable,
            burst_length=burst_length,
        )
        request.encode()  # Validate before any serial transport is created.
        if response_count <= 0:
            raise ValueError("expected response count must be greater than zero")
        self.exchanges.append(PlannedExchange(request, response_count))
        self.sequence = (self.sequence + 1) & 0xFF


def _validate_word_address(address: int) -> None:
    if address & 0x3:
        raise ValueError(f"address 0x{address:08x} must be 32-bit word aligned")


def _validate_address_span(address: int, words: int) -> None:
    _validate_word_address(address)
    final_address = address + (words - 1) * 4
    if final_address > 0xFFFFFFFF:
        raise ValueError("word sequence exceeds the 32-bit address space")


_MIF_ENTRY = re.compile(r"^([0-9a-f]+)\s*:\s*([0-9a-f]+)\s*;$", re.IGNORECASE)
_MIF_RANGE = re.compile(
    r"^\[([0-9a-f]+)\.\.([0-9a-f]+)\]\s*:\s*([0-9a-f]+)\s*;$",
    re.IGNORECASE,
)


def parse_mif(path: Path) -> list[tuple[int, int]]:
    """Return explicit ``(byte_offset, word)`` entries from a 32-bit HEX MIF.

    Builder-generated trailing zero range fills are intentionally not sent: the
    UART image contract owns linked text and initialized data, not bulk clearing
    of the complete memory depth.
    """

    if not path.is_file():
        raise ImageError(f"MIF file does not exist: {path}")
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError) as exc:
        raise ImageError(f"cannot read MIF file {path}: {exc}") from exc
    normalized = [line.split("--", 1)[0].strip() for line in lines]
    normalized = [line for line in normalized if line]
    headers = {line.upper().replace(" ", "") for line in normalized}
    for expected in ("WIDTH=32;", "ADDRESS_RADIX=HEX;", "DATA_RADIX=HEX;"):
        if expected not in headers:
            raise ImageError(f"{path} must declare {expected}")
    depth_line = next((line for line in normalized if line.upper().startswith("DEPTH=")), None)
    if depth_line is None:
        raise ImageError(f"{path} must declare DEPTH")
    try:
        depth = int(depth_line.split("=", 1)[1].rstrip(";"), 10)
    except ValueError as exc:
        raise ImageError(f"{path} has an invalid decimal DEPTH") from exc
    if depth <= 0:
        raise ImageError(f"{path} DEPTH must be greater than zero")
    in_content = False
    saw_end = False
    words: dict[int, int] = {}
    for line in normalized:
        upper = line.upper()
        if upper == "CONTENT BEGIN":
            in_content = True
            continue
        if not in_content:
            continue
        if upper == "END;":
            saw_end = True
            break
        entry_match = _MIF_ENTRY.fullmatch(line)
        if entry_match:
            word_index = int(entry_match.group(1), 16)
            word = int(entry_match.group(2), 16)
            if word_index >= depth:
                raise ImageError(f"{path} entry 0x{word_index:x} exceeds DEPTH={depth}")
            if word > 0xFFFFFFFF:
                raise ImageError(f"{path} entry 0x{word_index:x} exceeds WIDTH=32")
            if word_index in words:
                raise ImageError(f"{path} repeats address 0x{word_index:x}")
            words[word_index] = word
            continue
        range_match = _MIF_RANGE.fullmatch(line)
        if range_match:
            range_start = int(range_match.group(1), 16)
            range_end = int(range_match.group(2), 16)
            fill = int(range_match.group(3), 16)
            if range_start > range_end or range_end >= depth:
                raise ImageError(f"{path} contains a range outside DEPTH={depth}: {line}")
            if fill > 0xFFFFFFFF:
                raise ImageError(f"{path} range fill exceeds WIDTH=32")
            if fill != 0:
                raise ImageError(
                    f"{path} contains a nonzero range fill; expand it into explicit words"
                )
            continue
        raise ImageError(f"{path} contains unsupported MIF content: {line}")
    if not in_content or not saw_end:
        raise ImageError(f"{path} must contain CONTENT BEGIN and END;")
    return [(word_index * 4, words[word_index]) for word_index in sorted(words)]


def load_memory_regions(path: Path) -> dict[str, dict[str, int]]:
    if not path.is_file():
        raise ImageError(f"memory-map config does not exist: {path}")
    try:
        model = memory_map.load_model(
            path, schema_path=REPO_ROOT / memory_map.SCHEMA_RELATIVE
        )
    except memory_map.MemoryMapError as exc:
        raise ImageError(
            f"memory-map contract failure at {exc.yaml_key}: {exc.message}"
        ) from exc
    return model.metadata(["imem", "dmem"])

def _validate_region(region: object, name: str, source: str) -> dict[str, int]:
    if not isinstance(region, dict):
        raise ImageError(f"{source} has an invalid {name} memory region")
    values: dict[str, int] = {}
    for field in ("base", "size"):
        value = region.get(field)
        if isinstance(value, bool) or not isinstance(value, int):
            raise ImageError(f"{source} {name} {field} must be an integer")
        values[field] = value
    base = values["base"]
    size = values["size"]
    if not 0 <= base <= 0xFFFFFFFF:
        raise ImageError(f"{source} {name} base must fit in 32 unsigned bits")
    if not 0 < size <= 0x100000000:
        raise ImageError(f"{source} {name} size must be between 1 and 0x100000000 bytes")
    if base & 0x3 or size & 0x3:
        raise ImageError(f"{source} {name} base and size must be 32-bit word aligned")
    if base + size > 0x100000000:
        raise ImageError(f"{source} {name} region exceeds the 32-bit address space")
    return values


def _resolve_manifest_artifact(manifest_path: Path, value: object) -> Path:
    if not isinstance(value, str) or not value:
        raise ImageError(f"manifest {manifest_path} has an invalid memory output path")
    declared = Path(value)
    if declared.is_absolute():
        candidates = [declared]
    else:
        candidates = [REPO_ROOT / declared, manifest_path.parent / declared, manifest_path.parent / declared.name]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    raise ImageError(
        f"manifest memory output does not exist: {value}; checked "
        + ", ".join(str(candidate) for candidate in candidates)
    )


def _region_words(path: Path, region: dict[str, int], name: str) -> list[tuple[int, int]]:
    result: list[tuple[int, int]] = []
    for offset, word in parse_mif(path):
        if offset + 4 > region["size"]:
            raise ImageError(
                f"{name} MIF entry offset 0x{offset:x} exceeds region size 0x{region['size']:x}"
            )
        result.append((region["base"] + offset, word))
    return result


def load_image_words(args: argparse.Namespace) -> tuple[list[tuple[int, int]], list[str]]:
    if args.image_manifest and (args.imem or args.dmem):
        raise ValueError("--image-manifest cannot be combined with --imem or --dmem")
    if not args.image_manifest and not args.imem and not args.dmem:
        raise ValueError("load-image requires --image-manifest or at least one of --imem/--dmem")
    words: list[tuple[int, int]] = []
    sources: list[str] = []
    if args.image_manifest:
        manifest_path = args.image_manifest
        if not manifest_path.is_file():
            raise ImageError(f"image manifest does not exist: {manifest_path}")
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise ImageError(f"cannot read image manifest {manifest_path}: {exc}") from exc
        if not isinstance(manifest, dict):
            raise ImageError(f"manifest {manifest_path} must contain a JSON object")
        if manifest.get("schema") != "frog.generated_software_image.v1":
            raise ImageError(
                f"manifest {manifest_path} schema must be frog.generated_software_image.v1"
            )
        if manifest.get("status") != "success":
            raise ImageError(f"manifest {manifest_path} does not record status=success")
        regions = manifest.get("memory_regions")
        outputs = manifest.get("memory_outputs")
        if not isinstance(regions, dict) or not isinstance(outputs, dict):
            raise ImageError(f"manifest {manifest_path} is missing memory_regions/memory_outputs")
        for name in ("imem", "dmem", "vga_text", "vga_font"):
            if name not in outputs:
                continue
            region = _validate_region(regions.get(name), name, f"manifest {manifest_path}")
            path = _resolve_manifest_artifact(manifest_path, outputs[name])
            words.extend(_region_words(path, region, name))
            sources.append(str(path))
        try:
            model = memory_map.load_repo_model(REPO_ROOT)
            memory_map.validate_generated_manifest(
                manifest, model, source=f"manifest {manifest_path}"
            )
        except memory_map.MemoryMapError as exc:
            raise ImageError(
                f"memory-map contract failure at {exc.yaml_key}: {exc.message}"
            ) from exc
    else:
        regions = load_memory_regions(args.cfg)
        for name, path in (("imem", args.imem), ("dmem", args.dmem)):
            if path is None:
                continue
            words.extend(_region_words(path, regions[name], name))
            sources.append(str(path))
    if not words:
        raise ImageError("selected image inputs contain no explicit initialized words")
    addresses = [address for address, _ in words]
    if len(addresses) != len(set(addresses)):
        raise ImageError("image inputs resolve to duplicate absolute addresses")
    return words, sources


def _add_packet_sequence(
    planner: Planner,
    opcode: Opcode,
    address: int,
    values: Iterable[int],
    byte_enable: int,
) -> None:
    value_list = list(values)
    _validate_address_span(address, len(value_list))
    for index, data in enumerate(value_list):
        remaining_in_chunk = min(MAX_BURST_WORDS - (index % MAX_BURST_WORDS), len(value_list) - index)
        planner.add(
            opcode,
            address=address + index * 4,
            data=data,
            byte_enable=byte_enable,
            burst_length=remaining_in_chunk,
        )


def build_plan(args: argparse.Namespace) -> tuple[list[PlannedExchange], list[str]]:
    planner = Planner()
    diagnostics: list[str] = []
    command = args.command
    if command == "ping":
        planner.add(Opcode.PING)
    elif command == "read":
        _validate_word_address(args.address)
        planner.add(Opcode.READ, address=args.address, byte_enable=args.byte_enable)
    elif command == "write":
        _validate_word_address(args.address)
        planner.add(
            Opcode.WRITE,
            address=args.address,
            data=args.data,
            byte_enable=args.byte_enable,
        )
    elif command == "burst-read":
        if args.words > MAX_BURST_WORDS:
            raise ValueError(f"burst-read words must be between 1 and {MAX_BURST_WORDS}")
        _validate_address_span(args.address, args.words)
        planner.add(
            Opcode.BURST_READ,
            address=args.address,
            byte_enable=args.byte_enable,
            burst_length=args.words,
            response_count=args.words,
        )
    elif command == "burst-write":
        if len(args.data) > MAX_BURST_WORDS:
            raise ValueError(f"burst-write accepts at most {MAX_BURST_WORDS} data words")
        _add_packet_sequence(
            planner,
            Opcode.BURST_WRITE,
            args.address,
            args.data,
            args.byte_enable,
        )
    elif command == "halt":
        planner.add(Opcode.HALT)
    elif command == "reset-pc":
        planner.add(Opcode.RESET_PC)
    elif command == "resume":
        planner.add(Opcode.RESUME)
    elif command == "load-image":
        words, sources = load_image_words(args)
        planner.add(Opcode.HALT)
        for index, (address, data) in enumerate(words):
            _validate_word_address(address)
            remaining_in_chunk = min(MAX_BURST_WORDS - (index % MAX_BURST_WORDS), len(words) - index)
            planner.add(
                Opcode.LOAD_IMAGE,
                address=address,
                data=data,
                byte_enable=0xF,
                burst_length=remaining_in_chunk,
            )
        planner.add(Opcode.RESET_PC)
        planner.add(Opcode.RESUME)
        diagnostics.append(
            f"load-image planned {len(words)} explicit words from {len(sources)} MIF file(s)"
        )
        diagnostics.extend(f"image source: {source}" for source in sources)
    elif command == "terminal":
        diagnostics.append(
            "raw terminal mode selected: set DE10-Lite SW9=1; no debug packets, "
            "CPU halt, or host memory writes are generated"
        )
    else:  # Defensive: argparse requires a known subcommand.
        raise ValueError(f"unsupported command: {command}")
    return planner.exchanges, diagnostics


class SerialTransport:
    """Small pyserial adapter; import and device open happen only in live mode."""

    def __init__(self, port: str, baud: int, timeout: float) -> None:
        try:
            import serial  # type: ignore
        except ImportError as exc:
            raise TransportError(
                "pyserial is not installed; run python -m pip install -r "
                "tools/uart_ctrl/requirements.txt"
            ) from exc
        try:
            self._serial = serial.Serial(port=port, baudrate=baud, timeout=timeout)
        except Exception as exc:  # pyserial exposes platform-specific subclasses.
            raise TransportError(f"cannot open serial port {port}: {exc}") from exc
        self.port = port
        self.timeout = timeout

    def __enter__(self) -> "SerialTransport":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the shared serial backend.

        The explicit method lets interactive frontends retain one validated
        connection across commands while preserving the CLI context-manager
        behavior.
        """

        self._serial.close()

    def _read_exact(self, size: int) -> bytes:
        received = bytearray()
        deadline = time.monotonic() + self.timeout
        while len(received) < size:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TransportTimeoutError(
                    f"timed out on {self.port} after receiving {len(received)}/{size} response bytes"
                )
            self._serial.timeout = remaining
            try:
                chunk = self._serial.read(size - len(received))
            except Exception as exc:
                raise TransportError(f"serial read failed on {self.port}: {exc}") from exc
            if not chunk:
                raise TransportTimeoutError(
                    f"timed out on {self.port} after receiving {len(received)}/{size} response bytes"
                )
            received.extend(chunk)
        return bytes(received)

    def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
        try:
            written = self._serial.write(packet)
            self._serial.flush()
        except Exception as exc:
            raise TransportError(f"serial write failed on {self.port}: {exc}") from exc
        if written != len(packet):
            raise TransportError(
                f"serial write on {self.port} accepted {written}/{len(packet)} packet bytes"
            )
        responses: list[bytes] = []
        for _ in range(response_count):
            response_packet = self._read_exact(PACKET_BYTES)
            responses.append(response_packet)
            try:
                Response.decode(response_packet, expected_sequence=packet[3]).ensure_ok()
            except ProtocolError:
                # Return the first malformed or non-OK response immediately so
                # the caller reports its real cause instead of waiting for
                # burst responses that the target intentionally will not send.
                break
        return responses


TransportFactory = Callable[[str, int, float], object]


class SerialTerminal:
    """Raw pyserial adapter used only by the application-terminal command."""

    def __init__(self, port: str, baud: int, timeout: float) -> None:
        try:
            import serial  # type: ignore
        except ImportError as exc:
            raise TransportError(
                "pyserial is not installed; run python -m pip install -r "
                "tools/uart_ctrl/requirements.txt"
            ) from exc
        try:
            self._serial = serial.Serial(
                port=port,
                baudrate=baud,
                timeout=min(timeout, 0.1),
                write_timeout=timeout,
            )
        except Exception as exc:
            raise TransportError(f"cannot open serial port {port}: {exc}") from exc
        self.port = port

    def __enter__(self) -> "SerialTerminal":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the raw application-terminal serial backend."""

        self._serial.close()

    def read(self, size: int) -> bytes:
        try:
            return bytes(self._serial.read(size))
        except Exception as exc:
            raise TransportError(f"terminal read failed on {self.port}: {exc}") from exc

    def write(self, data: bytes) -> None:
        try:
            written = self._serial.write(data)
            self._serial.flush()
        except Exception as exc:
            raise TransportError(f"terminal write failed on {self.port}: {exc}") from exc
        if written != len(data):
            raise TransportError(
                f"terminal write on {self.port} accepted {written}/{len(data)} bytes"
            )


TerminalFactory = Callable[[str, int, float], object]


def run_terminal_session(
    args: argparse.Namespace,
    terminal_factory: TerminalFactory,
) -> tuple[int, int]:
    """Copy raw bytes in both directions until stdin closes or Ctrl+C."""

    stdin = getattr(sys.stdin, "buffer", sys.stdin)
    stdout = getattr(sys.stdout, "buffer", sys.stdout)
    stop = threading.Event()
    read_errors: list[Exception] = []
    received = 0
    sent = 0

    with terminal_factory(args.port, args.baud, args.timeout) as terminal:
        def copy_target_to_host() -> None:
            nonlocal received
            try:
                while not stop.is_set():
                    chunk = terminal.read(256)
                    if chunk:
                        stdout.write(chunk)
                        stdout.flush()
                        received += len(chunk)
            except Exception as exc:  # Forward worker failures in the caller.
                read_errors.append(exc)
                stop.set()

        reader = threading.Thread(target=copy_target_to_host, daemon=True)
        reader.start()
        try:
            while not stop.is_set():
                chunk = stdin.read(1)
                if not chunk:
                    break
                if isinstance(chunk, str):
                    chunk = chunk.encode()
                terminal.write(bytes(chunk))
                sent += len(chunk)
        except KeyboardInterrupt:
            pass
        finally:
            time.sleep(min(args.timeout, 0.2))
            stop.set()
            reader.join(timeout=1.0)
        if read_errors:
            raise read_errors[0]
    return sent, received


def _validate_response_echo(
    exchange: PlannedExchange,
    response: Response,
    response_index: int,
) -> None:
    request = exchange.request
    expected_address = request.address + response_index * 4
    expected_burst_length = request.burst_length - response_index
    mismatches: list[str] = []
    if response.address != expected_address:
        mismatches.append(
            f"address is 0x{response.address:08x}; expected 0x{expected_address:08x}"
        )
    if response.byte_enable != request.byte_enable:
        mismatches.append(
            f"byte enable is 0x{response.byte_enable:x}; expected 0x{request.byte_enable:x}"
        )
    if response.burst_length != expected_burst_length:
        mismatches.append(
            f"burst length is {response.burst_length}; expected {expected_burst_length}"
        )
    if mismatches:
        raise ProtocolError("OK response echo mismatch: " + "; ".join(mismatches))


def execute_plan(
    exchanges: list[PlannedExchange],
    args: argparse.Namespace,
    transport_factory: TransportFactory,
    progress: Optional[Callable[[dict], None]] = None,
) -> list[dict]:
    transport_context = transport_factory(args.port, args.baud, args.timeout)
    with transport_context as transport:
        return execute_plan_on_transport(exchanges, transport, progress=progress)


def execute_plan_on_transport(
    exchanges: list[PlannedExchange],
    transport: object,
    progress: Optional[Callable[[dict], None]] = None,
) -> list[dict]:
    """Execute a validated plan on an already-open transport.

    The CLI continues to use :func:`execute_plan`. Interactive frontends use
    this function to retain one serial connection without copying packet,
    response, CRC, sequence, or target-status logic. ``progress`` is
    observational only: it is called before and after each exchange and never
    changes retry behavior. Exceptions stop the plan immediately.
    """

    responses: list[dict] = []
    total = len(exchanges)
    for exchange_index, exchange in enumerate(exchanges, start=1):
        event = {
            "state": "started",
            "exchange_index": exchange_index,
            "exchange_total": total,
            "response_index": 0,
            "response_total": exchange.response_count,
            "request": exchange.to_dict(),
        }
        if progress is not None:
            progress(dict(event))
        packets = transport.exchange(exchange.request.encode(), exchange.response_count)
        for response_index, packet in enumerate(packets, start=1):
            response = Response.decode(packet, expected_sequence=exchange.request.sequence)
            response.ensure_ok()
            _validate_response_echo(exchange, response, response_index - 1)
            response_json = response.to_dict()
            response_json["opcode"] = {
                "name": OPCODE_NAMES[exchange.request.opcode],
                "value": int(exchange.request.opcode),
            }
            responses.append(response_json)
            if progress is not None:
                progress({
                    **event,
                    "state": "response",
                    "response_index": response_index,
                    "response": response_json,
                })
        if len(packets) != exchange.response_count:
            raise TransportError(
                f"transport returned {len(packets)}/{exchange.response_count} response packets"
            )
        if progress is not None:
            progress({**event, "state": "completed", "response_index": len(packets)})
    return responses


def _emit_success(result: dict, json_output: bool) -> None:
    if json_output:
        print(json.dumps(result, indent=2, sort_keys=True))
        return
    print("RESULT: PASS")
    print(f"command: {result['command']}")
    print(f"mode: {result['mode']}")
    for request in result["requests"]:
        opcode = request["opcode"]["name"]
        print(
            f"request seq=0x{request['sequence']:02x} opcode={opcode} "
            f"address=0x{request['address']:08x} data=0x{request['data']:08x} "
            f"burst={request['burst_length']} crc=0x{request['crc']:04x} "
            f"packet={request['packet_hex']}"
        )
    for response in result["responses"]:
        print(
            f"response seq=0x{response['sequence']:02x} "
            f"status={response['status']['name']} data=0x{response['data']:08x} "
            f"crc=0x{response['crc']:04x}"
        )
    for diagnostic in result["diagnostics"]:
        print(f"note: {diagnostic}")


def _emit_failure(args: argparse.Namespace, exc: Exception) -> None:
    kind = getattr(exc, "kind", "operational-error")
    remediation = getattr(exc, "remediation", "Inspect the error and retry explicitly.")
    result = {
        "schema": SCHEMA,
        "ok": False,
        "command": getattr(args, "command", None),
        "mode": "dry-run" if getattr(args, "dry_run", False) else "live",
        "error": {"kind": kind, "message": str(exc), "remediation": remediation},
    }
    if getattr(args, "json", False):
        print(json.dumps(result, sort_keys=True))
    else:
        print("RESULT: FAIL", file=sys.stderr)
        print(f"ERROR[{kind}]: {exc}", file=sys.stderr)
        print(f"Remediation: {remediation}", file=sys.stderr)


def main(
    argv: Optional[list[str]] = None,
    transport_factory: TransportFactory = SerialTransport,
    terminal_factory: TerminalFactory = SerialTerminal,
) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser(json_errors="--json" in arguments or "-json" in arguments)
    args = parser.parse_args(arguments)
    if not args.dry_run and not args.port:
        parser.error("--port is required for live commands; use --dry-run for hardware-free validation")
    if args.command == "terminal" and args.json and not args.dry_run:
        parser.error("--json cannot be combined with a live terminal byte stream")
    try:
        exchanges, diagnostics = build_plan(args)
        if args.command == "terminal" and not args.dry_run:
            sent, received = run_terminal_session(args, terminal_factory)
            diagnostics.append(f"terminal bytes sent={sent} received={received}")
            responses = []
        else:
            responses = [] if args.dry_run else execute_plan(exchanges, args, transport_factory)
    except ValueError as exc:
        parser.error(str(exc))
    except (UARTCLIError, ProtocolError) as exc:
        _emit_failure(args, exc)
        return 1
    result = {
        "schema": SCHEMA,
        "ok": True,
        "command": args.command,
        "mode": "dry-run" if args.dry_run else "live",
        "port": None if args.dry_run else args.port,
        "baud": args.baud,
        "timeout_seconds": args.timeout,
        "requests": [exchange.to_dict() for exchange in exchanges],
        "responses": responses,
        "diagnostics": diagnostics,
    }
    _emit_success(result, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
