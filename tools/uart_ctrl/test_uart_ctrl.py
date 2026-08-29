from __future__ import annotations

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tools.uart_ctrl import protocol, uart_ctrl


def make_response(
    *,
    status: protocol.Status = protocol.Status.OK,
    sequence: int = 0,
    address: int = 0,
    data: int = 0,
    byte_enable: int = 0xF,
    burst_length: int = 1,
) -> bytes:
    packet = bytearray(protocol.PACKET_BYTES)
    packet[0] = protocol.RESPONSE_SOF
    packet[1] = protocol.PROTOCOL_VERSION
    packet[2] = int(status)
    packet[3] = sequence
    packet[4:8] = address.to_bytes(4, "little")
    packet[8:12] = data.to_bytes(4, "little")
    packet[12] = byte_enable
    packet[13] = burst_length
    packet[14:16] = protocol.crc16_ccitt(packet[: protocol.CRC_BYTES]).to_bytes(2, "little")
    return bytes(packet)


class FakeTransport:
    def __init__(self, captured: list[bytes], status: protocol.Status = protocol.Status.OK) -> None:
        self.captured = captured
        self.status = status

    def __enter__(self) -> "FakeTransport":
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        return None

    def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
        self.captured.append(packet)
        sequence = packet[3]
        address = int.from_bytes(packet[4:8], "little")
        byte_enable = packet[12]
        return [
            make_response(
                status=self.status,
                sequence=sequence,
                address=address + index * 4,
                data=0x1000 + index,
                byte_enable=byte_enable,
                burst_length=max(1, response_count - index),
            )
            for index in range(response_count)
        ]


class TimeoutTransport(FakeTransport):
    def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
        self.captured.append(packet)
        raise uart_ctrl.TransportTimeoutError("forced response timeout")


class MismatchedAddressTransport(FakeTransport):
    def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
        responses = super().exchange(packet, response_count)
        first = bytearray(responses[0])
        address = int.from_bytes(first[4:8], "little") + 4
        first[4:8] = address.to_bytes(4, "little")
        first[14:16] = protocol.crc16_ccitt(first[: protocol.CRC_BYTES]).to_bytes(2, "little")
        responses[0] = bytes(first)
        return responses


class ProtocolTests(unittest.TestCase):
    def test_ping_packet_matches_independent_crc_vector(self) -> None:
        request = protocol.Request(protocol.Opcode.PING, sequence=0)
        self.assertEqual(protocol.crc16_ccitt(request.encode()[:14]), 0x3730)
        self.assertEqual(request.encode().hex(), "a5017f0000000000000000000f013037")

    def test_application_input_accepts_three_contiguous_bytes(self) -> None:
        request = protocol.Request(
            protocol.Opcode.APPLICATION_INPUT,
            sequence=0x41,
            data=0x000D6261,
            byte_enable=0x7,
        )
        self.assertEqual(request.encode()[12], 0x7)

    def test_memory_requests_reject_application_only_byte_enable(self) -> None:
        for opcode in (
            protocol.Opcode.READ,
            protocol.Opcode.WRITE,
            protocol.Opcode.BURST_READ,
            protocol.Opcode.BURST_WRITE,
            protocol.Opcode.LOAD_IMAGE,
        ):
            with self.subTest(opcode=opcode), self.assertRaisesRegex(
                ValueError, "not legal"
            ):
                protocol.Request(
                    opcode,
                    sequence=0x42,
                    address=0x10000000,
                    byte_enable=0x7,
                ).encode()

    def test_response_accepts_application_input_byte_enable_echo(self) -> None:
        response = protocol.Response.decode(
            make_response(sequence=0x43, byte_enable=0x7),
            expected_sequence=0x43,
        )
        self.assertEqual(response.byte_enable, 0x7)

    def test_response_decodes_little_endian_fields(self) -> None:
        packet = make_response(
            sequence=0x23,
            address=0x10000004,
            data=0x12345678,
            byte_enable=0xC,
            burst_length=3,
        )
        response = protocol.Response.decode(packet, expected_sequence=0x23)
        self.assertEqual(response.status, protocol.Status.OK)
        self.assertEqual(response.address, 0x10000004)
        self.assertEqual(response.data, 0x12345678)
        self.assertEqual(response.byte_enable, 0xC)
        self.assertEqual(response.burst_length, 3)

    def test_crc_error_is_distinct(self) -> None:
        packet = bytearray(make_response())
        packet[14] ^= 0x01
        with self.assertRaises(protocol.PacketCRCError):
            protocol.Response.decode(bytes(packet))

    def test_sequence_error_is_distinct(self) -> None:
        with self.assertRaises(protocol.PacketSequenceError):
            protocol.Response.decode(make_response(sequence=3), expected_sequence=4)

    def test_non_ok_response_preserves_invalid_echo_fields(self) -> None:
        response = protocol.Response.decode(
            make_response(
                status=protocol.Status.MALFORMED,
                byte_enable=0,
                burst_length=0,
            )
        )
        with self.assertRaises(protocol.TargetStatusError):
            response.ensure_ok()


class ImageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        repo_root = Path(__file__).resolve().parents[2]
        self.cfg = repo_root / uart_ctrl.memory_map.CONFIG_RELATIVE
        self.model = uart_ctrl.memory_map.load_repo_model(repo_root)

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def write_mif(self, name: str, entries: list[tuple[int, int]]) -> Path:
        path = self.root / name
        lines = [
            "WIDTH=32;",
            "DEPTH=64;",
            "ADDRESS_RADIX=HEX;",
            "DATA_RADIX=HEX;",
            "CONTENT BEGIN",
        ]
        lines.extend(f"    {address:04X} : {data:08X};" for address, data in entries)
        lines.extend(["    [0002..003F] : 00000000;", "END;", ""])
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    def test_mif_parser_returns_only_explicit_words(self) -> None:
        path = self.write_mif("image.mif", [(0, 0x12345678), (1, 0xA5A55A5A)])
        self.assertEqual(
            uart_ctrl.parse_mif(path),
            [(0, 0x12345678), (4, 0xA5A55A5A)],
        )

    def test_nonzero_range_fill_is_rejected(self) -> None:
        path = self.root / "bad.mif"
        path.write_text(
            "WIDTH=32;\nDEPTH=4;\nADDRESS_RADIX=HEX;\nDATA_RADIX=HEX;\n"
            "CONTENT BEGIN\n[0000..0003] : 00000001;\nEND;\n",
            encoding="utf-8",
        )
        with self.assertRaises(uart_ctrl.ImageError):
            uart_ctrl.parse_mif(path)

    def test_explicit_mifs_resolve_config_region_bases(self) -> None:
        imem = self.write_mif("imem.mif", [(0, 0x11223344)])
        dmem = self.write_mif("dmem.mif", [(0, 0x55667788)])
        parser = uart_ctrl.build_parser()
        args = parser.parse_args(
            [
                "--dry-run",
                "load-image",
                "--imem",
                str(imem),
                "--dmem",
                str(dmem),
                "--cfg",
                str(self.cfg),
            ]
        )
        words, _ = uart_ctrl.load_image_words(args)
        self.assertEqual(words, [(0, 0x11223344), (0x10000000, 0x55667788)])

    def test_generated_manifest_drives_load_image_plan(self) -> None:
        imem = self.write_mif("imem.mif", [(0, 0x11223344)])
        dmem = self.write_mif("dmem.mif", [(0, 0x55667788)])
        vga_text = self.write_mif("vga_text.mif", [(0, 0x41424344)])
        vga_font = self.write_mif("vga_font.mif", [(0, 0x18183C3C)])
        manifest = self.root / "image.json"
        manifest.write_text(
            json.dumps(
                {
                    "schema": "frog.generated_software_image.v1",
                    "status": "success",
                    "memory_map": uart_ctrl.memory_map.CONFIG_RELATIVE.as_posix(),
                    "memory_map_schema": uart_ctrl.memory_map.MODEL_SCHEMA,
                    "memory_map_sha256": self.model.canonical_sha256,
                    "memory_regions": self.model.metadata(
                        [region.name for region in self.model.image_regions()]
                    ),
                    "memory_outputs": {
                        "imem": str(imem),
                        "dmem": str(dmem),
                        "vga_text": str(vga_text),
                        "vga_font": str(vga_font),
                    },
                }
            ),
            encoding="utf-8",
        )
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--dry-run", "load-image", "--image-manifest", str(manifest)],
                transport_factory=lambda *_: self.fail("dry-run opened transport"),
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 0)
        self.assertTrue(result["ok"])
        self.assertEqual(
            [request["opcode"]["name"] for request in result["requests"]],
            [
                "halt",
                "load-image",
                "load-image",
                "load-image",
                "load-image",
                "reset-pc",
                "resume",
            ],
        )
        self.assertEqual(result["requests"][1]["address"], 0)
        self.assertEqual(result["requests"][2]["address"], 0x10000000)
        self.assertEqual(result["requests"][3]["address"], 0x20001000)
        self.assertEqual(result["requests"][4]["address"], 0x20002000)

    def test_missing_manifest_is_an_operational_image_error(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                [
                    "--json",
                    "--dry-run",
                    "load-image",
                    "--image-manifest",
                    str(self.root / "missing.json"),
                ]
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 1)
        self.assertEqual(result["error"]["kind"], "image-error")

    def test_manifest_region_fields_must_be_integers(self) -> None:
        imem = self.write_mif("imem.mif", [(0, 0x11223344)])
        manifest = self.root / "bad-region.json"
        regions = self.model.metadata(
            [region.name for region in self.model.image_regions()]
        )
        regions["imem"]["base"] = "0"
        manifest.write_text(
            json.dumps(
                {
                    "schema": "frog.generated_software_image.v1",
                    "status": "success",
                    "memory_map": uart_ctrl.memory_map.CONFIG_RELATIVE.as_posix(),
                    "memory_map_schema": uart_ctrl.memory_map.MODEL_SCHEMA,
                    "memory_map_sha256": self.model.canonical_sha256,
                    "memory_regions": regions,
                    "memory_outputs": {"imem": str(imem)},
                }
            ),
            encoding="utf-8",
        )
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--dry-run", "load-image", "--image-manifest", str(manifest)]
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 1)
        self.assertEqual(result["error"]["kind"], "image-error")
        self.assertIn("base must be an integer", result["error"]["message"])


class CLITests(unittest.TestCase):
    def test_help_lists_complete_command_set(self) -> None:
        help_text = uart_ctrl.build_parser().format_help()
        normalized_help = " ".join(help_text.split())
        for command in (
            "ping",
            "read",
            "write",
            "burst-read",
            "burst-write",
            "halt",
            "reset-pc",
            "resume",
            "application-input",
            "input-key",
            "interactive-input",
            "interactive-keyboard",
            "load-image",
        ):
            self.assertIn(command, help_text)
        self.assertIn("does not run Quartus", normalized_help)
        self.assertIn("or use JTAG", normalized_help)

    def test_load_image_help_explains_runtime_effect_and_inputs(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout), self.assertRaises(SystemExit) as raised:
            uart_ctrl.main(["load-image", "--help"])
        self.assertEqual(raised.exception.code, 0)
        help_text = stdout.getvalue()
        normalized_help = " ".join(help_text.split())

        self.assertIn("changes CPU-visible memory immediately", normalized_help)
        self.assertIn("does not change FPGA configuration logic", normalized_help)
        self.assertIn("--image-manifest", normalized_help)
        self.assertIn("cannot be combined with --imem/--dmem", normalized_help)
        self.assertIn("global flags", normalized_help)

    def test_dry_run_json_never_opens_transport(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--dry-run", "read", "0x10000000"],
                transport_factory=lambda *_: self.fail("dry-run opened transport"),
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 0)
        self.assertEqual(result["mode"], "dry-run")
        self.assertIsNone(result["port"])
        self.assertEqual(result["requests"][0]["address"], 0x10000000)
        self.assertEqual(len(result["requests"][0]["packet_hex"]), 32)

    def test_application_input_dry_run_generates_one_live_input_packet(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--dry-run", "application-input", "0x1c", "0xf0", "0x1c", "0x75"],
                transport_factory=lambda *_: self.fail("dry-run opened transport"),
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 0)
        self.assertEqual(len(result["requests"]), 1)
        request = result["requests"][0]
        self.assertEqual(request["opcode"]["name"], "application-input")
        self.assertEqual(request["data"], 0x751CF01C)
        self.assertEqual(request["byte_enable"], 0xF)

    def test_application_input_rejects_more_than_four_bytes(self) -> None:
        with self.assertRaises(SystemExit) as raised:
            uart_ctrl.main(
                ["--dry-run", "application-input", "1", "2", "3", "4", "5"]
            )
        self.assertEqual(raised.exception.code, 2)

    def test_input_key_left_tap_is_two_complete_set2_packets(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--dry-run", "input-key", "left", "--action", "tap"],
                transport_factory=lambda *_: self.fail("dry-run opened transport"),
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 0)
        self.assertEqual(len(result["requests"]), 2)
        self.assertEqual(
            [
                (
                    request["sequence"],
                    request["data"],
                    request["byte_enable"],
                )
                for request in result["requests"]
            ],
            [(0, 0x00006BE0, 0x3), (1, 0x006BF0E0, 0x7)],
        )

    def test_input_key_table_matches_canonical_literal_mapping(self) -> None:
        expected = {
            "a": (0x1C,), "b": (0x32,), "c": (0x21,), "d": (0x23,),
            "e": (0x24,), "f": (0x2B,), "g": (0x34,), "h": (0x33,),
            "i": (0x43,), "j": (0x3B,), "k": (0x42,), "l": (0x4B,),
            "m": (0x3A,), "n": (0x31,), "o": (0x44,), "p": (0x4D,),
            "q": (0x15,), "r": (0x2D,), "s": (0x1B,), "t": (0x2C,),
            "u": (0x3C,), "v": (0x2A,), "w": (0x1D,), "x": (0x22,),
            "y": (0x35,), "z": (0x1A,),
            "1": (0x16,), "2": (0x1E,), "3": (0x26,), "4": (0x25,),
            "5": (0x2E,), "6": (0x36,), "7": (0x3D,), "8": (0x3E,),
            "9": (0x46,), "0": (0x45,),
            "grave": (0x0E,), "minus": (0x4E,), "equals": (0x55,),
            "left-bracket": (0x54,), "right-bracket": (0x5B,),
            "backslash": (0x5D,), "semicolon": (0x4C,),
            "apostrophe": (0x52,), "comma": (0x41,),
            "period": (0x49,), "slash": (0x4A,), "space": (0x29,),
            "enter": (0x5A,), "backspace": (0x66,), "tab": (0x0D,),
            "escape": (0x76,), "left-shift": (0x12,),
            "right-shift": (0x59,), "caps-lock": (0x58,),
            "left-control": (0x14,), "left-alt": (0x11,),
            "right-control": (0xE0, 0x14),
            "right-alt": (0xE0, 0x11), "up": (0xE0, 0x75),
            "down": (0xE0, 0x72), "left": (0xE0, 0x6B),
            "right": (0xE0, 0x74), "home": (0xE0, 0x6C),
            "end": (0xE0, 0x69), "insert": (0xE0, 0x70),
            "delete": (0xE0, 0x71), "page-up": (0xE0, 0x7D),
            "page-down": (0xE0, 0x7A),
        }
        self.assertEqual(uart_ctrl.SET2_KEY_MAKE, expected)
        for key_name, make in uart_ctrl.SET2_KEY_MAKE.items():
            with self.subTest(key=key_name):
                self.assertIn(len(make), (1, 2))
                self.assertEqual(
                    uart_ctrl.set2_key_action(key_name, "press"), [make]
                )
                release = uart_ctrl.set2_key_action(key_name, "release")[0]
                self.assertIn(len(release), (2, 3))
                self.assertEqual(
                    uart_ctrl.set2_key_action(key_name, "tap"),
                    [make, release],
                )

    def test_input_key_rejects_unknown_name_before_transport(self) -> None:
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            uart_ctrl.main(
                ["--dry-run", "input-key", "print-screen", "--action", "tap"],
                lambda *_: self.fail("unsupported key opened transport"),
            )
        self.assertEqual(raised.exception.code, 2)

    def test_input_key_partial_tap_failure_stops_without_retry(self) -> None:
        captured: list[bytes] = []

        class SecondPacketFailureTransport(FakeTransport):
            def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
                self.status = (
                    protocol.Status.OK
                    if len(self.captured) == 0
                    else protocol.Status.MALFORMED
                )
                return super().exchange(packet, response_count)

        stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "input-key", "a", "--action", "tap"],
                lambda *_: SecondPacketFailureTransport(captured),
            )
        self.assertEqual(return_code, 1)
        self.assertEqual(len(captured), 2)
        self.assertIn("after 1 acknowledged Set-2 event packet", stderr.getvalue())
        self.assertIn("No retry or compensating release", stderr.getvalue())

    def test_interactive_input_sends_one_acknowledged_packet_per_key(self) -> None:
        captured: list[bytes] = []
        factory_calls: list[tuple[str, int, float]] = []
        keys = iter(["q", "\r", "5", "\b", KeyboardInterrupt()])

        def factory(port: str, baud: int, timeout: float) -> FakeTransport:
            factory_calls.append((port, baud, timeout))
            return FakeTransport(captured)

        def read_key() -> str:
            value = next(keys)
            if isinstance(value, BaseException):
                raise value
            return value

        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-input"],
                factory,
                read_key,
            )

        self.assertEqual(return_code, 0)
        self.assertEqual(factory_calls, [("loopback", 1000000, 1.0)])
        self.assertEqual(len(captured), 4)
        self.assertEqual(
            [packet[2] for packet in captured],
            [int(protocol.Opcode.APPLICATION_INPUT)] * 4,
        )
        self.assertEqual([packet[3] for packet in captured], [0, 1, 2, 3])
        self.assertEqual(
            [int.from_bytes(packet[8:12], "little") for packet in captured],
            [ord("q"), 0x0D, ord("5"), 0x08],
        )
        self.assertEqual([packet[12] for packet in captured], [0x1] * 4)
        self.assertIn("acknowledged 4 application-input byte(s); no retries", stdout.getvalue())

    def test_interactive_keyboard_maps_shift_extended_and_repeats(self) -> None:
        captured: list[bytes] = []
        keys = iter(["A", "\xe0", "K", "a", "a", KeyboardInterrupt()])

        def read_key() -> str:
            value = next(keys)
            if isinstance(value, BaseException):
                raise value
            return value

        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-keyboard"],
                lambda *_: FakeTransport(captured),
                read_key,
            )
        self.assertEqual(return_code, 0)
        self.assertEqual(len(captured), 10)
        self.assertEqual([packet[3] for packet in captured], list(range(10)))
        self.assertEqual(
            [
                (
                    int.from_bytes(packet[8:12], "little"),
                    packet[12],
                )
                for packet in captured[:6]
            ],
            [
                (0x12, 0x1),
                (0x1C, 0x1),
                (0x1CF0, 0x3),
                (0x12F0, 0x3),
                (0x6BE0, 0x3),
                (0x6BF0E0, 0x7),
            ],
        )
        self.assertEqual(
            [int.from_bytes(packet[8:12], "little") for packet in captured[6:]],
            [0x1C, 0x1CF0, 0x1C, 0x1CF0],
        )
        self.assertIn("acknowledged 4 key(s)", stdout.getvalue())
        self.assertIn("10 complete Set-2 event packet(s)", stdout.getvalue())

    def test_interactive_keyboard_rejects_unknown_extended_key(self) -> None:
        captured: list[bytes] = []
        keys = iter(["\xe0", "X"])
        stderr = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-keyboard"],
                lambda *_: FakeTransport(captured),
                lambda: next(keys),
            )
        self.assertEqual(return_code, 1)
        self.assertEqual(captured, [])
        self.assertIn("unsupported Windows extended key", stderr.getvalue())

    def test_interactive_input_ignores_complete_windows_extended_key(self) -> None:
        captured: list[bytes] = []
        keys = iter(["\xe0", "K", "a", KeyboardInterrupt()])

        def read_key() -> str:
            value = next(keys)
            if isinstance(value, BaseException):
                raise value
            return value

        with redirect_stdout(io.StringIO()):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-input"],
                lambda *_: FakeTransport(captured),
                read_key,
            )

        self.assertEqual(return_code, 0)
        self.assertEqual(len(captured), 1)
        self.assertEqual(int.from_bytes(captured[0][8:12], "little"), ord("a"))

    def test_interactive_input_target_error_stops_without_retry(self) -> None:
        captured: list[bytes] = []
        keys = iter(["4", "5"])

        def read_key() -> str:
            return next(keys)

        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-input"],
                lambda *_: FakeTransport(captured, protocol.Status.MALFORMED),
                read_key,
            )

        self.assertEqual(return_code, 1)
        self.assertEqual(len(captured), 1)
        self.assertEqual(int.from_bytes(captured[0][8:12], "little"), ord("4"))

    def test_interactive_input_interrupt_during_ack_is_not_reported_as_pass(self) -> None:
        captured: list[bytes] = []

        class InterruptedTransport(FakeTransport):
            def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
                self.captured.append(packet)
                raise KeyboardInterrupt

        stdout = io.StringIO()
        stderr = io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-input"],
                lambda *_: InterruptedTransport(captured),
                lambda: "4",
            )

        self.assertEqual(return_code, 1)
        self.assertEqual(len(captured), 1)
        self.assertNotIn("RESULT: PASS", stdout.getvalue())
        self.assertIn("target acceptance is unknown", stderr.getvalue())
        self.assertIn("no retry was attempted", stderr.getvalue())

    def test_interactive_input_sequence_wraps_modulo_256(self) -> None:
        captured: list[bytes] = []
        keys = iter(["a"] * 257 + [KeyboardInterrupt()])

        def read_key() -> str:
            value = next(keys)
            if isinstance(value, BaseException):
                raise value
            return value

        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-input"],
                lambda *_: FakeTransport(captured),
                read_key,
            )

        self.assertEqual(return_code, 0)
        self.assertEqual(len(captured), 257)
        self.assertEqual([packet[3] for packet in captured[-3:]], [254, 255, 0])
        self.assertIn("acknowledged 257 application-input byte(s)", stdout.getvalue())

    def test_interactive_input_rejects_json_and_dry_run_before_transport(self) -> None:
        for arguments in (
            ["--json", "--port", "loopback", "interactive-input"],
            ["--dry-run", "interactive-input"],
            ["--json", "--port", "loopback", "interactive-keyboard"],
            ["--dry-run", "interactive-keyboard"],
        ):
            with self.subTest(arguments=arguments):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
                    uart_ctrl.main(
                        arguments,
                        lambda *_: self.fail("invalid interactive mode opened transport"),
                    )
                self.assertEqual(raised.exception.code, 2)

    def test_interactive_input_requires_windows_console_before_transport(self) -> None:
        stderr = io.StringIO()
        with mock.patch.object(uart_ctrl.sys, "platform", "linux"), redirect_stderr(stderr):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-input"],
                lambda *_: self.fail("console preflight opened transport"),
            )
        self.assertEqual(return_code, 1)
        self.assertIn("Windows PowerShell console", stderr.getvalue())

    def test_interactive_keyboard_preflight_names_keyboard_command(self) -> None:
        stderr = io.StringIO()
        with mock.patch.object(uart_ctrl.sys, "platform", "linux"), redirect_stderr(stderr):
            return_code = uart_ctrl.main(
                ["--port", "loopback", "interactive-keyboard"],
                lambda *_: self.fail("console preflight opened transport"),
            )
        self.assertEqual(return_code, 1)
        self.assertIn("keyboard-input-error", stderr.getvalue())
        self.assertIn("interactive-keyboard", stderr.getvalue())

    def test_live_ping_uses_fake_transport_and_decodes_json(self) -> None:
        captured: list[bytes] = []

        def factory(port: str, baud: int, timeout: float) -> FakeTransport:
            self.assertEqual((port, baud, timeout), ("loopback", 1000000, 1.0))
            return FakeTransport(captured)

        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(["--json", "--port", "loopback", "ping"], factory)
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 0)
        self.assertEqual(len(captured), 1)
        self.assertEqual(result["responses"][0]["status"]["name"], "ok")
        self.assertEqual(result["responses"][0]["opcode"]["name"], "ping")
        self.assertEqual(result["transport"], "auto")
        self.assertEqual(result["transport_used"], "auto")

    def test_d2xx_backend_uses_the_shared_packet_codec(self) -> None:
        captured: list[bytes] = []
        factory = mock.Mock(return_value=FakeTransport(captured))
        stdout = io.StringIO()
        with mock.patch.object(
            uart_ctrl, "d2xx_transport_factory", factory
        ), redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--transport", "d2xx", "--port", "COM3", "ping"]
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 0)
        factory.assert_called_once_with("COM3", 1000000, 1.0)
        self.assertEqual(result["transport"], "d2xx")
        self.assertEqual(len(captured), 1)

    def test_auto_transport_prefers_d2xx_and_falls_back_to_serial(self) -> None:
        preferred = object()
        with mock.patch.object(
            uart_ctrl, "d2xx_transport_factory", return_value=preferred
        ) as d2xx, mock.patch.object(uart_ctrl, "SerialTransport") as serial:
            self.assertIs(
                uart_ctrl.auto_transport_factory("COM3", 1000000, 1.0),
                preferred,
            )
        d2xx.assert_called_once_with("COM3", 1000000, 1.0)
        serial.assert_not_called()

        fallback = object()
        with mock.patch.object(
            uart_ctrl,
            "d2xx_transport_factory",
            side_effect=uart_ctrl.TransportError("D2XX unavailable"),
        ), mock.patch.object(
            uart_ctrl, "SerialTransport", return_value=fallback
        ) as serial:
            self.assertIs(
                uart_ctrl.auto_transport_factory("COM3", 1000000, 1.0),
                fallback,
            )
        serial.assert_called_once_with("COM3", 1000000, 1.0)

    def test_d2xx_dry_run_does_not_open_hardware(self) -> None:
        stdout = io.StringIO()
        with mock.patch.object(
            uart_ctrl,
            "d2xx_transport_factory",
            side_effect=AssertionError("dry-run opened D2XX"),
        ), redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--dry-run", "--transport", "d2xx", "ping"]
            )
        self.assertEqual(return_code, 0)
        self.assertEqual(json.loads(stdout.getvalue())["transport"], "d2xx")
        self.assertIsNone(json.loads(stdout.getvalue())["transport_used"])

    def test_target_status_failure_is_actionable_json(self) -> None:
        stdout = io.StringIO()
        captured: list[bytes] = []
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--port", "loopback", "read", "0x10000000"],
                lambda *_: FakeTransport(captured, protocol.Status.HALT_REQUIRED),
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 1)
        self.assertEqual(result["error"]["kind"], "target-status-error")
        self.assertIn("Run halt", result["error"]["remediation"])

    def test_timeout_is_not_retried(self) -> None:
        captured: list[bytes] = []
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--port", "loopback", "write", "0x10000000", "1"],
                lambda *_: TimeoutTransport(captured),
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 1)
        self.assertEqual(result["error"]["kind"], "timeout")
        self.assertEqual(len(captured), 1)

    def test_timeout_must_be_finite(self) -> None:
        for timeout in ("nan", "inf", "-inf"):
            with self.subTest(timeout=timeout):
                stderr = io.StringIO()
                with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                    uart_ctrl.main(["--json", "--dry-run", f"--timeout={timeout}", "ping"])
                self.assertEqual(raised.exception.code, 2)
                result = json.loads(stderr.getvalue())
                self.assertEqual(result["error"]["kind"], "usage-error")
                self.assertIn("finite", result["error"]["message"])

    def test_ok_response_echo_mismatch_is_rejected(self) -> None:
        stdout = io.StringIO()
        captured: list[bytes] = []
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--port", "loopback", "read", "0x10000000"],
                lambda *_: MismatchedAddressTransport(captured),
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 1)
        self.assertEqual(result["error"]["kind"], "protocol-error")
        self.assertIn("echo mismatch", result["error"]["message"])

    def test_burst_read_decodes_every_response(self) -> None:
        captured: list[bytes] = []
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            return_code = uart_ctrl.main(
                ["--json", "--port", "loopback", "burst-read", "0x10000000", "3"],
                lambda *_: FakeTransport(captured),
            )
        result = json.loads(stdout.getvalue())
        self.assertEqual(return_code, 0)
        self.assertEqual(len(captured), 1)
        self.assertEqual(len(result["responses"]), 3)
        self.assertEqual(
            [response["address"] for response in result["responses"]],
            [0x10000000, 0x10000004, 0x10000008],
        )

    def test_usage_error_has_exit_two_and_json(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
            uart_ctrl.main(["--json", "--dry-run", "read", "0x3"])
        self.assertEqual(raised.exception.code, 2)
        result = json.loads(stderr.getvalue())
        self.assertEqual(result["error"]["kind"], "usage-error")
        self.assertIn("word aligned", result["error"]["message"])

    def test_burst_write_uses_one_acknowledged_packet_per_word(self) -> None:
        parser = uart_ctrl.build_parser()
        args = parser.parse_args(
            ["--dry-run", "burst-write", "0x10000000", "1", "2", "3"]
        )
        exchanges, _ = uart_ctrl.build_plan(args)
        self.assertEqual([exchange.request.address for exchange in exchanges], [
            0x10000000,
            0x10000004,
            0x10000008,
        ])
        self.assertEqual([exchange.request.burst_length for exchange in exchanges], [3, 2, 1])

    def test_serial_read_uses_one_total_response_deadline(self) -> None:
        class ChunkedSerial:
            def __init__(self) -> None:
                self._timeout = 0.0
                self.assigned_timeouts: list[float] = []
                self.chunks = [b"a" * 8, b"b" * 8]

            @property
            def timeout(self) -> float:
                return self._timeout

            @timeout.setter
            def timeout(self, value: float) -> None:
                self._timeout = value
                self.assigned_timeouts.append(value)

            def read(self, size: int) -> bytes:
                return self.chunks.pop(0)

        serial = ChunkedSerial()
        transport = uart_ctrl.SerialTransport.__new__(uart_ctrl.SerialTransport)
        transport._serial = serial
        transport.port = "loopback"
        transport.timeout = 1.0
        with mock.patch.object(uart_ctrl.time, "monotonic", side_effect=[10.0, 10.1, 10.6]):
            self.assertEqual(transport._read_exact(16), b"a" * 8 + b"b" * 8)
        self.assertEqual(len(serial.assigned_timeouts), 1)
        self.assertAlmostEqual(serial.assigned_timeouts[0], 0.4)

    def test_serial_read_exception_is_actionable(self) -> None:
        class BrokenSerial:
            timeout = 1.0

            def read(self, size: int) -> bytes:
                raise OSError("device disconnected")

        transport = uart_ctrl.SerialTransport.__new__(uart_ctrl.SerialTransport)
        transport._serial = BrokenSerial()
        transport.port = "loopback"
        transport.timeout = 1.0
        with self.assertRaisesRegex(uart_ctrl.TransportError, "serial read failed"):
            transport._read_exact(16)

    def test_serial_burst_stops_reading_after_target_error(self) -> None:
        class WriteSerial:
            timeout = 1.0

            def __init__(self) -> None:
                self.writes: list[bytes] = []

            def write(self, packet: bytes) -> int:
                self.writes.append(packet)
                return len(packet)

            def flush(self) -> None:
                return None

        request = protocol.Request(
            protocol.Opcode.BURST_READ,
            sequence=0,
            address=0x10000000,
            burst_length=3,
        ).encode()
        transport = uart_ctrl.SerialTransport.__new__(uart_ctrl.SerialTransport)
        serial = WriteSerial()
        transport._serial = serial
        transport.port = "loopback"
        transport.timeout = 1.0
        transport._read_exact = mock.Mock(
            side_effect=[
                make_response(
                    sequence=0,
                    address=0x10000000,
                    burst_length=3,
                ),
                make_response(
                    status=protocol.Status.MEMORY_ERROR,
                    sequence=0,
                    address=0x10000004,
                    burst_length=2,
                ),
            ]
        )
        responses = transport.exchange(request, response_count=3)
        self.assertEqual(len(responses), 2)
        self.assertEqual(transport._read_exact.call_count, 2)
        self.assertEqual(serial.writes, [request])

        planner = uart_ctrl.Planner()
        planner.add(
            protocol.Opcode.BURST_READ,
            address=0x10000000,
            burst_length=3,
            response_count=3,
        )

        class ShortErrorTransport:
            def __enter__(self) -> "ShortErrorTransport":
                return self

            def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
                return None

            def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
                return responses

        args = uart_ctrl.build_parser().parse_args(
            ["--port", "loopback", "burst-read", "0x10000000", "3"]
        )
        with self.assertRaises(protocol.TargetStatusError):
            uart_ctrl.execute_plan(
                planner.exchanges,
                args,
                lambda *_: ShortErrorTransport(),
            )


if __name__ == "__main__":
    unittest.main()
