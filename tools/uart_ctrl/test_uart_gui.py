from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from tools.build import frog_builder
from tools.uart_ctrl import protocol, uart_ctrl, uart_gui
from tools.uart_ctrl.gui_controller import BusyError, GuiController, GuiError, StateError


REPO_ROOT = Path(__file__).resolve().parents[2]


def make_response(
    packet: bytes,
    *,
    address: int,
    data: int,
    burst_length: int,
    status: protocol.Status = protocol.Status.OK,
    corrupt_crc: bool = False,
) -> bytes:
    response = bytearray(protocol.PACKET_BYTES)
    response[0] = protocol.RESPONSE_SOF
    response[1] = protocol.PROTOCOL_VERSION
    response[2] = int(status)
    response[3] = packet[3]
    response[4:8] = address.to_bytes(4, "little")
    response[8:12] = data.to_bytes(4, "little")
    response[12] = packet[12]
    response[13] = burst_length
    response[14:16] = protocol.crc16_ccitt(response[: protocol.CRC_BYTES]).to_bytes(2, "little")
    if corrupt_crc:
        response[14] ^= 0x01
    return bytes(response)


class FakeTransport:
    backend = "fake"

    def __init__(self) -> None:
        self.closed = False
        self.packets: list[bytes] = []
        self.corrupt_next = False
        self.status_next = protocol.Status.OK
        self.status_by_opcode_once: dict[protocol.Opcode, protocol.Status] = {}
        self.memory: dict[int, int] = {
            0x20000020: 0x3F,
            0x20000024: 0x06,
            0x20000028: 0x5B,
            0x2000002C: 0x4F,
            0x20000030: 0x66,
            0x20000034: 0x6D,
            0x20000038: 0x155,
            0x2000003C: 0x201,
            0x20000040: 0x2,
            0x20000044: 0xF4,
            0x20000048: 0x1,
        }

    def close(self) -> None:
        self.closed = True

    def exchange(self, packet: bytes, response_count: int) -> list[bytes]:
        if self.closed:
            raise uart_ctrl.TransportError("fake transport is closed")
        self.packets.append(packet)
        opcode = protocol.Opcode(packet[2])
        address = int.from_bytes(packet[4:8], "little")
        data = int.from_bytes(packet[8:12], "little")
        response_status = self.status_by_opcode_once.pop(opcode, self.status_next)
        if opcode in {protocol.Opcode.WRITE, protocol.Opcode.LOAD_IMAGE}:
            self.memory[address] = data
        responses = []
        for index in range(response_count):
            response_address = address + index * 4
            response_data = (
                0x46524F47
                if opcode == protocol.Opcode.PING
                else self.memory.get(response_address, 0)
            )
            responses.append(
                make_response(
                    packet,
                    address=response_address,
                    data=response_data,
                    burst_length=max(1, response_count - index),
                    status=response_status,
                    corrupt_crc=self.corrupt_next and index == 0,
                )
            )
        self.corrupt_next = False
        self.status_next = protocol.Status.OK
        return responses



def wait_operation(controller: GuiController, timeout: float = 2.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        operation = controller.state()["operation"]
        if operation is not None and operation["status"] != "running":
            return operation
        time.sleep(0.005)
    raise AssertionError("operation did not finish")


class ControllerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.transports: list[FakeTransport] = []
        def transport_factory(port: str, baud: int, timeout: float) -> FakeTransport:
            transport = FakeTransport()
            self.transports.append(transport)
            return transport

        self.builder_calls: list[tuple] = []

        def builder(*args: object, **kwargs: object) -> dict:
            self.builder_calls.append((args, kwargs))
            return {"ok": True, "target": "fake", "selector": args[0], "status": "success"}

        self.controller = GuiController(
            transport_factory=transport_factory,
            port_lister=lambda: [{"device": "COM_TEST", "description": "Mock FROG", "hwid": "FAKE"}],
            builder_actions={
                "build-software": builder,
                "full-compile": builder,
                "mif-reload": builder,
                "program-fpga": builder,
            },
            fitted_base_validator=lambda repo_root, selector: {"ok": False},
        )

    def connect_and_halt(self) -> FakeTransport:
        self.controller.connect("COM_TEST", 115200, 0.1)
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        self.controller.cpu_command("halt")
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        return self.transports[-1]

    def test_port_refresh_and_connect_ping_use_shared_transport(self) -> None:
        ports = self.controller.refresh_ports()
        self.assertEqual(ports["ports"][0]["device"], "COM_TEST")
        self.controller.connect("COM_TEST", 115200, 0.1)
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        state = self.controller.state()
        self.assertEqual(state["connection"]["state"], "connected")
        self.assertEqual(state["connection"]["implementation_id"], 0x46524F47)
        self.assertEqual(state["connection"]["transport"], "auto")
        self.assertEqual(state["connection"]["transport_backend"], "fake")
        self.assertEqual(protocol.Opcode(self.transports[0].packets[0][2]), protocol.Opcode.PING)

    def test_board_refresh_uses_one_canonical_contiguous_burst(self) -> None:
        transport = self.connect_and_halt()
        before = len(transport.packets)
        self.controller.refresh_board()
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        state = self.controller.state()
        self.assertEqual(state["board"]["hex"], [0x3F, 0x06, 0x5B, 0x4F, 0x66, 0x6D])
        self.assertEqual(state["board"]["ledr"], 0x155)
        self.assertEqual(len(transport.packets), before + 1)
        packet = transport.packets[-1]
        self.assertEqual(protocol.Opcode(packet[2]), protocol.Opcode.BURST_READ)
        self.assertEqual(int.from_bytes(packet[4:8], "little"), 0x20000020)
        self.assertEqual(packet[13], 11)

        self.controller.write_board_register("ledr", 0x154)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.assertEqual(self.controller.state()["board"]["ledr"], 0x154)

        self.controller.write_board_register("vga_text_color", 0xA0)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.assertEqual(self.controller.state()["board"]["vga_text_color"], 0xA0)

    def test_board_refresh_reads_live_without_changing_unknown_cpu_state(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        packet_count = len(self.transports[-1].packets)
        self.controller.refresh_board()
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        packets = self.transports[-1].packets[packet_count:]
        self.assertEqual([protocol.Opcode(packet[2]) for packet in packets], [
            protocol.Opcode.BURST_READ,
        ])
        self.assertEqual(self.controller.state()["cpu"]["state"], "unknown")

    def test_memory_actions_run_live_when_cpu_is_not_halted(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        transport = self.transports[-1]
        packet_count = len(transport.packets)
        self.controller.memory_read(0x20000038)
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        self.assertEqual(len(transport.packets), packet_count + 1)
        self.assertEqual(protocol.Opcode(transport.packets[-1][2]), protocol.Opcode.READ)

    def test_vga_snapshot_reads_live_without_changing_running_state(self) -> None:
        transport = self.connect_and_halt()
        self.controller.cpu_command("resume")
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        vga_base = self.controller.state()["memory_map"]["vga"]["text_base"]
        font_base = next(
            item["address"]
            for item in self.controller.state()["memory_map"]["known_addresses"]
            if item["name"] == "vga_font"
        )
        transport.memory[vga_base] = 0x474f5246
        transport.memory[font_base] = 0x00000001
        before = len(transport.packets)
        self.controller.refresh_vga()
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        packets = transport.packets[before:]
        self.assertEqual(protocol.Opcode(packets[0][2]), protocol.Opcode.BURST_READ)
        self.assertEqual(protocol.Opcode(packets[-1][2]), protocol.Opcode.BURST_READ)
        self.assertEqual(
            sum(
                protocol.Opcode(packet[2]) == protocol.Opcode.BURST_READ
                for packet in packets
            ),
            103,
        )
        state = self.controller.state()
        self.assertEqual(state["cpu"]["state"], "running")
        self.assertEqual(state["vga"]["codes"][:4], [ord("F"), ord("R"), ord("O"), ord("G")])
        self.assertEqual(len(state["vga"]["codes"]), 2400)
        self.assertEqual(len(state["vga"]["font_rows"]), 4096)
        self.assertEqual(state["vga"]["font_rows"][:4], [1, 0, 0, 0])
        self.assertFalse(state["vga"]["exact_raster"])

    def test_vga_snapshot_from_unknown_state_preserves_unknown_state(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        transport = self.transports[-1]
        self.controller.refresh_vga()
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.assertEqual(self.controller.state()["cpu"]["state"], "unknown")
        self.assertEqual(protocol.Opcode(transport.packets[-1][2]), protocol.Opcode.BURST_READ)

    def test_vga_snapshot_is_coherent_only_when_already_halted(self) -> None:
        self.connect_and_halt()
        self.controller.refresh_vga()
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        self.assertEqual(operation["progress"]["percent"], 100)
        self.assertTrue(operation["result"]["exact_memory_snapshot"])
        self.assertTrue(self.controller.state()["vga"]["exact_raster"])
        self.assertEqual(self.controller.state()["cpu"]["state"], "halted")

    def test_play_game_reloads_registered_image_from_compatible_base(self) -> None:
        self.controller._programs = lambda: [
            {"selector": "frog-welcome", "full_compile_ready": True},
            {"selector": "snake-game", "full_compile_ready": False},
            {"selector": "tic-tac-toe", "full_compile_ready": False},
        ]
        self.controller._fitted_base_ready = lambda selector, force=False: True
        self.controller.play_game(
            "snake-game", port="COM_TEST", baud=115200, timeout=0.1, toolchain="wsl"
        )
        first = wait_operation(self.controller)
        self.assertEqual(first["status"], "passed")
        self.assertEqual([call[1] for call in self.builder_calls], [
            {
                "dry_run": False,
                "software_toolchain": "wsl",
                "base_selector": "frog-welcome",
            },
            {
                "dry_run": False,
                "artifact_flow": "reload",
                "base_selector": "frog-welcome",
            },
        ])
        transport = self.transports[-1]
        self.assertEqual(
            [protocol.Opcode(packet[2]) for packet in transport.packets],
            [protocol.Opcode.PING, protocol.Opcode.RESUME],
        )
        self.assertEqual(first["result"]["cpu_state"], "running")
        self.assertIn("packetized Set-2", first["result"]["application_input"])
        self.assertEqual(
            self.controller.state()["game_workflow"]["active_game"],
            "snake-game",
        )
        self.assertTrue(self.controller.state()["game_workflow"]["ready"])
        self.assertTrue(self.controller.state()["game_workflow"]["uses_uart_load"])
        self.assertNotIn(protocol.Opcode.WRITE, [
            protocol.Opcode(packet[2])
            for uart_transport in self.transports
            for packet in uart_transport.packets
        ])

    def test_first_play_performs_one_time_full_compile_and_program(self) -> None:
        self.controller._programs = lambda: [
            {"selector": selector, "full_compile_ready": False}
            for selector in ("frog-welcome", "snake-game")
        ]
        self.controller.play_game(
            "snake-game", port="COM_TEST", baud=115200, timeout=0.1,
            toolchain="wsl",
        )
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        self.assertEqual(operation["result"]["deployment"], "one-time-full-compile-and-safe-program")
        self.assertEqual([call[1] for call in self.builder_calls], [
            {"dry_run": False, "software_toolchain": "wsl"},
            {
                "dry_run": False,
                "artifact_flow": "full",
                "base_selector": "snake-game",
            },
        ])
        self.assertEqual(
            [protocol.Opcode(packet[2]) for packet in self.transports[-1].packets],
            [protocol.Opcode.PING, protocol.Opcode.RESUME],
        )
        self.assertTrue(self.controller.state()["game_workflow"]["ready"])

    def test_connected_play_uses_shared_uart_loader_for_every_game(self) -> None:
        game_selectors = [game["selector"] for game in self.controller.state()["games"]]
        for selector in game_selectors:
            if self.controller.state()["connection"]["state"] != "connected":
                self.controller.connect("COM_TEST", 115200, 0.1)
                self.assertEqual(wait_operation(self.controller)["status"], "passed")
            with mock.patch.object(
                self.controller,
                "_load_image_now",
                return_value={"selector": selector, "responses": 4},
            ) as loader:
                self.controller.play_game(
                    selector, port="COM_TEST", baud=115200, timeout=0.1,
                    toolchain="native",
                )
                operation = wait_operation(self.controller)
            self.assertEqual(operation["status"], "passed", selector)
            loader.assert_called_once()
            self.assertEqual(operation["result"]["deployment"], "authenticated-uart-load")
            self.assertEqual(self.builder_calls[-1][1], {
                "dry_run": False,
                "toolchain_backend": "native",
            })
            self.assertEqual(
                self.controller.state()["game_workflow"]["active_game"], selector
            )
            self.assertTrue(self.controller.state()["game_workflow"]["ready"])

    def test_play_failure_never_claims_ready_and_is_not_retried(self) -> None:
        self.controller._programs = lambda: [
            {"selector": "frog-welcome", "full_compile_ready": True},
            {"selector": "snake-game", "full_compile_ready": False},
        ]
        self.controller._fitted_base_ready = lambda selector, force=False: True
        with mock.patch.object(
            self.controller, "_connect_now",
            side_effect=uart_ctrl.TransportError("reconnect failed"),
        ) as reconnect:
            self.controller.play_game(
                "snake-game", port="COM_TEST", baud=115200, timeout=0.1
            )
            operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "failed")
        self.assertEqual(operation["error"]["context"]["phase"], "Reconnecting")
        self.assertFalse(operation["error"]["automatic_retry"])
        self.assertEqual(reconnect.call_count, 1)
        workflow = self.controller.state()["game_workflow"]
        self.assertIsNone(workflow["active_game"])
        self.assertFalse(workflow["ready"])

    def test_resume_failure_after_program_never_claims_ready(self) -> None:
        self.controller._programs = lambda: [
            {"selector": "frog-welcome", "full_compile_ready": True},
            {"selector": "tetris-game", "full_compile_ready": False},
        ]
        self.controller._fitted_base_ready = lambda selector, force=False: True
        with mock.patch.object(
            self.controller, "_run_uart", side_effect=StateError("Resume rejected")
        ) as run_uart:
            self.controller.play_game(
                "tetris-game", port="COM_TEST", baud=115200, timeout=0.1
            )
            operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "failed")
        self.assertEqual(operation["error"]["context"]["phase"], "Starting CPU")
        self.assertEqual(run_uart.call_count, 1)
        self.assertFalse(self.controller.state()["game_workflow"]["ready"])
        self.assertIsNone(self.controller.state()["game_workflow"]["active_game"])

    def test_first_play_compile_failure_stops_before_programming(self) -> None:
        self.controller._programs = lambda: [
            {"selector": "fpga-demo", "full_compile_ready": False},
        ]
        calls = 0

        def failed_compile(*args: object, **kwargs: object) -> dict:
            nonlocal calls
            calls += 1
            raise RuntimeError("Quartus compile failed")

        self.controller._builder_actions["full-compile"] = failed_compile
        self.controller.play_game(
            "fpga-demo", port="COM_TEST", baud=115200, timeout=0.1
        )
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "failed")
        self.assertEqual(operation["error"]["context"]["phase"], "One-time hardware preparation")
        self.assertEqual(calls, 1)
        self.assertEqual(len(self.builder_calls), 0)
        self.assertEqual(len(self.transports), 0)
        self.assertFalse(self.controller.state()["game_workflow"]["ready"])

    def test_failed_live_vga_read_preserves_known_running_state_without_retry(self) -> None:
        transport = self.connect_and_halt()
        self.controller.cpu_command("resume")
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        before = len(transport.packets)
        transport.status_by_opcode_once[protocol.Opcode.BURST_READ] = protocol.Status.MALFORMED

        self.controller.refresh_vga()
        operation = wait_operation(self.controller)

        self.assertEqual(operation["status"], "failed")
        self.assertEqual(operation["error"]["kind"], "target-status-error")
        opcodes = [protocol.Opcode(packet[2]) for packet in transport.packets[before:]]
        self.assertEqual(opcodes, [protocol.Opcode.BURST_READ])
        self.assertEqual(self.controller.state()["cpu"]["state"], "running")
        self.assertEqual(self.controller.state()["connection"]["state"], "connected")

    def test_crc_failure_stops_without_retry_and_invalidates_session(self) -> None:
        transport = self.connect_and_halt()
        before = len(transport.packets)
        transport.corrupt_next = True
        self.controller.memory_read(0x20000038)
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "failed")
        self.assertEqual(operation["error"]["kind"], "crc-error")
        self.assertFalse(operation["error"]["automatic_retry"])
        self.assertEqual(len(transport.packets), before + 1)
        self.assertTrue(transport.closed)
        self.assertEqual(self.controller.state()["connection"]["state"], "error")

    def test_valid_target_rejection_is_reported_without_dropping_session(self) -> None:
        transport = self.connect_and_halt()
        transport.status_next = protocol.Status.MEMORY_ERROR
        self.controller.memory_read(0xDEADBEEC)
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "failed")
        self.assertEqual(operation["error"]["kind"], "target-status-error")
        self.assertFalse(transport.closed)
        self.assertEqual(self.controller.state()["connection"]["state"], "connected")

    def test_single_operation_guard_blocks_conflicting_action(self) -> None:
        gate = threading.Event()

        def blocking_builder(*args: object, **kwargs: object) -> dict:
            gate.wait(1.0)
            return {"ok": True, "selector": args[0]}

        self.controller._builder_actions["build-software"] = blocking_builder
        self.controller.builder_flow("build-software", "frog-welcome")
        with self.assertRaises(BusyError):
            self.controller.builder_flow("mif-reload", "frog-welcome")
        gate.set()
        self.assertEqual(wait_operation(self.controller)["status"], "passed")

    def test_builder_routes_registered_selector_to_injected_backend(self) -> None:
        self.controller.builder_flow("full-compile", "frog-welcome", "wsl")
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        args, kwargs = self.builder_calls[-1]
        self.assertEqual(args, ("frog-welcome",))
        self.assertEqual(kwargs, {"dry_run": False, "software_toolchain": "wsl"})
        self.assertEqual(wait_operation(self.controller)["result"]["target"], "fake")
        with self.assertRaises(GuiError):
            self.controller.builder_flow("full-compile", "not-a-selector")

    def test_fitted_base_readiness_does_not_depend_on_software_timestamp(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report = Path(temporary) / "quartus_full_compile.json"
            report.write_text(
                json.dumps({
                    "ok": True,
                    "status": "success",
                    "selector": "frog-welcome",
                }),
                encoding="utf-8",
            )
            with mock.patch.object(
                GuiController, "_artifact_is_current", return_value=False
            ):
                self.assertTrue(GuiController._successful_report(
                    report, "frog-welcome", require_current_software=False
                ))
                self.assertFalse(GuiController._successful_report(
                    report, "frog-welcome"
                ))

    def test_shutdown_releases_packet_transport(self) -> None:
        debug_transport = self.connect_and_halt()
        self.controller.shutdown()
        self.assertTrue(debug_transport.closed)
        self.assertEqual(self.controller.state()["connection"]["state"], "disconnected")

    def test_keyboard_input_uses_connected_packet_transport(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        transport = self.transports[-1]
        self.controller.application_input_send("a\r")
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        packets = transport.packets[-4:]
        self.assertEqual([protocol.Opcode(packet[2]) for packet in packets], [protocol.Opcode.APPLICATION_INPUT] * 4)
        self.assertEqual([int.from_bytes(packet[8:12], "little") for packet in packets], [0x1C, 0x1CF0, 0x5A, 0x5AF0])
        state = self.controller.state()
        self.assertEqual(state["connection"]["state"], "connected")
        self.assertTrue(state["application_input"]["active"])
        self.assertEqual(state["application_input"]["sent_bytes"], 2)
        self.assertEqual(state["application_input"]["text"], "a\n")

    def test_ready_game_key_uses_complete_set2_tap_and_whitelist(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller._active_game_selector = "snake-game"
        self.controller._cpu_state = "running"
        transport = self.transports[-1]
        before = len(transport.packets)
        self.controller.game_input_key("w")
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        packets = transport.packets[before:]
        self.assertEqual(
            [protocol.Opcode(packet[2]) for packet in packets],
            [protocol.Opcode.APPLICATION_INPUT, protocol.Opcode.APPLICATION_INPUT],
        )
        self.assertEqual(
            [int.from_bytes(packet[8:12], "little") for packet in packets],
            [0x1D, 0x1DF0],
        )
        self.assertFalse(
            any(
                item["category"] == "game-input"
                for item in self.controller.state()["recent_operations"]
            )
        )
        with self.assertRaisesRegex(GuiError, "not a supported control"):
            self.controller.game_input_key("0")

    def test_every_landing_page_start_button_emits_enter_tap(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        transport = self.transports[-1]
        for selector in ("snake-game", "dino-game", "tic-tac-toe", "tetris-game"):
            self.controller._active_game_selector = selector
            self.controller._cpu_state = "running"
            before = len(transport.packets)
            self.controller.game_input_key("enter")
            self.assertEqual(wait_operation(self.controller)["status"], "passed")
            self.assertEqual(
                [
                    int.from_bytes(packet[8:12], "little")
                    for packet in transport.packets[before:]
                ],
                [0x5A, 0x5AF0],
                selector,
            )

    def test_every_game_emits_its_representative_set2_tap(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        transport = self.transports[-1]
        cases = {
            "fpga-demo": ("y", [0x35, 0x35F0]),
            "snake-game": ("w", [0x1D, 0x1DF0]),
            "dino-game": ("space", [0x29, 0x29F0]),
            "tic-tac-toe": ("1", [0x16, 0x16F0]),
            "tetris-game": ("a", [0x1C, 0x1CF0]),
        }
        for selector, (key, expected) in cases.items():
            self.controller._active_game_selector = selector
            self.controller._cpu_state = "running"
            before = len(transport.packets)
            self.controller.game_input_key(key)
            self.assertEqual(wait_operation(self.controller)["status"], "passed")
            self.assertEqual(
                [
                    int.from_bytes(packet[8:12], "little")
                    for packet in transport.packets[before:]
                ],
                expected,
                selector,
            )

    def test_tetris_soft_drop_preserves_press_and_release(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller._active_game_selector = "tetris-game"
        self.controller._cpu_state = "running"
        transport = self.transports[-1]
        before = len(transport.packets)
        for action in ("press", "release"):
            self.controller.game_input_key("s", action)
            operation = wait_operation(self.controller)
            self.assertEqual(operation["status"], "passed")
            self.assertEqual(operation["result"]["action"], action)
        self.assertEqual(self.controller.state()["application_input"]["text"], "s")
        self.assertEqual(self.controller.state()["application_input"]["sent_bytes"], 1)
        self.assertEqual(
            [int.from_bytes(packet[8:12], "little") for packet in transport.packets[before:]],
            [0x1B, 0x1BF0],
        )
        with self.assertRaisesRegex(GuiError, "not a supported key action"):
            self.controller.game_input_key("s", "repeat")

    def test_math_special_controls_use_exact_set2_taps(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller._active_game_selector = "fpga-demo"
        self.controller._cpu_state = "running"
        transport = self.transports[-1]
        before = len(transport.packets)
        for key in ("backspace", "enter"):
            self.controller.game_input_key(key)
            self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.assertEqual(
            [int.from_bytes(packet[8:12], "little") for packet in transport.packets[before:]],
            [0x66, 0x66F0, 0x5A, 0x5AF0],
        )

    def test_game_catalog_is_manifest_backed_and_source_accurate(self) -> None:
        games = {game["selector"]: game for game in self.controller.state()["games"]}
        self.assertEqual(set(games), {
            "fpga-demo", "snake-game", "dino-game", "tic-tac-toe", "tetris-game",
        })
        expected_keys = {
            "fpga-demo": ["y", "n", "q", "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "backspace", "enter"],
            "snake-game": ["enter", "w", "a", "s", "d", "p", "r", "q"],
            "dino-game": ["enter", "space", "w", "p", "r", "q"],
            "tic-tac-toe": [
                *list("abcdefghijklmnopqrstuvwxyz"),
                "0", "1", "2", "3", "4", "5", "6", "7", "8", "9",
                "space", "backspace", "enter",
            ],
            "tetris-game": ["enter", "a", "d", "w", "s", "space", "p", "r", "q"],
        }
        self.assertEqual(
            {selector: game["accepted_keys"] for selector, game in games.items()},
            expected_keys,
        )
        self.assertIn("Space", games["dino-game"]["controls"])
        self.assertIn("two-player", games["tic-tac-toe"]["description"])
        self.assertIn("hard-drops", games["tetris-game"]["controls"])
        self.assertIn("backspace", games["fpga-demo"]["accepted_keys"])
        for selector, game in games.items():
            manifest_path = REPO_ROOT / frog_builder.SOFTWARE_IMAGE_SELECTORS[selector]["manifest"]
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["gui"]["title"], game["title"])
            self.assertTrue(set(button["key"] for button in game["buttons"]) <= set(game["accepted_keys"]))

    def test_new_connection_session_cannot_resurrect_stale_game_readiness(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller._active_game_selector = "snake-game"
        self.controller._cpu_state = "running"
        self.assertTrue(self.controller.state()["game_workflow"]["ready"])
        self.controller.disconnect()
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller.cpu_command("resume")
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        workflow = self.controller.state()["game_workflow"]
        self.assertIsNone(workflow["active_game"])
        self.assertFalse(workflow["ready"])

    def test_connected_build_failure_preserves_still_running_game(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller._active_game_selector = "snake-game"
        self.controller._cpu_state = "running"
        self.controller._builder_actions["build-software"] = mock.Mock(
            side_effect=RuntimeError("build failed before target mutation")
        )
        self.controller.play_game(
            "dino-game", port="COM_TEST", baud=115200, timeout=0.1
        )
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "failed")
        self.assertFalse(operation["error"]["context"]["target_state_uncertain"])
        workflow = self.controller.state()["game_workflow"]
        self.assertEqual(workflow["active_game"], "snake-game")
        self.assertTrue(workflow["ready"])

    def test_failed_manual_load_cannot_restore_stale_game_readiness(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller._active_game_selector = "snake-game"
        self.controller._cpu_state = "running"
        with mock.patch.object(
            self.controller,
            "_load_image_now",
            side_effect=RuntimeError("partial image load"),
        ):
            self.controller.load_image("dino-game")
            self.assertEqual(wait_operation(self.controller)["status"], "failed")
        self.assertIsNone(self.controller.state()["game_workflow"]["active_game"])
        self.controller.cpu_command("resume")
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.assertFalse(self.controller.state()["game_workflow"]["ready"])

    def test_failed_safe_program_cannot_restore_stale_game_readiness(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller._active_game_selector = "snake-game"
        self.controller._cpu_state = "running"
        self.controller._builder_actions["program-fpga"] = mock.Mock(
            side_effect=RuntimeError("programming failed")
        )
        self.controller.builder_flow("program-fpga", "dino-game")
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "failed")
        self.assertTrue(operation["error"]["context"]["target_state_uncertain"])
        self.controller.connect("COM_TEST", 115200, 0.1)
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.controller.cpu_command("resume")
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.assertIsNone(self.controller.state()["game_workflow"]["active_game"])
        self.assertFalse(self.controller.state()["game_workflow"]["ready"])

    def test_live_update_has_conservative_interval_floor(self) -> None:
        self.connect_and_halt()
        with self.assertRaisesRegex(GuiError, "between 1 and 30"):
            self.controller.start_live_update(0.1)
        result = self.controller.start_live_update(1.0)
        self.assertTrue(result["enabled"])
        self.assertTrue(self.controller.stop_live_update()["was_enabled"])

    def test_live_update_stops_after_first_target_failure(self) -> None:
        transport = self.connect_and_halt()
        before = len(transport.packets)
        transport.status_next = protocol.Status.MALFORMED
        self.controller.start_live_update(1.0)
        deadline = time.monotonic() + 2.0
        while self.controller.state()["live_update"]["enabled"] and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse(self.controller.state()["live_update"]["enabled"])
        self.assertEqual(len(transport.packets), before + 1)
        errors = [entry for entry in self.controller.state()["logs"] if entry["level"] == "error"]
        self.assertTrue(any("Live Update stopped" in entry["message"] for entry in errors))

    def test_state_exposes_canonical_map_and_bulk_load_contract(self) -> None:
        state = self.controller.state()
        addresses = {item["name"]: item["address"] for item in state["memory_map"]["known_addresses"]}
        self.assertEqual(addresses["ledr"], 0x20000038)
        self.assertEqual(state["memory_map"]["vga"]["columns"], 80)
        self.assertEqual(state["schema"], "frog.uart_gui.state.v2")
        self.assertTrue(state["memory_map"]["known_addresses"][0]["label"].startswith("UART control"))
        self.assertFalse(state["safety"]["automatic_retries"])
        self.assertIn("25 MHz", state["safety"]["bulk_load_reliability"])
        self.assertIn("without retry", state["safety"]["bulk_load_reliability"])
        self.assertEqual(
            {game["selector"] for game in state["games"]},
            {"fpga-demo", "snake-game", "dino-game", "tic-tac-toe", "tetris-game"},
        )
        font = self.controller.vga_font()
        self.assertEqual(len(font["rows"]), 4096)
        self.assertTrue(font["bit_zero_is_leftmost"])


class SharedBackendProgressTests(unittest.TestCase):
    def test_progress_is_observational_and_reports_each_exchange(self) -> None:
        transport = FakeTransport()
        planner = uart_ctrl.Planner()
        planner.add(protocol.Opcode.HALT)
        planner.add(protocol.Opcode.WRITE, address=0x10000000, data=0x12345678)
        events: list[dict] = []
        responses = uart_ctrl.execute_plan_on_transport(planner.exchanges, transport, progress=events.append)
        self.assertEqual(len(responses), 2)
        self.assertEqual([event["state"] for event in events], [
            "started", "response", "completed", "started", "response", "completed"
        ])
        self.assertEqual(len(transport.packets), 2)


class HttpAndAssetTests(unittest.TestCase):
    def test_actual_frontend_keyboard_handlers(self) -> None:
        node = shutil.which("node")
        if node is None:
            self.skipTest("Node.js is required for the frontend keyboard handler regression")
        subprocess.run(
            [node, str(REPO_ROOT / "tools/uart_ctrl/test_gui_keyboard.cjs")],
            cwd=REPO_ROOT, check=True, capture_output=True, text=True, timeout=30,
        )

    @classmethod
    def setUpClass(cls) -> None:
        controller = GuiController(
            port_lister=lambda: [],
            fitted_base_validator=lambda repo_root, selector: {"ok": False},
        )

        class Handler(uart_gui.ControlCenterHandler):
            pass

        Handler.controller = controller
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_address[1]}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=1.0)

    def test_index_has_local_assets_and_security_headers(self) -> None:
        with urllib.request.urlopen(self.base + "/", timeout=1.0) as response:
            html = response.read().decode("utf-8")
            self.assertIn("FROG FPGA Control Center", html)
            self.assertIn('src="/app.js"', html)
            self.assertIn('href="/app.css"', html)
            self.assertEqual(response.headers["X-Frame-Options"], "DENY")
            self.assertIn("script-src 'self'", response.headers["Content-Security-Policy"])

    def test_state_api_is_hardware_free(self) -> None:
        with urllib.request.urlopen(self.base + "/api/state", timeout=1.0) as response:
            payload = json.loads(response.read())
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["connection"]["state"], "disconnected")

    def test_vga_font_api_exposes_checked_in_exact_raster(self) -> None:
        with urllib.request.urlopen(self.base + "/api/vga/font", timeout=1.0) as response:
            payload = json.loads(response.read())
        self.assertTrue(payload["ok"])
        self.assertEqual(len(payload["data"]["rows"]), 4096)
        self.assertEqual(len(payload["data"]["sha256"]), 64)

    def test_cross_origin_post_is_rejected(self) -> None:
        request = urllib.request.Request(
            self.base + "/api/ports/refresh",
            data=b"{}",
            method="POST",
            headers={"Content-Type": "application/json", "Origin": "https://example.invalid"},
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=1.0)
        self.assertEqual(caught.exception.code, 400)

    def test_resident_arcade_command_route_is_not_exposed(self) -> None:
        request = urllib.request.Request(
            self.base + "/api/arcade/command",
            data=json.dumps({"key": "r"}).encode("utf-8"),
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(request, timeout=1.0)
        self.assertEqual(caught.exception.code, 400)

    def test_frontend_contains_no_remote_dependencies_or_inline_script(self) -> None:
        html = (REPO_ROOT / "tools" / "uart_ctrl" / "gui" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("https://", html)
        self.assertNotIn("<script>", html)
        self.assertIn("Copy Diagnostics", html)
        self.assertNotIn("Issue #164", html)
        self.assertIn("FROG Games", html)
        self.assertIn('id="gameKeyCapture"', html)
        self.assertIn('id="gameControlButtons"', html)
        self.assertIn("Application Input", html)
        self.assertIn("REGISTERED SOFTWARE", html)
        self.assertIn("SW · READ ONLY", html)
        self.assertIn("No retries", html)
        self.assertIn('id="transportSelect"', html)
        self.assertIn('id="gameOpenTerminal"', html)
        self.assertIn('id="setVgaColor"', html)
        self.assertNotIn("1 · Build Game", html)
        self.assertNotIn("2A · UART Load", html)
        self.assertNotIn("resident FPGA arcade", html)
        self.assertIn('id="vgaScreen"', html)
        self.assertIn("Capture VGA Snapshot", html)
        script = (REPO_ROOT / "tools" / "uart_ctrl" / "gui" / "app.js").read_text(
            encoding="utf-8"
        )
        self.assertIn('const GUI_STATE_SCHEMA = "frog.uart_gui.state.v2"', script)
        self.assertIn('post("/api/input/key"', script)
        self.assertIn('post("/api/input/text"', script)
        self.assertIn("event.repeat", script)
        self.assertIn("event.ctrlKey", script)
        self.assertIn("serverUsable", script)
        self.assertIn('operation.category !== "game-input"', script)
        self.assertIn("app.gamesSignature", script)
        self.assertIn('$("gameKeyCapture").onkeydown', script)
        self.assertIn('$("gameKeyCapture").onkeyup', script)
        self.assertIn('queueGameKey(normalized.wire, "press")', script)
        self.assertIn('queueGameKey(normalized.wire, "release")', script)
        self.assertIn('value === "space"', script)
        self.assertIn('enter: "enter"', script)
        self.assertIn('backspace: "backspace"', script)
        self.assertIn("deactivateGameKeyboard(false)", script)
        self.assertNotIn("document.onkeydown", script)
        self.assertNotIn("/api/arcade/command", script)
        self.assertNotIn("/api/terminal", script)


class LauncherContractTests(unittest.TestCase):
    def test_windows_double_click_launcher_delegates_to_canonical_wrapper(self) -> None:
        launcher = (REPO_ROOT / "run_gui.cmd").read_text(encoding="utf-8")
        self.assertIn('set "FROG_REPO=%~dp0"', launcher)
        self.assertIn(
            'call "%FROG_REPO%cfg\\bin\\frog-uart-gui.cmd" %*', launcher
        )
        self.assertIn("FROG_GUI_NO_PAUSE", launcher)
        self.assertNotIn("tools\\uart_ctrl\\uart_gui.py", launcher)

    def test_wiki_landing_page_advertises_double_click_launcher(self) -> None:
        landing = (REPO_ROOT / "wiki" / "README.md").read_text(encoding="utf-8")
        self.assertIn("Open The FPGA Control Center", landing)
        self.assertIn("run_gui.cmd", landing)
        self.assertIn("double-click", landing)


if __name__ == "__main__":
    unittest.main()
