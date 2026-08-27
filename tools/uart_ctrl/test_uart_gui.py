from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from tools.uart_ctrl import protocol, uart_ctrl, uart_gui
from tools.uart_ctrl.gui_controller import BusyError, GuiController, GuiError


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


class FakeTerminal:
    def __init__(self) -> None:
        self.closed = False
        self.output = bytearray(b"FROG ready\r\n")
        self.input = bytearray()

    def close(self) -> None:
        self.closed = True

    def read(self, size: int) -> bytes:
        if self.closed:
            return b""
        if self.output:
            chunk = self.output[:size]
            del self.output[:size]
            return bytes(chunk)
        time.sleep(0.002)
        return b""

    def write(self, data: bytes) -> None:
        if self.closed:
            raise uart_ctrl.TransportError("fake terminal is closed")
        self.input.extend(data)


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
        self.terminals: list[FakeTerminal] = []

        def transport_factory(port: str, baud: int, timeout: float) -> FakeTransport:
            transport = FakeTransport()
            self.transports.append(transport)
            return transport

        def terminal_factory(port: str, baud: int, timeout: float) -> FakeTerminal:
            terminal = FakeTerminal()
            self.terminals.append(terminal)
            return terminal

        self.builder_calls: list[tuple] = []

        def builder(*args: object, **kwargs: object) -> dict:
            self.builder_calls.append((args, kwargs))
            return {"ok": True, "target": "fake", "selector": args[0], "status": "success"}

        self.controller = GuiController(
            transport_factory=transport_factory,
            terminal_factory=terminal_factory,
            port_lister=lambda: [{"device": "COM_TEST", "description": "Mock FROG", "hwid": "FAKE"}],
            builder_actions={
                "build-software": builder,
                "full-compile": builder,
                "mif-reload": builder,
                "program-fpga": builder,
            },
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

    def test_board_refresh_auto_pauses_and_restores_unknown_cpu(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        packet_count = len(self.transports[-1].packets)
        self.controller.refresh_board()
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        packets = self.transports[-1].packets[packet_count:]
        self.assertEqual([protocol.Opcode(packet[2]) for packet in packets], [
            protocol.Opcode.HALT,
            protocol.Opcode.BURST_READ,
            protocol.Opcode.RESUME,
        ])
        self.assertEqual(self.controller.state()["cpu"]["state"], "running")

    def test_memory_actions_fail_before_transport_when_cpu_is_not_halted(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        transport = self.transports[-1]
        packet_count = len(transport.packets)
        self.controller.memory_read(0x20000038)
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "failed")
        self.assertEqual(operation["error"]["kind"], "invalid-state")
        self.assertEqual(len(transport.packets), packet_count)

    def test_vga_snapshot_halts_reads_exact_bytes_and_restores_running_state(self) -> None:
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
        self.assertEqual(protocol.Opcode(packets[0][2]), protocol.Opcode.HALT)
        self.assertEqual(protocol.Opcode(packets[-1][2]), protocol.Opcode.RESUME)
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
        self.assertTrue(state["vga"]["exact_raster"])

    def test_vga_snapshot_from_unknown_state_restores_cpu_running(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        transport = self.transports[-1]
        self.controller.refresh_vga()
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.assertEqual(self.controller.state()["cpu"]["state"], "running")
        self.assertEqual(protocol.Opcode(transport.packets[-1][2]), protocol.Opcode.RESUME)

    def test_play_game_reloads_registered_image_from_compatible_base(self) -> None:
        self.controller._programs = lambda: [
            {"selector": "frog-welcome", "full_compile_ready": True},
            {"selector": "snake-game", "full_compile_ready": False},
            {"selector": "tic-tac-toe", "full_compile_ready": False},
        ]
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
        self.assertEqual(first["result"]["deployment_sw9"], 0)
        self.assertEqual(first["result"]["application_uart_sw9"], 1)
        self.assertEqual(
            self.controller.state()["game_workflow"]["active_game"],
            "snake-game",
        )
        self.assertTrue(self.controller.state()["game_workflow"]["uses_mif_reload"])

        self.controller.play_game(
            "tic-tac-toe", port="COM_TEST", baud=115200, timeout=0.1
        )
        second = wait_operation(self.controller)
        self.assertEqual(second["status"], "passed")
        self.assertEqual(len(self.builder_calls), 4)
        self.assertEqual(
            self.controller.state()["game_workflow"]["active_game"],
            "tic-tac-toe",
        )
        self.assertNotIn(protocol.Opcode.WRITE, [
            protocol.Opcode(packet[2])
            for uart_transport in self.transports
            for packet in uart_transport.packets
        ])

    def test_failed_vga_snapshot_restores_known_running_state_without_retry(self) -> None:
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
        self.assertEqual(opcodes, [
            protocol.Opcode.HALT,
            protocol.Opcode.BURST_READ,
            protocol.Opcode.RESUME,
        ])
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

    def test_shutdown_releases_debug_and_terminal_resources(self) -> None:
        debug_transport = self.connect_and_halt()
        self.controller.shutdown()
        self.assertTrue(debug_transport.closed)
        self.assertEqual(self.controller.state()["connection"]["state"], "disconnected")

        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        self.controller.enter_terminal()
        wait_operation(self.controller)
        terminal = self.terminals[-1]
        self.controller.shutdown()
        self.assertTrue(terminal.closed)
        self.assertFalse(self.controller.state()["terminal"]["active"])

    def test_terminal_switch_uses_raw_terminal_backend(self) -> None:
        self.controller.connect("COM_TEST", 115200, 0.1)
        wait_operation(self.controller)
        debug_transport = self.transports[-1]
        self.controller.enter_terminal()
        operation = wait_operation(self.controller)
        self.assertEqual(operation["status"], "passed")
        time.sleep(0.02)
        state = self.controller.state()
        self.assertTrue(state["terminal"]["active"])
        self.assertIn("FROG ready", state["terminal"]["text"])
        self.assertTrue(debug_transport.closed)
        self.controller.terminal_send("hello\r")
        self.assertEqual(bytes(self.terminals[-1].input), b"hello\r")
        self.controller.exit_terminal()
        self.assertEqual(wait_operation(self.controller)["status"], "passed")
        self.assertEqual(self.controller.state()["connection"]["state"], "disconnected")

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

    def test_state_exposes_canonical_map_and_issue_164_notice(self) -> None:
        state = self.controller.state()
        addresses = {item["name"]: item["address"] for item in state["memory_map"]["known_addresses"]}
        self.assertEqual(addresses["ledr"], 0x20000038)
        self.assertEqual(state["memory_map"]["vga"]["columns"], 80)
        self.assertFalse(state["safety"]["automatic_retries"])
        self.assertIn("#164", state["safety"]["bulk_load_reliability"])
        self.assertEqual(
            {game["selector"] for game in state["games"]},
            {"fpga-demo", "snake-game", "dino-game", "tic-tac-toe"},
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
    @classmethod
    def setUpClass(cls) -> None:
        controller = GuiController(port_lister=lambda: [])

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
        self.assertIn("Issue #164", html)
        self.assertIn("FROG Games", html)
        self.assertIn("REGISTERED SOFTWARE", html)
        self.assertIn("SW · READ ONLY", html)
        self.assertIn("Issue #164 limitation", html)
        self.assertIn('id="gameOpenTerminal"', html)
        self.assertIn('id="setVgaColor"', html)
        self.assertIn("Only text entered in this box", html)
        self.assertNotIn("1 · Build Game", html)
        self.assertNotIn("2A · UART Load", html)
        self.assertNotIn("resident FPGA arcade", html)
        self.assertIn('id="vgaScreen"', html)
        self.assertIn("Capture VGA Snapshot", html)
        script = (REPO_ROOT / "tools" / "uart_ctrl" / "gui" / "app.js").read_text(
            encoding="utf-8"
        )
        self.assertIn("state.game_workflow.active_game || state.games[0]?.selector", script)
        self.assertNotIn("/api/arcade/command", script)


if __name__ == "__main__":
    unittest.main()
