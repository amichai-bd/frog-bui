"""Stateful controller for the local FROG FPGA Control Center.

The controller is deliberately UI-framework independent.  It reuses the UART
CLI planner, transport, response validation, memory-map model, and builder
entrypoints, while hosted tests inject fake transports and builder actions.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import platform
import re
import shutil
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

from tools.build import frog_builder, memory_map
from tools.uart_ctrl import uart_ctrl
from tools.uart_ctrl.protocol import OPCODE_NAMES, Opcode, ProtocolError, TargetStatusError


REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LIVE_INTERVAL_SECONDS = 2.0
MIN_LIVE_INTERVAL_SECONDS = 1.0
MAX_LIVE_INTERVAL_SECONDS = 30.0
MAX_LOG_ENTRIES = 500
MAX_RECENT_OPERATIONS = 20
MAX_TERMINAL_BYTES = 65536
VGA_FONT_BYTES = 256 * 16
ARCADE_SELECTOR = "frog-arcade"
ARCADE_COMMAND_FLAG = 0x80
ARCADE_GAMES = {
    "math": 1,
    "snake": 2,
    "runner": 3,
    "tic-tac-toe": 4,
}


def _configure_quartus_path() -> tuple[Optional[Path], str]:
    """Find a complete Quartus bin directory without bypassing the builder."""

    executable_suffix = ".exe" if platform.system() == "Windows" else ""
    required = tuple(
        f"quartus_{tool}{executable_suffix}" for tool in ("sh", "cdb", "asm", "pgm")
    )
    on_path = shutil.which("quartus_sh") or shutil.which("quartus_sh.exe")
    if on_path:
        on_path_bin = Path(on_path).resolve().parent
        if all((on_path_bin / name).is_file() for name in required):
            return on_path_bin, "PATH"

    candidates: list[tuple[Path, str]] = []
    explicit = os.environ.get("FROG_QUARTUS_BIN", "").strip()
    if explicit:
        candidates.append((Path(explicit), "FROG_QUARTUS_BIN"))
    root = os.environ.get("QUARTUS_ROOTDIR", "").strip()
    if root:
        candidates.extend((
            (Path(root) / "bin64", "QUARTUS_ROOTDIR"),
            (Path(root) / "bin", "QUARTUS_ROOTDIR"),
        ))
    if platform.system() == "Windows":
        for base in (Path("C:/altera_lite"), Path("C:/intelFPGA_lite")):
            if base.is_dir():
                for candidate in sorted(base.glob("*/quartus/bin64"), reverse=True):
                    candidates.append((candidate, "standard-install-discovery"))

    for candidate, source in candidates:
        if candidate.is_dir() and all((candidate / name).is_file() for name in required):
            os.environ["PATH"] = str(candidate) + os.pathsep + os.environ.get("PATH", "")
            return candidate.resolve(), source
    return None, "not-found"


def _load_vga_font_rows() -> bytes:
    source = REPO_ROOT / "src" / "sw" / "assets" / "frog_font_cp437.c"
    rows = bytearray()
    for match in re.finditer(r"0x([0-9a-fA-F]{8})u", source.read_text(encoding="utf-8")):
        rows.extend(int(match.group(1), 16).to_bytes(4, "little"))
        if len(rows) == VGA_FONT_BYTES:
            break
    if len(rows) != VGA_FONT_BYTES:
        raise GuiError(f"Expected {VGA_FONT_BYTES} CP437 font rows in {source}.")
    return bytes(rows)


class GuiError(RuntimeError):
    """An actionable control-center error."""

    kind = "gui-error"
    remediation = "Review the current connection and operation state, then try again."


class BusyError(GuiError):
    kind = "busy"
    remediation = "Wait for the active operation to finish before starting another action."


class StateError(GuiError):
    kind = "invalid-state"
    remediation = "Use the enabled controls for the current connection and CPU state."


class BuilderFlowError(GuiError):
    kind = "builder-error"

    def __init__(self, message: str, remediation: str) -> None:
        self.remediation = remediation
        super().__init__(message)


@dataclass
class OperationRecord:
    operation_id: str
    title: str
    category: str
    status: str = "running"
    started_at: str = field(default_factory=lambda: _now_iso())
    finished_at: Optional[str] = None
    progress: dict = field(default_factory=dict)
    result: Optional[dict] = None
    error: Optional[dict] = None

    def to_dict(self) -> dict:
        return {
            "id": self.operation_id,
            "title": self.title,
            "category": self.category,
            "status": self.status,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "progress": copy.deepcopy(self.progress),
            "result": copy.deepcopy(self.result),
            "error": copy.deepcopy(self.error),
        }


def _now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def _error_dict(exc: Exception, context: Optional[dict] = None) -> dict:
    result = {
        "kind": getattr(exc, "kind", "operational-error"),
        "message": str(exc),
        "remediation": getattr(
            exc,
            "remediation",
            "Inspect the operation details and retry explicitly after correcting the cause.",
        ),
        "automatic_retry": False,
    }
    if context:
        result["context"] = copy.deepcopy(context)
    return result


def _default_port_lister() -> list[dict]:
    try:
        from serial.tools import list_ports  # type: ignore
    except ImportError as exc:
        raise uart_ctrl.TransportError(
            "pyserial is not installed; run python -m pip install -r "
            "tools/uart_ctrl/requirements.txt"
        ) from exc
    return [
        {
            "device": item.device,
            "description": item.description or "Serial device",
            "hwid": item.hwid or "",
        }
        for item in list_ports.comports()
    ]


class GuiController:
    """Single-board, single-operation controller with mocked-test seams."""

    def __init__(
        self,
        *,
        transport_factory: Callable[[str, int, float], object] = uart_ctrl.SerialTransport,
        terminal_factory: Callable[[str, int, float], object] = uart_ctrl.SerialTerminal,
        port_lister: Callable[[], list[dict]] = _default_port_lister,
        builder_actions: Optional[dict[str, Callable[..., dict]]] = None,
    ) -> None:
        self._lock = threading.RLock()
        self._transport_factory = transport_factory
        self._terminal_factory = terminal_factory
        self._port_lister = port_lister
        self._builder_actions = builder_actions or {
            "build-software": frog_builder.run_software_image,
            "full-compile": frog_builder.run_quartus_full_compile,
            "mif-reload": frog_builder.run_mif_reload,
            "program-fpga": frog_builder.run_safe_program,
        }
        self._arcade_prepared = False
        self._arcade_active_game: Optional[str] = None
        self._memory_model = memory_map.load_repo_model(REPO_ROOT)
        quartus_bin, quartus_source = _configure_quartus_path()
        self._recommended_toolchain = (
            "wsl" if platform.system() == "Windows" and shutil.which("wsl.exe") else "native"
        )
        self._host = {
            "platform": platform.system(),
            "recommended_software_toolchain": self._recommended_toolchain,
            "wsl_available": shutil.which("wsl.exe") is not None,
            "quartus_available": quartus_bin is not None,
            "quartus_bin": str(quartus_bin) if quartus_bin else None,
            "quartus_source": quartus_source,
        }
        self._font_rows = _load_vga_font_rows()
        self._transport: Optional[object] = None
        self._terminal: Optional[object] = None
        self._terminal_stop = threading.Event()
        self._terminal_thread: Optional[threading.Thread] = None
        self._terminal_bytes = bytearray()
        self._terminal_sent = 0
        self._terminal_received = 0
        self._terminal_error: Optional[dict] = None
        self._operation: Optional[OperationRecord] = None
        self._recent: deque[dict] = deque(maxlen=MAX_RECENT_OPERATIONS)
        self._logs: deque[dict] = deque(maxlen=MAX_LOG_ENTRIES)
        self._ports: list[dict] = []
        self._port_error: Optional[dict] = None
        self._selected_port: Optional[str] = None
        self._baud = uart_ctrl.DEFAULT_BAUD
        self._timeout = uart_ctrl.DEFAULT_TIMEOUT_SECONDS
        self._connection_state = "disconnected"
        self._connection_error: Optional[dict] = None
        self._implementation_id: Optional[int] = None
        self._cpu_state = "unknown"
        self._cpu_state_basis = "No CPU control command has been acknowledged in this session."
        self._board = self._empty_board_state()
        self._vga = {
            "rows": [" " * self._vga_config()["columns"] for _ in range(self._vga_config()["rows"])],
            "updated_at": None,
            "available": False,
            "capture_cpu_state": None,
            "exact_raster": True,
        }
        self._live_enabled = False
        self._live_interval = DEFAULT_LIVE_INTERVAL_SECONDS
        self._live_stop = threading.Event()
        self._live_thread: Optional[threading.Thread] = None
        self._log("info", "system", "Control Center initialized; no hardware was opened.")

    # ----- public state -------------------------------------------------

    def refresh_ports(self) -> dict:
        try:
            ports = self._port_lister()
        except Exception as exc:
            with self._lock:
                self._ports = []
                self._port_error = _error_dict(exc)
            self._log("error", "connection", str(exc), details=self._port_error)
            return {"ports": [], "error": copy.deepcopy(self._port_error)}
        normalized = sorted(
            ({"device": str(p["device"]), "description": str(p.get("description", "")), "hwid": str(p.get("hwid", ""))} for p in ports),
            key=lambda item: item["device"].lower(),
        )
        with self._lock:
            self._ports = normalized
            self._port_error = None
            if self._selected_port is None and len(normalized) == 1:
                self._selected_port = normalized[0]["device"]
        self._log("info", "connection", f"Found {len(normalized)} serial port(s).")
        return {"ports": copy.deepcopy(normalized), "error": None}

    def state(self) -> dict:
        with self._lock:
            operation = self._operation.to_dict() if self._operation else None
            return {
                "schema": "frog.uart_gui.state.v1",
                "connection": {
                    "state": self._connection_state,
                    "port": self._selected_port,
                    "baud": self._baud,
                    "timeout_seconds": self._timeout,
                    "implementation_id": self._implementation_id,
                    "error": copy.deepcopy(self._connection_error),
                },
                "ports": copy.deepcopy(self._ports),
                "port_error": copy.deepcopy(self._port_error),
                "cpu": {"state": self._cpu_state, "basis": self._cpu_state_basis},
                "operation": operation,
                "busy": operation is not None and operation["status"] == "running",
                "board": copy.deepcopy(self._board),
                "vga": copy.deepcopy(self._vga),
                "host": copy.deepcopy(self._host),
                "games": self._games(),
                "arcade": self._arcade_state(),
                "live_update": {
                    "enabled": self._live_enabled,
                    "interval_seconds": self._live_interval,
                    "scope": "Board MMIO only; VGA is refreshed manually.",
                    "minimum_interval_seconds": MIN_LIVE_INTERVAL_SECONDS,
                },
                "programs": self._programs(),
                "memory_map": self._memory_map_view(),
                "terminal": {
                    "active": self._terminal is not None,
                    "text": bytes(self._terminal_bytes).decode("utf-8", errors="replace"),
                    "sent_bytes": self._terminal_sent,
                    "received_bytes": self._terminal_received,
                    "error": copy.deepcopy(self._terminal_error),
                },
                "recent_operations": copy.deepcopy(list(self._recent)),
                "logs": copy.deepcopy(list(self._logs)),
                "safety": {
                    "automatic_retries": False,
                    "bulk_load_reliability": "Issue #164 remains open; sustained physical loads are not claimed reliable.",
                    "polling": "Single-flight, minimum 1 s interval, suspended while another operation is active.",
                },
            }

    def vga_font(self) -> dict:
        return {
            "rows": list(self._font_rows),
            "glyphs": 256,
            "rows_per_glyph": 16,
            "bit_zero_is_leftmost": True,
            "sha256": hashlib.sha256(self._font_rows).hexdigest(),
        }

    def diagnostics(self) -> dict:
        snapshot = self.state()
        return {
            "schema": "frog.uart_gui.diagnostics.v1",
            "captured_at": _now_iso(),
            "platform": platform.platform(),
            "python": platform.python_version(),
            "memory_map_sha256": self._memory_model.canonical_sha256,
            "state": snapshot,
        }

    # ----- operation lifecycle -----------------------------------------

    def start_operation(
        self,
        title: str,
        category: str,
        action: Callable[[OperationRecord], dict],
        *,
        quiet: bool = False,
    ) -> dict:
        with self._lock:
            if self._operation is not None and self._operation.status == "running":
                raise BusyError(f"{self._operation.title} is already running")
            operation = OperationRecord(uuid.uuid4().hex, title, category)
            self._operation = operation
        if not quiet:
            self._log("info", category, f"Started: {title}")

        def worker() -> None:
            try:
                result = action(operation)
            except Exception as exc:
                context = operation.progress.get("failure_context") or operation.progress
                error = _error_dict(exc, context=context if context else None)
                with self._lock:
                    operation.status = "failed"
                    operation.error = error
                    operation.finished_at = _now_iso()
                    self._recent.appendleft(operation.to_dict())
                    if isinstance(exc, uart_ctrl.TransportError) or (
                        isinstance(exc, ProtocolError) and not isinstance(exc, TargetStatusError)
                    ):
                        self._drop_debug_connection(error)
                self._log("error", category, f"{title} failed: {exc}", details=error)
            else:
                with self._lock:
                    operation.status = "passed"
                    operation.result = copy.deepcopy(result)
                    operation.finished_at = _now_iso()
                    self._recent.appendleft(operation.to_dict())
                if not quiet:
                    self._log("success", category, f"Completed: {title}", details=result)

        thread = threading.Thread(target=worker, name=f"frog-gui-{category}", daemon=True)
        thread.start()
        return operation.to_dict()

    def clear_completed_operation(self) -> None:
        with self._lock:
            if self._operation is not None and self._operation.status != "running":
                self._operation = None

    # ----- connection and UART commands --------------------------------

    def connect(self, port: str, baud: int, timeout: float) -> dict:
        port = str(port).strip()
        if not port:
            raise GuiError("Select a serial port before connecting.")
        if baud <= 0 or timeout <= 0:
            raise GuiError("Baud and timeout must be greater than zero.")

        def action(operation: OperationRecord) -> dict:
            with self._lock:
                if self._terminal is not None:
                    raise StateError("Exit application terminal mode before connecting debug transport.")
                self._connection_state = "connecting"
                self._connection_error = None
                self._selected_port = port
                self._baud = int(baud)
                self._timeout = float(timeout)
            transport = self._transport_factory(port, int(baud), float(timeout))
            try:
                args = self._uart_args("ping", port=port, baud=baud, timeout=timeout)
                exchanges, _ = uart_ctrl.build_plan(args)
                responses = uart_ctrl.execute_plan_on_transport(exchanges, transport)
            except Exception:
                self._close_object(transport)
                raise
            implementation_id = responses[0]["data"]
            with self._lock:
                self._close_object(self._transport)
                self._transport = transport
                self._connection_state = "connected"
                self._implementation_id = implementation_id
                self._cpu_state = "unknown"
                self._cpu_state_basis = "Connected and ping acknowledged; CPU run/halt state is not encoded by ping."
            operation.progress = {"phase": "ping acknowledged", "implementation_id": implementation_id}
            return {"port": port, "implementation_id": implementation_id}

        return self.start_operation(f"Connect to {port}", "connection", action)

    def disconnect(self) -> dict:
        def action(operation: OperationRecord) -> dict:
            self.stop_live_update()
            with self._lock:
                self._stop_terminal_locked()
                self._close_object(self._transport)
                self._transport = None
                self._connection_state = "disconnected"
                self._connection_error = None
                self._implementation_id = None
                self._cpu_state = "unknown"
                self._cpu_state_basis = "Disconnected."
            operation.progress = {"phase": "serial port closed"}
            return {"disconnected": True}

        return self.start_operation("Disconnect", "connection", action)

    def ping(self) -> dict:
        def action(operation: OperationRecord) -> dict:
            responses = self._run_uart("ping")
            implementation_id = responses[0]["data"]
            with self._lock:
                self._implementation_id = implementation_id
            operation.progress = {"phase": "ping acknowledged", "implementation_id": implementation_id}
            return {"implementation_id": implementation_id}

        return self.start_operation("Ping FPGA", "uart", action)

    def cpu_command(self, command: str) -> dict:
        if command not in {"halt", "reset-pc", "resume"}:
            raise GuiError(f"Unsupported CPU command: {command}")

        def action(operation: OperationRecord) -> dict:
            self._run_uart(command)
            with self._lock:
                if command == "halt":
                    self._cpu_state = "halted"
                    self._cpu_state_basis = "The target acknowledged the latest Halt command."
                elif command == "resume":
                    self._cpu_state = "running"
                    self._cpu_state_basis = "The target acknowledged the latest Resume command."
                else:
                    self._cpu_state = "halted"
                    self._cpu_state_basis = "Reset PC was acknowledged while the CPU remained halted."
            operation.progress = {"phase": f"{command} acknowledged"}
            return {"command": command, "cpu_state": self._cpu_state}

        return self.start_operation(command.replace("-", " ").title(), "cpu", action)

    def memory_read(self, address: int, byte_enable: int = 0xF) -> dict:
        def action(operation: OperationRecord) -> dict:
            self._require_halted("Memory/MMIO read")
            responses = self._run_uart("read", [str(address), "--byte-enable", str(byte_enable)])
            value = responses[0]["data"]
            operation.progress = {"phase": "read acknowledged", "address": address, "value": value}
            return {"address": address, "data": value, "byte_enable": byte_enable}

        return self.start_operation(f"Read 0x{address:08x}", "memory", action)

    def memory_write(self, address: int, data: int, byte_enable: int = 0xF) -> dict:
        def action(operation: OperationRecord) -> dict:
            self._require_halted("Memory/MMIO write")
            responses = self._run_uart(
                "write", [str(address), str(data), "--byte-enable", str(byte_enable)]
            )
            operation.progress = {"phase": "write acknowledged", "address": address, "value": data}
            return {
                "address": address,
                "data": data,
                "byte_enable": byte_enable,
                "status": responses[0]["status"]["name"],
            }

        return self.start_operation(f"Write 0x{address:08x}", "memory-write", action)

    # ----- board and VGA ------------------------------------------------

    def refresh_board(self, *, quiet: bool = False) -> dict:
        return self.start_operation(
            "Refresh board state", "board", self._refresh_board_action, quiet=quiet
        )

    def _refresh_board_action(self, operation: OperationRecord) -> dict:
        return self._while_cpu_paused(
            operation, "Board refresh", lambda: self._read_board_snapshot(operation)
        )

    def _read_board_snapshot(self, operation: OperationRecord) -> dict:
        board_cfg = self._memory_model.registers["board"]
        mmio_base = self._memory_model.region(board_cfg["base_region"]).base
        offsets = board_cfg["offsets"]
        start = mmio_base + offsets["hex0"]
        names = ["hex0", "hex1", "hex2", "hex3", "hex4", "hex5", "ledr", "switches", "keys", "vga_text_color", "vga_status"]
        responses = self._run_uart("burst-read", [str(start), str(len(names))])
        values = {name: responses[index]["data"] for index, name in enumerate(names)}
        snapshot = {
            "available": True,
            "updated_at": _now_iso(),
            "hex": [values[f"hex{i}"] & 0xFF for i in range(6)],
            "ledr": values["ledr"] & int(board_cfg["read_masks"]["ledr"]),
            "switches": values["switches"] & int(board_cfg["read_masks"]["switches"]),
            "keys": values["keys"] & int(board_cfg["read_masks"]["keys"]),
            "vga_text_color": values["vga_text_color"] & int(board_cfg["read_masks"]["vga_text_color"]),
            "vga_status": values["vga_status"] & int(board_cfg["read_masks"]["vga_status"]),
        }
        with self._lock:
            self._board = snapshot
        operation.progress = {"phase": "board MMIO read", "registers": len(names)}
        return copy.deepcopy(snapshot)

    def write_board_register(self, name: str, value: int) -> dict:
        board = self._memory_model.registers["board"]
        legal = {"hex0", "hex1", "hex2", "hex3", "hex4", "hex5", "ledr", "vga_text_color"}
        if name not in legal:
            raise GuiError(f"Board register {name!r} is not a supported writable control.")
        mask_name = "hex0_hex5" if name.startswith("hex") else name
        mask = int(board["write_masks"][mask_name])
        if value & ~mask:
            raise GuiError(f"{name} value 0x{value:x} sets bits outside writable mask 0x{mask:x}")
        with self._lock:
            arcade_prepared = self._arcade_prepared
        if arcade_prepared and name == "hex5" and value & ARCADE_COMMAND_FLAG:
            raise GuiError(
                "HEX5 decimal-point bit is reserved for resident arcade commands. "
                "Use the novice 0-F/blank presets or stop/reprogram the arcade first."
            )
        address = self._memory_model.region(board["base_region"]).base + int(board["offsets"][name])

        def action(operation: OperationRecord) -> dict:
            def write() -> dict:
                self._run_uart("write", [str(address), str(value)])
                with self._lock:
                    if self._board["available"]:
                        if name.startswith("hex"):
                            self._board["hex"][int(name[-1])] = value
                        else:
                            self._board[name] = value
                        self._board["updated_at"] = _now_iso()
                return {"register": name, "address": address, "value": value}

            result = self._while_cpu_paused(operation, "Board write", write)
            operation.progress = {"phase": "board write acknowledged", "register": name, "value": value}
            return result

        return self.start_operation(f"Set {name.upper()}", "board-write", action)

    def refresh_vga(self) -> dict:
        def action(operation: OperationRecord) -> dict:
            self._require_debug_connection()
            with self._lock:
                prior_cpu_state = self._cpu_state
            auto_halted = prior_cpu_state != "halted"
            if auto_halted:
                operation.progress = {
                    "phase": "halting CPU for an explicit VGA snapshot",
                    "percent": 1,
                }
                self._run_uart("halt")
                with self._lock:
                    self._cpu_state = "halted"
                    self._cpu_state_basis = (
                        "VGA Snapshot explicitly halted the CPU before reading display memory."
                    )
            try:
                operation.progress = {"phase": "capturing board color and I/O", "percent": 2}
                self._read_board_snapshot(operation)
                vga = self._vga_config()
                text_base = self._memory_model.region("vga_text").base
                font_base = self._memory_model.region("vga_font").base
                byte_count = vga["columns"] * vga["rows"]
                text_word_count = (byte_count + 3) // 4
                font_word_count = VGA_FONT_BYTES // 4
                total_words = text_word_count + font_word_count
                planner = uart_ctrl.Planner()
                completed_words = 0
                for base, word_count in (
                    (text_base, text_word_count),
                    (font_base, font_word_count),
                ):
                    for offset in range(0, word_count, 16):
                        count = min(16, word_count - offset)
                        planner.add(
                            Opcode.BURST_READ,
                            address=base + offset * 4,
                            byte_enable=0xF,
                            burst_length=count,
                            response_count=count,
                        )

                def progress(event: dict) -> None:
                    nonlocal completed_words
                    if event["state"] == "response":
                        completed_words += 1
                    reading_font = completed_words > text_word_count
                    operation.progress = {
                        "phase": "reading VGA font" if reading_font else "reading VGA text",
                        "completed_words": completed_words,
                        "total_words": total_words,
                        "percent": round(3 + completed_words * 94 / total_words, 1),
                    }

                responses = self._run_exchanges(planner.exchanges, progress=progress)
                raw_words = b"".join(
                    int(response["data"]).to_bytes(4, "little") for response in responses
                )
                raw = raw_words[:byte_count]
                font_rows = raw_words[
                    text_word_count * 4:text_word_count * 4 + VGA_FONT_BYTES
                ]
                display = "".join(
                    chr(value) if value == 32 or 33 <= value <= 126 else "·" for value in raw
                )
                rows = [
                    display[index:index + vga["columns"]]
                    for index in range(0, byte_count, vga["columns"])
                ]
                snapshot = {
                    "rows": rows,
                    "codes": list(raw),
                    "font_rows": list(font_rows),
                    "font_sha256": hashlib.sha256(font_rows).hexdigest(),
                    "updated_at": _now_iso(),
                    "available": True,
                    "capture_cpu_state": "halted",
                    "exact_raster": True,
                }
                with self._lock:
                    self._vga = snapshot
            except Exception as capture_error:
                if auto_halted:
                    operation.progress = {
                        "phase": "restoring CPU after failed VGA capture",
                        "failure_context": {
                            "capture_error": str(capture_error),
                            "restore_attempted": True,
                        },
                    }
                    try:
                        self._run_uart("resume")
                    except Exception as restore_error:
                        with self._lock:
                            self._cpu_state = "unknown"
                            self._cpu_state_basis = (
                                "VGA capture and the one-shot CPU restore both failed; "
                                "reconnect and establish target state explicitly."
                            )
                        operation.progress["failure_context"]["restore_error"] = str(restore_error)
                        raise restore_error from capture_error
                    with self._lock:
                        self._cpu_state = "running"
                        self._cpu_state_basis = (
                            "VGA Snapshot restored the previously acknowledged running state "
                            "after capture failed."
                        )
                raise
            if auto_halted:
                operation.progress = {"phase": "resuming prior CPU run state", "percent": 99}
                self._run_uart("resume")
                with self._lock:
                    self._cpu_state = "running"
                    self._cpu_state_basis = (
                        "VGA Snapshot restored the previously acknowledged running state."
                    )
            return {
                "characters": byte_count,
                "font_bytes": len(font_rows),
                "rows": vga["rows"],
                "columns": vga["columns"],
                "prior_cpu_state": prior_cpu_state,
                "final_cpu_state": self._cpu_state,
                "exact_memory_snapshot": True,
            }

        return self.start_operation("Refresh VGA text", "vga", action)

    # ----- live update --------------------------------------------------

    def start_live_update(self, interval_seconds: float) -> dict:
        interval = float(interval_seconds)
        if not MIN_LIVE_INTERVAL_SECONDS <= interval <= MAX_LIVE_INTERVAL_SECONDS:
            raise GuiError(
                f"Live interval must be between {MIN_LIVE_INTERVAL_SECONDS:g} and {MAX_LIVE_INTERVAL_SECONDS:g} seconds."
            )
        self._require_halted("Live Update")
        with self._lock:
            self._live_interval = interval
            if self._live_enabled:
                return {"enabled": True, "interval_seconds": interval}
            self._live_enabled = True
            self._live_stop.clear()

        def loop() -> None:
            self._log("info", "live", f"Live Update started at {interval:g} s; VGA remains manual.")
            while not self._live_stop.wait(interval):
                with self._lock:
                    eligible = (
                        self._live_enabled
                        and self._transport is not None
                        and self._cpu_state == "halted"
                        and (self._operation is None or self._operation.status != "running")
                    )
                if not eligible:
                    continue
                try:
                    started = self.refresh_board(quiet=True)
                except BusyError:
                    continue
                except Exception as exc:
                    self._log("error", "live", f"Live Update stopped: {exc}", details=_error_dict(exc))
                    with self._lock:
                        self._live_enabled = False
                    return
                while not self._live_stop.wait(0.05):
                    with self._lock:
                        current = self._operation
                        if current is None or current.operation_id != started["id"]:
                            break
                        status = current.status
                        error = copy.deepcopy(current.error)
                    if status == "running":
                        continue
                    if status == "failed":
                        with self._lock:
                            self._live_enabled = False
                            self._live_stop.set()
                        self._log(
                            "error",
                            "live",
                            "Live Update stopped after the board refresh failed.",
                            details=error,
                        )
                        return
                    break
            self._log("info", "live", "Live Update stopped.")

        self._live_thread = threading.Thread(target=loop, name="frog-gui-live", daemon=True)
        self._live_thread.start()
        return {"enabled": True, "interval_seconds": interval}

    def stop_live_update(self) -> dict:
        with self._lock:
            was_enabled = self._live_enabled
            self._live_enabled = False
            self._live_stop.set()
        return {"enabled": False, "was_enabled": was_enabled}

    # ----- programs and FPGA flows -------------------------------------

    def play_game(
        self,
        game: str,
        *,
        port: str,
        baud: int,
        timeout: float,
        toolchain: str = "auto",
    ) -> dict:
        if game not in ARCADE_GAMES:
            raise GuiError(f"Unknown arcade game: {game}")
        if toolchain == "auto":
            toolchain = self._recommended_toolchain
        if toolchain not in {"native", "wsl"}:
            raise GuiError("Software toolchain must be auto, native, or wsl.")

        def action(operation: OperationRecord) -> dict:
            setup = "instant-switch"
            if not self._arcade_prepared:
                setup = "cached-program"
                programs = {item["selector"]: item for item in self._programs()}
                arcade = programs[ARCADE_SELECTOR]
                if not arcade["full_compile_ready"]:
                    setup = "one-time-full-compile"
                    operation.progress = {
                        "phase": "one-time arcade FPGA preparation",
                        "detail": "Building all four games into one reusable FPGA image. Later launches skip this compile.",
                        "selector": ARCADE_SELECTOR,
                    }
                    self._execute_builder("full-compile", ARCADE_SELECTOR, toolchain)
                operation.progress = {
                    "phase": "programming resident arcade",
                    "detail": "Loading the validated cached arcade SOF onto the DE10-Lite.",
                    "selector": ARCADE_SELECTOR,
                }
                self._prepare_for_programming()
                self._execute_builder("program-fpga", ARCADE_SELECTOR, toolchain)
                with self._lock:
                    self._cpu_state = "running"
                    self._cpu_state_basis = "Resident arcade started from FPGA configuration reset."
                    self._board = self._empty_board_state()
                    self._vga["available"] = False
                self._connect_now(port, baud, timeout)
                self._arcade_prepared = True
            else:
                self._require_debug_connection()

            operation.progress = {
                "phase": f"starting {game}",
                "detail": "Sending one sparse resident-arcade command; no rebuild or MIF reload.",
            }
            self._send_arcade_command(ARCADE_GAMES[game])
            self._arcade_active_game = game
            return {
                "game": game,
                "setup": setup,
                "resident_selector": ARCADE_SELECTOR,
                "ready_to_play": True,
                "sw9_required": False,
            }

        return self.start_operation(f"Play {game.replace('-', ' ').title()}", "arcade", action)

    def arcade_command(self, key: str) -> dict:
        value = str(key)
        if len(value) != 1 or ord(value) > 0x7F:
            raise GuiError("Arcade controls send exactly one ASCII key.")

        def action(operation: OperationRecord) -> dict:
            if not self._arcade_prepared:
                raise StateError("Choose a game with its Play button before using the controller.")
            self._send_arcade_command(ord(value))
            operation.progress = {"phase": "game control acknowledged", "key": repr(value)}
            return {"key": value, "game": self._arcade_active_game}

        return self.start_operation(f"Game key {repr(value)}", "arcade-control", action, quiet=True)

    def builder_flow(self, action_name: str, selector: str, toolchain: str = "auto") -> dict:
        if selector not in frog_builder.SOFTWARE_IMAGE_SELECTORS:
            raise GuiError(f"Unknown registered software selector: {selector}")
        if action_name not in self._builder_actions:
            raise GuiError(f"Unsupported builder action: {action_name}")
        if toolchain == "auto":
            toolchain = self._recommended_toolchain
        if toolchain not in {"native", "wsl"}:
            raise GuiError("Software toolchain must be auto, native, or wsl.")

        titles = {
            "build-software": "Build software image",
            "full-compile": "Full FPGA compile",
            "mif-reload": "MIF reload",
            "program-fpga": "Program FPGA safely",
        }

        def action(operation: OperationRecord) -> dict:
            operation.progress = {
                "phase": "builder running",
                "selector": selector,
                "detail": "The repository-owned builder validates inputs and artifacts.",
            }
            if action_name == "program-fpga":
                self._prepare_for_programming()
            report = self._execute_builder(action_name, selector, toolchain)
            operation.progress = {"phase": "builder report passed", "selector": selector, "percent": 100}
            with self._lock:
                if action_name == "program-fpga":
                    self._cpu_state = "unknown"
                    self._cpu_state_basis = "FPGA was reprogrammed; reconnect/ping and issue CPU controls to establish state."
                    self._board = self._empty_board_state()
                    self._vga["available"] = False
                    self._arcade_prepared = False
                    self._arcade_active_game = None
            return self._builder_report_summary(report)

        return self.start_operation(f"{titles[action_name]}: {selector}", "builder", action)

    def load_image(self, selector: str) -> dict:
        if selector not in frog_builder.SOFTWARE_IMAGE_SELECTORS:
            raise GuiError(f"Unknown registered software selector: {selector}")
        manifest = REPO_ROOT / "workdir" / "build" / "software_images" / selector / f"{selector}.image.json"

        def action(operation: OperationRecord) -> dict:
            self._require_debug_connection()
            args = self._uart_args(
                "load-image", ["--image-manifest", str(manifest)]
            )
            exchanges, diagnostics = uart_ctrl.build_plan(args)
            region_totals: dict[str, int] = {}
            for exchange in exchanges:
                if exchange.request.opcode == Opcode.LOAD_IMAGE:
                    name = self._region_name(exchange.request.address)
                    region_totals[name] = region_totals.get(name, 0) + 1
            region_done = {name: 0 for name in region_totals}
            completed = 0
            total = len(exchanges)

            def progress(event: dict) -> None:
                nonlocal completed
                request = event["request"]
                opcode_name = request["opcode"]["name"]
                address = int(request["address"])
                region = self._region_name(address) if opcode_name == "load-image" else None
                if event["state"] == "started":
                    context = {
                        "phase": opcode_name,
                        "exchange": event["exchange_index"],
                        "total_exchanges": total,
                    }
                    if region is not None:
                        context.update({
                            "region": region,
                            "word": region_done[region] + 1,
                            "region_total": region_totals[region],
                            "address": address,
                        })
                    operation.progress = {**operation.progress, "failure_context": context}
                elif event["state"] == "completed":
                    completed += 1
                    if region is not None:
                        region_done[region] += 1
                    operation.progress = {
                        "phase": opcode_name,
                        "completed_exchanges": completed,
                        "total_exchanges": total,
                        "percent": round(completed * 100 / total, 1),
                        "regions": {
                            name: {"completed": region_done[name], "total": region_totals[name]}
                            for name in region_totals
                        },
                        "failure_context": operation.progress.get("failure_context"),
                        "no_automatic_retry": True,
                    }

            try:
                responses = self._run_exchanges(exchanges, progress=progress)
            except Exception:
                with self._lock:
                    self._cpu_state = "unknown"
                    self._cpu_state_basis = (
                        "UART Load failed after its Halt phase; memory may be partial and CPU state "
                        "must be recovered explicitly. No write was retried."
                    )
                raise
            with self._lock:
                self._cpu_state = "running"
                self._cpu_state_basis = "Load Image halt/reset/resume sequence completed with every acknowledgement validated."
            operation.progress = {
                **operation.progress,
                "phase": "complete",
                "percent": 100,
                "failure_context": None,
            }
            return {
                "selector": selector,
                "manifest": str(manifest.relative_to(REPO_ROOT)),
                "responses": len(responses),
                "diagnostics": diagnostics,
                "reliability_notice": "Issue #164 remains open; this result covers this attempt only.",
            }

        return self.start_operation(f"UART Load: {selector}", "uart-load", action)

    # ----- application terminal ----------------------------------------

    def enter_terminal(self) -> dict:
        def action(operation: OperationRecord) -> dict:
            self.stop_live_update()
            with self._lock:
                if self._terminal is not None:
                    raise StateError("Application terminal mode is already active.")
                if not self._selected_port or self._transport is None:
                    raise StateError("Select and connect a serial port before entering terminal mode.")
                port, baud, timeout = self._selected_port, self._baud, self._timeout
                self._close_object(self._transport)
                self._transport = None
                self._connection_state = "terminal"
                self._implementation_id = None
            terminal = self._terminal_factory(port, baud, timeout)
            with self._lock:
                self._terminal = terminal
                self._terminal_stop.clear()
                self._terminal_error = None
                self._cpu_state = "running"
                self._cpu_state_basis = "Application terminal mode does not expose packet-debug CPU state; running is expected."
            self._start_terminal_reader()
            operation.progress = {"phase": "raw terminal open", "port": port}
            return {"port": port, "mode": "raw-application-uart", "debug_packets": False}

        return self.start_operation("Enter application terminal", "terminal", action)

    def exit_terminal(self) -> dict:
        def action(operation: OperationRecord) -> dict:
            with self._lock:
                self._stop_terminal_locked()
                self._connection_state = "disconnected"
                self._connection_error = None
                self._cpu_state = "unknown"
                self._cpu_state_basis = "Terminal closed; set SW9=0 while idle, then reconnect debug transport."
            operation.progress = {"phase": "terminal closed"}
            return {"terminal_active": False, "reconnect_required": True}

        return self.start_operation("Exit application terminal", "terminal", action)

    def terminal_send(self, text: str) -> dict:
        data = str(text).encode("utf-8")
        if not data:
            return {"sent": 0}
        with self._lock:
            if self._terminal is None:
                raise StateError("Application terminal mode is not active.")
            terminal = self._terminal
        terminal.write(data)
        with self._lock:
            self._terminal_sent += len(data)
        return {"sent": len(data)}

    def clear_terminal(self) -> dict:
        with self._lock:
            self._terminal_bytes.clear()
        return {"cleared": True}

    # ----- logs ---------------------------------------------------------

    def clear_logs(self) -> dict:
        with self._lock:
            self._logs.clear()
        self._log("info", "system", "Log cleared.")
        return {"cleared": True}

    def shutdown(self) -> None:
        """Synchronously release local resources when the GUI server exits."""

        self.stop_live_update()
        with self._lock:
            self._stop_terminal_locked()
            self._close_object(self._transport)
            self._transport = None
            self._connection_state = "disconnected"
            self._connection_error = None
            self._implementation_id = None
            self._cpu_state = "unknown"
            self._cpu_state_basis = "Control Center stopped; serial resources were released."

    # ----- helpers ------------------------------------------------------

    def _while_cpu_paused(
        self,
        operation: OperationRecord,
        label: str,
        action: Callable[[], dict],
        *,
        resume_if_already_halted: bool = False,
    ) -> dict:
        """Run one explicit debug action and never strand an auto-halted CPU."""

        self._require_debug_connection()
        with self._lock:
            prior_state = self._cpu_state
        auto_halted = prior_state != "halted"
        if auto_halted:
            operation.progress = {"phase": f"pausing CPU for {label.lower()}"}
            self._run_uart("halt")
            with self._lock:
                self._cpu_state = "halted"
                self._cpu_state_basis = f"{label} temporarily paused the CPU."
        try:
            result = action()
        except Exception as action_error:
            if auto_halted or resume_if_already_halted:
                operation.progress = {
                    "phase": f"restoring CPU after failed {label.lower()}",
                    "failure_context": {
                        "action_error": str(action_error),
                        "restore_attempted": True,
                    },
                }
                try:
                    self._run_uart("resume")
                except Exception as restore_error:
                    with self._lock:
                        self._cpu_state = "unknown"
                        self._cpu_state_basis = (
                            f"{label} and its one-shot CPU restore both failed; reconnect explicitly."
                        )
                    operation.progress["failure_context"]["restore_error"] = str(restore_error)
                    raise restore_error from action_error
                with self._lock:
                    self._cpu_state = "running"
                    self._cpu_state_basis = f"{label} restored CPU execution after the action failed."
            raise
        if auto_halted or resume_if_already_halted:
            operation.progress = {"phase": f"restoring CPU after {label.lower()}"}
            self._run_uart("resume")
            with self._lock:
                self._cpu_state = "running"
                self._cpu_state_basis = f"{label} completed and restored CPU execution."
        return result

    def _send_arcade_command(self, command: int) -> None:
        operation = self._operation
        if operation is None:
            raise StateError("Arcade command has no active operation.")
        board = self._memory_model.registers["board"]
        base = self._memory_model.region(board["base_region"]).base
        command_address = base + int(board["offsets"]["hex5"])
        encoded = ARCADE_COMMAND_FLAG | (command & 0x7F)

        def write() -> dict:
            self._run_uart("write", [str(command_address), str(encoded)])
            return {
                "command_address": command_address,
                "command": command & 0xFF,
                "encoded": encoded,
            }

        self._while_cpu_paused(
            operation,
            "Arcade command",
            write,
            resume_if_already_halted=True,
        )

    def _prepare_for_programming(self) -> None:
        self.stop_live_update()
        with self._lock:
            if self._terminal is not None:
                raise StateError("Exit application terminal mode before programming the FPGA.")
            self._close_object(self._transport)
            self._transport = None
            self._connection_state = "disconnected"
            self._implementation_id = None
            self._cpu_state = "unknown"
            self._cpu_state_basis = "UART closed before FPGA programming."

    def _execute_builder(self, action_name: str, selector: str, toolchain: str) -> dict:
        function = self._builder_actions[action_name]
        try:
            if action_name == "build-software":
                report = function(selector, dry_run=False, toolchain_backend=toolchain)
            elif action_name in {"full-compile", "mif-reload"}:
                report = function(selector, dry_run=False, software_toolchain=toolchain)
            else:
                report = function(selector, dry_run=False, artifact_flow="auto")
        except Exception as exc:
            message = str(exc)
            if "toolchain" in message.lower() or "gcc" in message.lower():
                remediation = (
                    "Use Software toolchain: Auto/WSL on Windows. In WSL install "
                    "gcc-riscv64-unknown-elf and binutils-riscv64-unknown-elf."
                )
            elif "quartus" in message.lower() and not self._host["quartus_available"]:
                remediation = (
                    "Install Quartus Programmer/Prime or set FROG_QUARTUS_BIN to its bin64 directory."
                )
            else:
                remediation = "Inspect the named builder prerequisite/report and correct it before retrying."
            raise BuilderFlowError(message, remediation) from exc
        if not report.get("ok"):
            raise BuilderFlowError(
                str(report.get("error") or report.get("reason") or "Builder flow failed."),
                str(report.get("remediation") or "Inspect the builder report under workdir/."),
            )
        return report

    def _connect_now(self, port: str, baud: int, timeout: float) -> dict:
        selected = str(port or self._selected_port or "").strip()
        if not selected:
            ports = self._port_lister()
            if len(ports) == 1:
                selected = str(ports[0]["device"])
        if not selected:
            raise StateError("Select the board serial port before pressing Play.")
        transport = self._transport_factory(selected, int(baud), float(timeout))
        try:
            args = self._uart_args("ping", port=selected, baud=baud, timeout=timeout)
            exchanges, _ = uart_ctrl.build_plan(args)
            responses = uart_ctrl.execute_plan_on_transport(exchanges, transport)
        except Exception:
            self._close_object(transport)
            raise
        with self._lock:
            self._close_object(self._transport)
            self._transport = transport
            self._selected_port = selected
            self._baud = int(baud)
            self._timeout = float(timeout)
            self._connection_state = "connected"
            self._connection_error = None
            self._implementation_id = responses[0]["data"]
            self._cpu_state = "running"
            self._cpu_state_basis = "Resident arcade was programmed and pinged while running."
        return {"port": selected, "implementation_id": responses[0]["data"]}

    def _arcade_state(self) -> dict:
        full_report = (
            REPO_ROOT / "workdir" / "fpga" / "rv_cpu" / "de10_lite" /
            ARCADE_SELECTOR / "quartus_full_compile" / "reports" /
            "quartus_full_compile.json"
        )
        cached = self._successful_report(full_report, ARCADE_SELECTOR)
        return {
            "selector": ARCADE_SELECTOR,
            "prepared_session": self._arcade_prepared,
            "active_game": self._arcade_active_game,
            "cached_fpga_image": cached,
            "next_play": "instant game switch" if self._arcade_prepared else (
                "program cached arcade (~5 seconds)" if cached else
                "one-time full FPGA preparation (several minutes)"
            ),
            "uses_mif_reload": False,
            "sw9_required": False,
        }

    def _uart_args(
        self,
        command: str,
        extra: Optional[list[str]] = None,
        *,
        port: Optional[str] = None,
        baud: Optional[int] = None,
        timeout: Optional[float] = None,
    ) -> argparse.Namespace:
        with self._lock:
            selected_port = port or self._selected_port
            selected_baud = int(baud or self._baud)
            selected_timeout = float(timeout or self._timeout)
        arguments = [
            "--port", str(selected_port),
            "--baud", str(selected_baud),
            "--timeout", str(selected_timeout),
            command,
            *(extra or []),
        ]
        return uart_ctrl.build_parser().parse_args(arguments)

    def _run_uart(self, command: str, extra: Optional[list[str]] = None) -> list[dict]:
        self._require_debug_connection()
        args = self._uart_args(command, extra)
        exchanges, _ = uart_ctrl.build_plan(args)
        return self._run_exchanges(exchanges)

    def _run_exchanges(
        self,
        exchanges: list[uart_ctrl.PlannedExchange],
        *,
        progress: Optional[Callable[[dict], None]] = None,
    ) -> list[dict]:
        with self._lock:
            transport = self._transport
        if transport is None:
            raise StateError("Connect the UART debug transport before running this action.")
        return uart_ctrl.execute_plan_on_transport(exchanges, transport, progress=progress)

    def _require_debug_connection(self) -> None:
        with self._lock:
            if self._transport is None or self._connection_state != "connected":
                raise StateError("Connect and ping the UART debug transport first.")

    def _require_halted(self, action: str) -> None:
        self._require_debug_connection()
        with self._lock:
            if self._cpu_state != "halted":
                raise StateError(
                    f"{action} requires a CPU Halt acknowledgement; polling never halts the CPU implicitly."
                )

    def _drop_debug_connection(self, error: dict) -> None:
        self._close_object(self._transport)
        self._transport = None
        self._connection_state = "error"
        self._connection_error = copy.deepcopy(error)
        self._implementation_id = None
        self._cpu_state = "unknown"
        self._cpu_state_basis = "Transport/protocol failure made the session uncertain; reconnect explicitly."
        self._live_enabled = False
        self._live_stop.set()

    @staticmethod
    def _close_object(value: Optional[object]) -> None:
        if value is None:
            return
        close = getattr(value, "close", None)
        if callable(close):
            close()
            return
        exit_method = getattr(value, "__exit__", None)
        if callable(exit_method):
            exit_method(None, None, None)

    def _start_terminal_reader(self) -> None:
        def reader() -> None:
            while not self._terminal_stop.is_set():
                with self._lock:
                    terminal = self._terminal
                if terminal is None:
                    return
                try:
                    chunk = terminal.read(256)
                except Exception as exc:
                    error = _error_dict(exc)
                    with self._lock:
                        self._terminal_error = error
                        self._stop_terminal_locked()
                        self._connection_state = "error"
                        self._connection_error = error
                    self._log("error", "terminal", f"Terminal read failed: {exc}", details=error)
                    return
                if chunk:
                    with self._lock:
                        self._terminal_bytes.extend(chunk)
                        if len(self._terminal_bytes) > MAX_TERMINAL_BYTES:
                            del self._terminal_bytes[:-MAX_TERMINAL_BYTES]
                        self._terminal_received += len(chunk)

        self._terminal_thread = threading.Thread(target=reader, name="frog-gui-terminal", daemon=True)
        self._terminal_thread.start()

    def _stop_terminal_locked(self) -> None:
        self._terminal_stop.set()
        self._close_object(self._terminal)
        self._terminal = None

    def _log(self, level: str, category: str, message: str, *, details: Optional[dict] = None) -> None:
        entry = {
            "timestamp": _now_iso(),
            "level": level,
            "category": category,
            "message": message,
        }
        if details is not None:
            entry["details"] = copy.deepcopy(details)
        with self._lock:
            self._logs.appendleft(entry)

    def _programs(self) -> list[dict]:
        result = []
        for selector in sorted(frog_builder.SOFTWARE_IMAGE_SELECTORS):
            generated = REPO_ROOT / "workdir" / "build" / "software_images" / selector / f"{selector}.image.json"
            full_report = (
                REPO_ROOT / "workdir" / "fpga" / "rv_cpu" / "de10_lite" /
                selector / "quartus_full_compile" / "reports" / "quartus_full_compile.json"
            )
            reload_report = (
                REPO_ROOT / "workdir" / "fpga" / "rv_cpu" / "de10_lite" /
                selector / "mif_reload" / "reports" / "mif_reload.json"
            )
            manifest_path = REPO_ROOT / frog_builder.SOFTWARE_IMAGE_SELECTORS[selector]["manifest"]
            try:
                description = str(json.loads(manifest_path.read_text(encoding="utf-8")).get("description", ""))
            except (OSError, ValueError):
                description = "Registered FROG software image."
            image_ready = self._artifact_is_current(generated, selector)
            full_ready = self._successful_report(full_report, selector)
            reload_ready = self._successful_report(reload_report, selector)
            result.append({
                "selector": selector,
                "source_manifest": frog_builder.SOFTWARE_IMAGE_SELECTORS[selector]["manifest"],
                "generated_manifest": str(generated.relative_to(REPO_ROOT)),
                "image_ready": image_ready,
                "default_fpga_image": selector == "frog-welcome",
                "description": description,
                "game": selector in {
                    "frog-arcade", "fpga-demo", "snake-game", "dino-game", "tic-tac-toe"
                },
                "full_compile_ready": full_ready,
                "mif_reload_ready": reload_ready,
                "program_ready": full_ready or reload_ready,
            })
        return result

    @staticmethod
    def _artifact_is_current(path: Path, selector: str) -> bool:
        if not path.is_file():
            return False
        try:
            manifest_path = REPO_ROOT / frog_builder.SOFTWARE_IMAGE_SELECTORS[selector]["manifest"]
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            inputs = [
                manifest_path,
                REPO_ROOT / manifest["linker_script"],
                REPO_ROOT / manifest["memory_map"],
                *(REPO_ROOT / source for source in manifest["sources"]),
            ]
            artifact_time = path.stat().st_mtime_ns
            return all(item.is_file() and item.stat().st_mtime_ns <= artifact_time for item in inputs)
        except (KeyError, OSError, TypeError, ValueError):
            return False

    @classmethod
    def _successful_report(cls, path: Path, selector: str) -> bool:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        return (
            bool(report.get("ok"))
            and report.get("status") in {None, "success", "passed"}
            and cls._artifact_is_current(path, selector)
        )

    @staticmethod
    def _games() -> list[dict]:
        return [
            {
                "selector": "math",
                "title": "Math Challenge",
                "description": "Answer an endless set of arithmetic questions and trigger the LED party.",
                "controls": "Type numbers and Enter in the GUI; R restarts and Q returns to the arcade.",
                "accent": "cyan",
            },
            {
                "selector": "snake",
                "title": "FROG Snake",
                "description": "Guide the snake around the VGA arena, eat apples, and grow without crashing.",
                "controls": "Arrow keys or WASD; P pauses, R restarts, Q quits.",
                "accent": "green",
            },
            {
                "selector": "runner",
                "title": "FROG Runner",
                "description": "Jump over obstacles in a source-built dinosaur-style VGA runner.",
                "controls": "Space, W, or the Up controller; P pauses, R restarts, Q quits.",
                "accent": "cyan",
            },
            {
                "selector": "tic-tac-toe",
                "title": "Tic-Tac-Toe",
                "description": "Play X against the FROG CPU on a large VGA board.",
                "controls": "Keys 1-9 choose a square; R restarts, Q quits.",
                "accent": "amber",
            },
        ]

    @staticmethod
    def _builder_report_summary(report: dict) -> dict:
        """Keep useful builder outcomes without polling entire report payloads."""

        keys = (
            "schema",
            "ok",
            "target",
            "selector",
            "status",
            "dry_run",
            "artifact_flow",
            "toolchain_backend",
            "software_toolchain",
            "report_path",
            "artifacts",
            "reason",
            "remediation",
        )
        return copy.deepcopy({key: report[key] for key in keys if key in report})

    def _memory_map_view(self) -> dict:
        board = self._memory_model.registers["board"]
        uart = self._memory_model.registers["uart_debug"]
        known = []
        for block_name, block in (("UART / terminal", uart), ("Board", board)):
            base = self._memory_model.region(block["base_region"]).base
            for name, offset in block["offsets"].items():
                if name in {"debug_addr", "debug_data"}:
                    continue
                known.append({
                    "name": name,
                    "label": f"{block_name} · {name.replace('_', ' ').title()}",
                    "address": base + int(offset),
                })
        for name in ("imem", "dmem", "vga_text", "vga_font"):
            region = self._memory_model.region(name)
            known.append({"name": name, "label": f"Region · {name.upper()} base", "address": region.base})
        return {
            "schema": self._memory_model.document["schema"],
            "version": self._memory_model.document["version"],
            "sha256": self._memory_model.canonical_sha256,
            "known_addresses": known,
            "vga": self._vga_config(),
        }

    def _vga_config(self) -> dict:
        vga = self._memory_model.registers["vga"]
        return {
            "columns": int(vga["text_columns"]),
            "rows": int(vga["text_rows"]),
            "glyph_width": int(vga["glyph_width"]),
            "glyph_height": int(vga["glyph_height"]),
            "text_base": self._memory_model.region("vga_text").base,
        }

    def _region_name(self, address: int) -> str:
        candidates = []
        for region in self._memory_model.ordered_regions():
            if region.base <= address < region.base + region.size:
                candidates.append(region)
        if not candidates:
            return "unknown"
        return min(candidates, key=lambda region: region.size).name

    @staticmethod
    def _empty_board_state() -> dict:
        return {
            "available": False,
            "updated_at": None,
            "hex": [0] * 6,
            "ledr": 0,
            "switches": 0,
            "keys": 0,
            "vga_text_color": 0xF4,
            "vga_status": 0,
        }
