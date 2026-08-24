"""Canonical FROG memory-map model, validation, generation, and drift checks."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
import re
import tempfile
from typing import Any

try:
    from .memory_map_yaml import YamlContractError, parse as parse_yaml
except ImportError:  # Direct script execution from tools/build.
    from memory_map_yaml import YamlContractError, parse as parse_yaml


REPORT_SCHEMA = "frog.memory_map_report.v1"
MODEL_SCHEMA = "frog.memory_map.v1"
CONFIG_RELATIVE = Path("cfg/memory_map.yaml")
SCHEMA_RELATIVE = Path("cfg/schema/memory_map.schema.json")
GENERATE_COMMAND = "python tools/build/frog_builder.py -memory_map_generate -json"

SV_RELATIVE = Path("src/rtl/rv_cpu/rv_pkg.sv")
C_RELATIVE = Path("src/sw/include/frog/memory_map.h")
LINKER_RELATIVE = Path("src/sw/frog.ld")
SV_BEGIN = "    // BEGIN GENERATED FROG MEMORY MAP"
SV_END = "    // END GENERATED FROG MEMORY MAP"
LD_BEGIN = "/* BEGIN GENERATED FROG MEMORY MAP */"
LD_END = "/* END GENERATED FROG MEMORY MAP */"

_SYMBOL = re.compile(r"^[a-z][a-z0-9_]*$")

UART_OFFSET_NAMES = (
    "status", "control", "rx_data", "tx_data", "debug_addr", "debug_data",
)
UART_ACCESS_NAMES = UART_OFFSET_NAMES
UART_READ_MASK_NAMES = ("status", "rx_data")
UART_WRITE_MASK_NAMES = ("control", "tx_data")
UART_DATA_FIELD_NAMES = ("data",)
UART_STATUS_FIELD_NAMES = (
    "rx_ready", "tx_ready", "rx_full", "tx_busy", "rx_count",
    "rx_overflow_seen", "rx_frame_error_seen", "tx_overflow_seen", "active",
)
UART_CONTROL_FIELD_NAMES = ("clear_rx", "clear_errors")
BOARD_OFFSET_NAMES = (
    "hex0", "hex1", "hex2", "hex3", "hex4", "hex5", "ledr", "switches",
    "keys", "vga_text_color", "vga_status", "ps2_data", "ps2_status",
    "ps2_control",
)
BOARD_ACCESS_NAMES = (
    "hex0_hex5", "ledr", "switches", "keys", "vga_text_color", "vga_status",
    "ps2_data", "ps2_status", "ps2_control",
)
BOARD_READ_MASK_NAMES = BOARD_ACCESS_NAMES
BOARD_WRITE_MASK_NAMES = (
    "hex0_hex5", "ledr", "vga_text_color", "ps2_control",
)
BOARD_RESET_NAMES = BOARD_WRITE_MASK_NAMES
PS2_DATA_FIELD_NAMES = ("scan_code", "parity_error", "frame_error")
PS2_STATUS_FIELD_NAMES = (
    "valid", "empty", "full", "fifo_count", "overflow_seen",
    "parity_error_seen", "frame_error_seen", "error_seen",
)
PS2_CONTROL_FIELD_NAMES = ("enable", "clear_fifo", "clear_errors")
VGA_TIMING_NAMES = (
    "pixel_clock_hz", "h_visible", "h_front_porch", "h_sync", "h_back_porch",
    "h_total", "v_visible", "v_front_porch", "v_sync", "v_back_porch",
    "v_total", "hsync_active_low", "vsync_active_low",
)
VGA_STATUS_NAMES = ("visible", "hblank", "vblank")


class MemoryMapError(ValueError):
    def __init__(
        self,
        code: str,
        message: str,
        *,
        yaml_key: str = "<document>",
        source: str | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.yaml_key = yaml_key
        self.source = source

    def diagnostic(self) -> dict[str, Any]:
        result: dict[str, Any] = {
            "code": self.code,
            "message": self.message,
            "yaml_key": self.yaml_key,
            "remediation": f"Fix {self.yaml_key} and run: {GENERATE_COMMAND}",
        }
        if self.source:
            result["source"] = self.source
        return result


def _mapping(value: Any, key: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise MemoryMapError("schema-type", f"{key} must be a mapping", yaml_key=key)
    return value


def _sequence(value: Any, key: str) -> list[Any]:
    if not isinstance(value, list):
        raise MemoryMapError("schema-type", f"{key} must be a list", yaml_key=key)
    return value


def _integer(value: Any, key: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise MemoryMapError("schema-type", f"{key} must be an integer", yaml_key=key)
    if value < minimum:
        raise MemoryMapError("schema-range", f"{key} must be >= {minimum}", yaml_key=key)
    return value


def _string(value: Any, key: str) -> str:
    if not isinstance(value, str) or not value:
        raise MemoryMapError("schema-type", f"{key} must be a non-empty string", yaml_key=key)
    return value


def _required(mapping: dict[str, Any], name: str, prefix: str) -> Any:
    if name not in mapping:
        key = f"{prefix}.{name}" if prefix else name
        raise MemoryMapError("schema-required", f"missing required key {key}", yaml_key=key)
    return mapping[name]


def _exact_keys(
    mapping: dict[str, Any],
    required: tuple[str, ...],
    key: str,
    *,
    optional: tuple[str, ...] = (),
) -> None:
    missing = sorted(set(required) - set(mapping))
    if missing:
        yaml_key = f"{key}.{missing[0]}" if key else missing[0]
        raise MemoryMapError(
            "schema-required", f"missing required key {yaml_key}", yaml_key=yaml_key
        )
    extra = sorted(set(mapping) - set(required) - set(optional))
    if extra:
        yaml_key = f"{key}.{extra[0]}" if key else extra[0]
        raise MemoryMapError(
            "schema-additional-property",
            f"undeclared key {yaml_key}",
            yaml_key=yaml_key,
        )


def _field(value: Any, key: str, width: int = 32) -> tuple[int, int, int]:
    if isinstance(value, int) and not isinstance(value, bool):
        lsb, count = value, 1
    elif isinstance(value, str) and re.fullmatch(r"[0-9]+:[0-9]+", value):
        msb_text, lsb_text = value.split(":")
        msb, lsb = int(msb_text), int(lsb_text)
        if msb < lsb:
            raise MemoryMapError("field-range", f"{key} has invalid range {value}", yaml_key=key)
        count = msb - lsb + 1
    elif isinstance(value, dict):
        lsb = _integer(_required(value, "bit", key), f"{key}.bit")
        count = 1
    else:
        raise MemoryMapError("field-range", f"{key} must be a bit or msb:lsb", yaml_key=key)
    if lsb + count > width:
        raise MemoryMapError("field-width", f"{key} exceeds {width} bits", yaml_key=key)
    return lsb, count, ((1 << count) - 1) << lsb


@dataclass(frozen=True)
class Region:
    name: str
    base: int
    size: int
    access: str
    order: int
    parent: str | None
    image: str
    linker: dict[str, Any] | None

    @property
    def limit(self) -> int:
        return self.base + self.size


class MemoryMapModel:
    """Validated and normalized view shared by every consumer."""

    def __init__(self, document: dict[str, Any], *, source: str = "<memory>") -> None:
        self.document = document
        self.source = source
        self.address_width = _integer(_required(document, "address_width", ""), "address_width", 1)
        self.data_width = _integer(_required(document, "data_width", ""), "data_width", 8)
        self.endianness = _string(_required(document, "endianness", ""), "endianness")
        self.registers = _mapping(_required(document, "registers", ""), "registers")
        self.regions: dict[str, Region] = {}
        self._validate_root()
        self._validate_regions()
        self._validate_registers()
        self._validate_geometry()
        normalized = json.loads(json.dumps(document))
        normalized["regions"] = sorted(
            normalized["regions"], key=lambda item: (item["order"], item["name"])
        )
        self.canonical_sha256 = hashlib.sha256(
            json.dumps(normalized, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()

    def _validate_root(self) -> None:
        allowed = {
            "schema", "version", "status", "ownership", "compatibility",
            "address_width", "data_width", "endianness", "regions", "registers",
        }
        unknown = sorted(set(self.document) - allowed)
        if unknown:
            raise MemoryMapError(
                "schema-additional-property",
                f"undeclared root key {unknown[0]!r}",
                yaml_key=unknown[0],
            )
        if self.document.get("schema") != MODEL_SCHEMA or self.document.get("version") != 1:
            raise MemoryMapError(
                "schema-version", f"schema/version must be {MODEL_SCHEMA}/1", yaml_key="schema"
            )
        if self.document.get("status") != "canonical":
            raise MemoryMapError("schema-status", "status must be canonical", yaml_key="status")
        if (self.address_width, self.data_width, self.endianness) != (32, 32, "little"):
            raise MemoryMapError(
                "architecture-width",
                "current FROG architecture is 32-bit little-endian",
                yaml_key="address_width/data_width/endianness",
            )
        ownership = _mapping(_required(self.document, "ownership", ""), "ownership")
        expected_ownership = {
            "owner": "python-builder",
            "check_action": "-memory_map_check",
            "generate_action": "-memory_map_generate",
            "schema_file": SCHEMA_RELATIVE.as_posix(),
            "generated_consumers": [
                SV_RELATIVE.as_posix(),
                C_RELATIVE.as_posix(),
                LINKER_RELATIVE.as_posix(),
            ],
        }
        if ownership != expected_ownership:
            raise MemoryMapError(
                "ownership-contract",
                "ownership must exactly declare the builder actions, schema, and consumers",
                yaml_key="ownership",
            )
        compatibility = _mapping(_required(self.document, "compatibility", ""), "compatibility")
        if set(compatibility) != {"additive_change", "breaking_change"}:
            raise MemoryMapError(
                "schema-additional-property",
                "compatibility must contain only additive_change and breaking_change",
                yaml_key="compatibility",
            )
        _string(
            _required(compatibility, "additive_change", "compatibility"),
            "compatibility.additive_change",
        )
        if compatibility.get("breaking_change") != "bump schema and version":
            raise MemoryMapError(
                "compatibility-policy",
                "breaking changes must bump schema and version",
                yaml_key="compatibility.breaking_change",
            )

    def _validate_regions(self) -> None:
        seen_orders: set[int] = set()
        seen_images: set[str] = set()
        address_limit = 1 << self.address_width
        for index, raw in enumerate(_sequence(_required(self.document, "regions", ""), "regions")):
            key = f"regions[{index}]"
            entry = _mapping(raw, key)
            region_allowed = (
                "name", "order", "base", "size", "access", "image", "description",
            )
            _exact_keys(entry, region_allowed, key, optional=("parent", "linker"))
            name = _string(_required(entry, "name", key), f"{key}.name")
            if not _SYMBOL.fullmatch(name):
                raise MemoryMapError("symbol-name", f"unsafe region symbol {name!r}", yaml_key=f"{key}.name")
            if name in self.regions:
                raise MemoryMapError("duplicate-region", f"duplicate region {name}", yaml_key=f"{key}.name")
            base = _integer(_required(entry, "base", key), f"{key}.base")
            size = _integer(_required(entry, "size", key), f"{key}.size", 1)
            order = _integer(_required(entry, "order", key), f"{key}.order")
            if order in seen_orders:
                raise MemoryMapError("duplicate-order", f"duplicate order {order}", yaml_key=f"{key}.order")
            seen_orders.add(order)
            if size & (size - 1):
                raise MemoryMapError("region-size", "region size must be a power of two", yaml_key=f"{key}.size")
            if base % size:
                raise MemoryMapError(
                    "region-alignment",
                    f"base 0x{base:08x} is not aligned to size 0x{size:x}",
                    yaml_key=f"{key}.base",
                )
            if base + size > address_limit:
                raise MemoryMapError("address-range", "region exceeds address width", yaml_key=f"{key}.size")
            access = _string(_required(entry, "access", key), f"{key}.access")
            if access not in {"rx", "rw", "ro", "mmio"}:
                raise MemoryMapError("region-access", f"unsupported access {access}", yaml_key=f"{key}.access")
            parent = entry.get("parent")
            if parent is not None:
                parent = _string(parent, f"{key}.parent")
            image = _string(_required(entry, "image", key), f"{key}.image")
            if not _SYMBOL.fullmatch(image):
                raise MemoryMapError("symbol-name", f"unsafe image role {image!r}", yaml_key=f"{key}.image")
            if image != "none" and image in seen_images:
                raise MemoryMapError("duplicate-image", f"duplicate image role {image}", yaml_key=f"{key}.image")
            seen_images.add(image)
            _string(_required(entry, "description", key), f"{key}.description")
            linker_value = entry.get("linker")
            linker = None if linker_value is None else _mapping(linker_value, f"{key}.linker")
            if linker is not None:
                _exact_keys(linker, ("name", "attributes", "section"), f"{key}.linker")
                linker_name = _string(_required(linker, "name", f"{key}.linker"), f"{key}.linker.name")
                attributes = _string(_required(linker, "attributes", f"{key}.linker"), f"{key}.linker.attributes")
                section = _string(_required(linker, "section", f"{key}.linker"), f"{key}.linker.section")
                if not re.fullmatch(r"[A-Z][A-Z0-9_]*", linker_name):
                    raise MemoryMapError("linker-name", "linker name is unsafe", yaml_key=f"{key}.linker.name")
                if not re.fullmatch(r"[rwx]+", attributes) or len(set(attributes)) != len(attributes):
                    raise MemoryMapError("linker-attributes", "linker attributes are invalid", yaml_key=f"{key}.linker.attributes")
                if not re.fullmatch(r"\.[A-Za-z_][A-Za-z0-9_.]*", section):
                    raise MemoryMapError("linker-section", "linker section is unsafe", yaml_key=f"{key}.linker.section")
            self.regions[name] = Region(name, base, size, access, order, parent, image, linker)

        required = ("imem", "dmem", "mmio", "uart_debug", "vga_text", "vga_font")
        for name in required:
            if name not in self.regions:
                raise MemoryMapError("required-region", f"missing region {name}", yaml_key="regions")
        for current in self.regions.values():
            if current.parent:
                if current.parent not in self.regions:
                    raise MemoryMapError(
                        "region-parent", f"unknown parent {current.parent}", yaml_key=f"regions.{current.name}.parent"
                    )
                parent = self.regions[current.parent]
                if current.base < parent.base or current.limit > parent.limit:
                    raise MemoryMapError(
                        "region-containment",
                        f"{current.name} is outside {parent.name}",
                        yaml_key=f"regions.{current.name}.parent",
                    )
        for current in self.regions.values():
            ancestry: set[str] = set()
            cursor = current
            while cursor.parent:
                if cursor.parent in ancestry or cursor.parent == current.name:
                    raise MemoryMapError(
                        "region-parent-cycle",
                        f"region parent cycle includes {current.name}",
                        yaml_key=f"regions.{current.name}.parent",
                    )
                ancestry.add(cursor.parent)
                cursor = self.regions[cursor.parent]
        by_parent: dict[str | None, list[Region]] = {}
        for current in self.regions.values():
            by_parent.setdefault(current.parent, []).append(current)
        for siblings in by_parent.values():
            ordered = sorted(siblings, key=lambda item: (item.base, item.limit, item.name))
            for left, right in zip(ordered, ordered[1:]):
                if right.base < left.limit:
                    raise MemoryMapError(
                        "region-overlap",
                        f"regions {left.name} and {right.name} overlap",
                        yaml_key=f"regions.{right.name}.base",
                    )
        linker_names: set[str] = set()
        linker_sections: set[str] = set()
        for current in self.linker_regions():
            assert current.linker is not None
            if current.linker["name"] in linker_names or current.linker["section"] in linker_sections:
                raise MemoryMapError(
                    "linker-duplicate", f"duplicate linker identity for {current.name}", yaml_key=f"regions.{current.name}.linker"
                )
            linker_names.add(current.linker["name"])
            linker_sections.add(current.linker["section"])

    def _validate_registers(self) -> None:
        _exact_keys(self.registers, ("uart_debug", "board", "vga"), "registers")
        occupied: dict[int, str] = {}
        register_names: set[str] = set()
        for block_name, raw in self.registers.items():
            if block_name == "vga":
                continue
            block_key = f"registers.{block_name}"
            block = _mapping(raw, block_key)
            if block_name == "uart_debug":
                _exact_keys(
                    block,
                    (
                        "base_region", "access_width", "behavior", "offsets",
                        "access", "read_masks", "write_masks", "terminal",
                    ),
                    block_key,
                )
                expected_offsets = UART_OFFSET_NAMES
                _string(_required(block, "behavior", block_key), f"{block_key}.behavior")
            else:
                _exact_keys(
                    block,
                    (
                        "base_region", "access_width", "offsets", "access",
                        "read_masks", "write_masks", "reset_values", "ps2",
                    ),
                    block_key,
                )
                expected_offsets = BOARD_OFFSET_NAMES
            region_name = _string(_required(block, "base_region", block_key), f"{block_key}.base_region")
            if region_name not in self.regions:
                raise MemoryMapError("register-region", f"unknown region {region_name}", yaml_key=f"{block_key}.base_region")
            width = _integer(_required(block, "access_width", block_key), f"{block_key}.access_width")
            if width not in {8, 16, 32}:
                raise MemoryMapError("register-width", "register width must be 8/16/32", yaml_key=f"{block_key}.access_width")
            byte_width = width // 8
            region = self.regions[region_name]
            offsets = _mapping(_required(block, "offsets", block_key), f"{block_key}.offsets")
            _exact_keys(offsets, expected_offsets, f"{block_key}.offsets")
            local: set[int] = set()
            for register_name, raw_offset in offsets.items():
                key = f"{block_key}.offsets.{register_name}"
                if not _SYMBOL.fullmatch(register_name):
                    raise MemoryMapError("symbol-name", f"unsafe register symbol {register_name}", yaml_key=key)
                if register_name in register_names:
                    raise MemoryMapError(
                        "duplicate-register-name",
                        f"duplicate register name {register_name}",
                        yaml_key=key,
                    )
                register_names.add(register_name)
                offset = _integer(raw_offset, key)
                if offset % byte_width:
                    raise MemoryMapError("register-alignment", "register offset is misaligned", yaml_key=key)
                if offset + byte_width > region.size:
                    raise MemoryMapError("register-containment", "register is outside its region", yaml_key=key)
                absolute = region.base + offset
                if offset in local or absolute in occupied:
                    other = occupied.get(absolute, "another register in this block")
                    raise MemoryMapError("register-overlap", f"register collides with {other}", yaml_key=key)
                local.add(offset)
                occupied[absolute] = key
            mask_limit = (1 << width) - 1
            for group_name in ("read_masks", "write_masks", "reset_values"):
                if group_name not in block:
                    continue
                group = _mapping(block[group_name], f"{block_key}.{group_name}")
                expected_names = {
                    "read_masks": (
                        UART_READ_MASK_NAMES
                        if block_name == "uart_debug"
                        else BOARD_READ_MASK_NAMES
                    ),
                    "write_masks": (
                        UART_WRITE_MASK_NAMES
                        if block_name == "uart_debug"
                        else BOARD_WRITE_MASK_NAMES
                    ),
                    "reset_values": BOARD_RESET_NAMES,
                }[group_name]
                _exact_keys(group, expected_names, f"{block_key}.{group_name}")
                for name, raw_value in group.items():
                    key = f"{block_key}.{group_name}.{name}"
                    value = _integer(raw_value, key)
                    if value > mask_limit:
                        raise MemoryMapError("register-mask-width", "mask/reset exceeds register width", yaml_key=key)
                    if group_name != "reset_values" and value == 0:
                        raise MemoryMapError("register-mask-zero", "register mask must not be zero", yaml_key=key)

        uart = _mapping(
            _required(self.registers, "uart_debug", "registers"),
            "registers.uart_debug",
        )
        uart_access = _mapping(
            _required(uart, "access", "registers.uart_debug"),
            "registers.uart_debug.access",
        )
        _exact_keys(uart_access, UART_ACCESS_NAMES, "registers.uart_debug.access")
        expected_uart_access = {
            "status": "ro",
            "control": "wo_w1p",
            "rx_data": "ro_pop_on_read",
            "tx_data": "wo_push",
            "debug_addr": "reserved",
            "debug_data": "reserved",
        }
        if uart_access != expected_uart_access:
            raise MemoryMapError(
                "register-access",
                "UART terminal/debug access classes do not match the implemented contract",
                yaml_key="registers.uart_debug.access",
            )
        uart_read_masks = _mapping(
            _required(uart, "read_masks", "registers.uart_debug"),
            "registers.uart_debug.read_masks",
        )
        uart_write_masks = _mapping(
            _required(uart, "write_masks", "registers.uart_debug"),
            "registers.uart_debug.write_masks",
        )
        terminal = _mapping(
            _required(uart, "terminal", "registers.uart_debug"),
            "registers.uart_debug.terminal",
        )
        _exact_keys(
            terminal,
            ("fifo_depth", "data_fields", "status_fields", "control_fields"),
            "registers.uart_debug.terminal",
        )
        uart_fifo_depth = _integer(
            _required(terminal, "fifo_depth", "registers.uart_debug.terminal"),
            "registers.uart_debug.terminal.fifo_depth",
            1,
        )
        if uart_fifo_depth & (uart_fifo_depth - 1):
            raise MemoryMapError(
                "fifo-depth",
                "UART terminal FIFO depth must be a power of two",
                yaml_key="registers.uart_debug.terminal.fifo_depth",
            )
        uart_groups = (
            ("data_fields", UART_DATA_FIELD_NAMES, "rx_data", uart_read_masks),
            ("status_fields", UART_STATUS_FIELD_NAMES, "status", uart_read_masks),
            ("control_fields", UART_CONTROL_FIELD_NAMES, "control", uart_write_masks),
            ("data_fields", UART_DATA_FIELD_NAMES, "tx_data", uart_write_masks),
        )
        for group_name, expected_names, mask_name, masks in uart_groups:
            fields = _mapping(
                _required(terminal, group_name, "registers.uart_debug.terminal"),
                f"registers.uart_debug.terminal.{group_name}",
            )
            _exact_keys(
                fields,
                expected_names,
                f"registers.uart_debug.terminal.{group_name}",
            )
            aggregate = 0
            for name, value in fields.items():
                key = f"registers.uart_debug.terminal.{group_name}.{name}"
                if isinstance(value, dict):
                    raise MemoryMapError(
                        "schema-type", f"{key} must be a bit or range", yaml_key=key
                    )
                mask = _field(value, key, self.data_width)[2]
                if aggregate & mask:
                    raise MemoryMapError("field-overlap", "UART fields overlap", yaml_key=key)
                aggregate |= mask
            if aggregate != int(masks[mask_name]):
                raise MemoryMapError(
                    "field-mask-mismatch",
                    f"{group_name} union does not equal {mask_name} mask",
                    yaml_key=(
                        "registers.uart_debug.write_masks."
                        if masks is uart_write_masks
                        else "registers.uart_debug.read_masks."
                    ) + mask_name,
                )
        uart_count_width = _field(
            terminal["status_fields"]["rx_count"],
            "registers.uart_debug.terminal.status_fields.rx_count",
            self.data_width,
        )[1]
        if uart_fifo_depth > (1 << uart_count_width) - 1:
            raise MemoryMapError(
                "fifo-depth",
                "UART terminal RX count field cannot represent the configured depth",
                yaml_key="registers.uart_debug.terminal.fifo_depth",
            )

        board = _mapping(_required(self.registers, "board", "registers"), "registers.board")
        access = _mapping(_required(board, "access", "registers.board"), "registers.board.access")
        _exact_keys(access, BOARD_ACCESS_NAMES, "registers.board.access")
        legal_access = {"rw", "ro", "ro_pop_on_read", "rw_w1p"}
        for name, value in access.items():
            if value not in legal_access:
                raise MemoryMapError(
                    "register-access", f"unsupported access class {value!r}",
                    yaml_key=f"registers.board.access.{name}",
                )
        read_masks = _mapping(_required(board, "read_masks", "registers.board"), "registers.board.read_masks")
        write_masks = _mapping(_required(board, "write_masks", "registers.board"), "registers.board.write_masks")
        resets = _mapping(_required(board, "reset_values", "registers.board"), "registers.board.reset_values")
        expected_writable = {name for name, value in access.items() if value in {"rw", "rw_w1p"}}
        if set(write_masks) != expected_writable:
            raise MemoryMapError(
                "access-mask-mismatch", "write masks do not match writable access classes",
                yaml_key="registers.board.write_masks",
            )
        for name, value in access.items():
            if value == "rw" and read_masks[name] != write_masks[name]:
                raise MemoryMapError(
                    "access-mask-mismatch", f"{name} RW read/write masks differ",
                    yaml_key=f"registers.board.read_masks.{name}",
                )
        for name, value in resets.items():
            if int(value) & ~int(write_masks[name]):
                raise MemoryMapError("reset-mask", f"{name} reset sets reserved bits", yaml_key=f"registers.board.reset_values.{name}")

        ps2 = _mapping(_required(board, "ps2", "registers.board"), "registers.board.ps2")
        _exact_keys(ps2, ("fifo_depth", "data_fields", "status_fields", "control_fields"), "registers.board.ps2")
        fifo_depth = _integer(_required(ps2, "fifo_depth", "registers.board.ps2"), "registers.board.ps2.fifo_depth", 1)
        if fifo_depth & (fifo_depth - 1):
            raise MemoryMapError("fifo-depth", "PS/2 FIFO depth must be a power of two", yaml_key="registers.board.ps2.fifo_depth")
        groups = (
            ("data_fields", PS2_DATA_FIELD_NAMES, "ps2_data", read_masks),
            ("status_fields", PS2_STATUS_FIELD_NAMES, "ps2_status", read_masks),
            ("control_fields", PS2_CONTROL_FIELD_NAMES, "ps2_control", write_masks),
        )
        for group_name, expected_names, mask_name, masks in groups:
            fields = _mapping(_required(ps2, group_name, "registers.board.ps2"), f"registers.board.ps2.{group_name}")
            _exact_keys(fields, expected_names, f"registers.board.ps2.{group_name}")
            aggregate = 0
            for name, value in fields.items():
                key = f"registers.board.ps2.{group_name}.{name}"
                if group_name == "control_fields":
                    entry = _mapping(value, key)
                    _exact_keys(entry, ("bit", "access", "readback"), key)
                    field_access = _string(_required(entry, "access", key), f"{key}.access")
                    readback = _string(_required(entry, "readback", key), f"{key}.readback")
                    valid_pair = (field_access, readback) in {("rw", "persistent"), ("w1p", "zero")}
                    if not valid_pair:
                        raise MemoryMapError(
                            "field-access", "control field access/readback pair is invalid",
                            yaml_key=f"{key}.access",
                        )
                elif isinstance(value, dict):
                    raise MemoryMapError("schema-type", f"{key} must be a bit or range", yaml_key=key)
                mask = _field(value, key, self.data_width)[2]
                if aggregate & mask:
                    raise MemoryMapError("field-overlap", "register fields overlap", yaml_key=key)
                aggregate |= mask
            if aggregate != int(masks[mask_name]):
                raise MemoryMapError(
                    "field-mask-mismatch",
                    f"{group_name} union does not equal {mask_name} mask",
                    yaml_key=f"registers.board.{'write_masks' if masks is write_masks else 'read_masks'}.{mask_name}",
                )
        count_width = _field(
            ps2["status_fields"]["fifo_count"],
            "registers.board.ps2.status_fields.fifo_count",
            self.data_width,
        )[1]
        if fifo_depth > (1 << count_width) - 1:
            raise MemoryMapError(
                "fifo-depth", "PS/2 FIFO count field cannot represent the configured depth",
                yaml_key="registers.board.ps2.fifo_depth",
            )
        persistent = 0
        for name, value in ps2["control_fields"].items():
            entry = _mapping(value, f"registers.board.ps2.control_fields.{name}")
            if entry["readback"] == "persistent":
                persistent |= _field(entry, f"registers.board.ps2.control_fields.{name}", self.data_width)[2]
        if persistent != int(read_masks["ps2_control"]):
            raise MemoryMapError(
                "field-mask-mismatch",
                "persistent control fields do not equal PS/2 read mask",
                yaml_key="registers.board.read_masks.ps2_control",
            )

        vga = _mapping(_required(self.registers, "vga", "registers"), "registers.vga")
        _exact_keys(
            vga,
            (
                "text_base_region", "font_base_region", "text_columns", "text_rows",
                "text_cell_bytes", "glyph_width", "glyph_height", "glyph_count",
                "timing", "status_bits",
            ),
            "registers.vga",
        )
        status = _mapping(_required(vga, "status_bits", "registers.vga"), "registers.vga.status_bits")
        _exact_keys(status, VGA_STATUS_NAMES, "registers.vga.status_bits")
        status_mask = 0
        for name, value in status.items():
            key = f"registers.vga.status_bits.{name}"
            mask = _field(value, key, self.data_width)[2]
            if status_mask & mask:
                raise MemoryMapError("field-overlap", "VGA status fields overlap", yaml_key=key)
            status_mask |= mask
        if status_mask != int(read_masks["vga_status"]):
            raise MemoryMapError("field-mask-mismatch", "VGA status mask mismatch", yaml_key="registers.board.read_masks.vga_status")

    def _validate_geometry(self) -> None:
        vga = _mapping(self.registers["vga"], "registers.vga")
        text_region_name = _string(_required(vga, "text_base_region", "registers.vga"), "registers.vga.text_base_region")
        font_region_name = _string(_required(vga, "font_base_region", "registers.vga"), "registers.vga.font_base_region")
        if text_region_name != "vga_text" or font_region_name != "vga_font":
            raise MemoryMapError(
                "vga-region-reference", "VGA region references must name vga_text and vga_font",
                yaml_key="registers.vga.text_base_region/font_base_region",
            )
        values = {
            name: _integer(_required(vga, name, "registers.vga"), f"registers.vga.{name}", 1)
            for name in ("text_columns", "text_rows", "text_cell_bytes", "glyph_width", "glyph_height", "glyph_count")
        }
        if values["text_cell_bytes"] != 1:
            raise MemoryMapError(
                "vga-layout", "schema v1 text cells must remain one byte",
                yaml_key="registers.vga.text_cell_bytes",
            )
        if values["glyph_width"] != 8:
            raise MemoryMapError(
                "vga-layout", "schema v1 glyph rows must remain one byte (8 pixels)",
                yaml_key="registers.vga.glyph_width",
            )
        if values["glyph_count"] > 1 << (values["text_cell_bytes"] * 8):
            raise MemoryMapError(
                "vga-layout", "glyph count exceeds the text-cell codepoint range",
                yaml_key="registers.vga.glyph_count",
            )
        text_bytes = values["text_columns"] * values["text_rows"] * values["text_cell_bytes"]
        if text_bytes > self.region(text_region_name).size:
            raise MemoryMapError("vga-capacity", "visible text exceeds VGA text region", yaml_key="registers.vga.text_rows")
        font_bytes = values["glyph_height"] * values["glyph_count"]
        if font_bytes > self.region(font_region_name).size:
            raise MemoryMapError("vga-capacity", "glyph data exceeds VGA font region", yaml_key="registers.vga.glyph_count")
        timing = _mapping(_required(vga, "timing", "registers.vga"), "registers.vga.timing")
        _exact_keys(timing, VGA_TIMING_NAMES, "registers.vga.timing")
        for axis in ("h", "v"):
            names = (f"{axis}_visible", f"{axis}_front_porch", f"{axis}_sync", f"{axis}_back_porch")
            parts = [_integer(_required(timing, name, "registers.vga.timing"), f"registers.vga.timing.{name}", 1) for name in names]
            total_name = f"{axis}_total"
            total = _integer(_required(timing, total_name, "registers.vga.timing"), f"registers.vga.timing.{total_name}", 1)
            if sum(parts) != total:
                raise MemoryMapError("vga-timing", f"{total_name} is inconsistent", yaml_key=f"registers.vga.timing.{total_name}")
        _integer(_required(timing, "pixel_clock_hz", "registers.vga.timing"), "registers.vga.timing.pixel_clock_hz", 1)
        if values["text_columns"] * values["glyph_width"] != timing["h_visible"]:
            raise MemoryMapError("vga-geometry", "text columns/glyph width do not fill h_visible", yaml_key="registers.vga.text_columns")
        if values["text_rows"] * values["glyph_height"] != timing["v_visible"]:
            raise MemoryMapError("vga-geometry", "text rows/glyph height do not fill v_visible", yaml_key="registers.vga.text_rows")
        for name in ("hsync_active_low", "vsync_active_low"):
            value = _required(timing, name, "registers.vga.timing")
            if not isinstance(value, bool):
                raise MemoryMapError("schema-type", f"{name} must be boolean", yaml_key=f"registers.vga.timing.{name}")
            if not value:
                raise MemoryMapError(
                    "vga-polarity", "schema v1 sync polarity must remain active low",
                    yaml_key=f"registers.vga.timing.{name}",
                )

    def region(self, name: str) -> Region:
        try:
            return self.regions[name]
        except KeyError as exc:
            raise MemoryMapError("required-region", f"unknown region {name}", yaml_key="regions") from exc

    def ordered_regions(self) -> list[Region]:
        return sorted(self.regions.values(), key=lambda item: (item.order, item.name))

    def linker_regions(self) -> list[Region]:
        return [item for item in self.ordered_regions() if item.linker is not None]

    def image_regions(self) -> list[Region]:
        return [item for item in self.linker_regions() if item.image != "none"]

    def metadata(self, names: list[str] | None = None) -> dict[str, dict[str, Any]]:
        selected = self.ordered_regions() if names is None else [self.region(name) for name in names]
        return {
            item.name: {"base": item.base, "size": item.size, "access": item.access, "image": item.image}
            for item in selected
        }


def load_model(path: Path, *, schema_path: Path | None = None) -> MemoryMapModel:
    try:
        document = parse_yaml(path.read_text(encoding="utf-8"), source=str(path))
    except OSError as exc:
        raise MemoryMapError("config-read", f"cannot read {path}: {exc}", source=str(path)) from exc
    except YamlContractError as exc:
        raise MemoryMapError(exc.code, exc.message, yaml_key=exc.key, source=str(path)) from exc
    model = MemoryMapModel(document, source=str(path))
    schema_file = schema_path or path.parent / "schema" / "memory_map.schema.json"
    try:
        schema = json.loads(schema_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MemoryMapError("schema-read", f"cannot read {schema_file}: {exc}", yaml_key="schema", source=str(schema_file)) from exc
    if schema.get("$id") != MODEL_SCHEMA or schema.get("x-frog-version") != 1:
        raise MemoryMapError("schema-file-mismatch", "schema file ID/version mismatch", yaml_key="schema", source=str(schema_file))
    return model


def load_repo_model(repo_root: Path) -> MemoryMapModel:
    return load_model(repo_root / CONFIG_RELATIVE, schema_path=repo_root / SCHEMA_RELATIVE)


def _sv_hex(value: int) -> str:
    digits = f"{value:08x}"
    return "32'h" + digits[:4] + "_" + digits[4:]


def _c_hex(value: int) -> str:
    return f"0x{value:08x}u"


def _ps2_field(model: MemoryMapModel, group: str, name: str) -> tuple[int, int, int]:
    value = model.registers["board"]["ps2"][group][name]
    return _field(value, f"registers.board.ps2.{group}.{name}", model.data_width)


def _uart_field(model: MemoryMapModel, group: str, name: str) -> tuple[int, int, int]:
    value = model.registers["uart_debug"]["terminal"][group][name]
    return _field(
        value,
        f"registers.uart_debug.terminal.{group}.{name}",
        model.data_width,
    )


def render_sv_block(model: MemoryMapModel) -> str:
    r = model.region
    board = model.registers["board"]
    uart = model.registers["uart_debug"]
    vga = model.registers["vga"]
    timing = vga["timing"]
    offsets = {**uart["offsets"], **board["offsets"]}
    rows = [
        SV_BEGIN,
        f"    // Generated from cfg/memory_map.yaml ({model.canonical_sha256}); do not edit.",
        f"    parameter int FROG_IMEM_SIZE_BYTES = {_sv_hex(r('imem').size)}; // cfg: regions.imem.size",
        f"    parameter int FROG_DMEM_SIZE_BYTES = {_sv_hex(r('dmem').size)}; // cfg: regions.dmem.size",
        "    parameter int FROG_IMEM_SIZE_WORDS = FROG_IMEM_SIZE_BYTES / 4;",
        "    parameter int FROG_DMEM_SIZE_WORDS = FROG_DMEM_SIZE_BYTES / 4;",
        "    parameter int FROG_IMEM_WORD_IDX_W = $clog2(FROG_IMEM_SIZE_WORDS);",
        "    parameter int FROG_DMEM_WORD_IDX_W = $clog2(FROG_DMEM_SIZE_WORDS);",
        f"    parameter logic [RV_ADDR_W-1:0] FROG_IMEM_BASE_ADDR = {_sv_hex(r('imem').base)}; // cfg: regions.imem.base",
        f"    parameter logic [RV_ADDR_W-1:0] FROG_DMEM_BASE_ADDR = {_sv_hex(r('dmem').base)}; // cfg: regions.dmem.base",
        f"    parameter logic [RV_ADDR_W-1:0] FROG_MMIO_BASE_ADDR = {_sv_hex(r('mmio').base)}; // cfg: regions.mmio.base",
        f"    parameter int FROG_MMIO_SIZE_BYTES = {_sv_hex(r('mmio').size)}; // cfg: regions.mmio.size",
        f"    parameter logic [RV_ADDR_W-1:0] FROG_UART_DEBUG_BASE_ADDR = {_sv_hex(r('uart_debug').base)}; // cfg: regions.uart_debug.base",
        f"    parameter int FROG_UART_DEBUG_SIZE_BYTES = {_sv_hex(r('uart_debug').size)}; // cfg: regions.uart_debug.size",
        f"    parameter logic [RV_ADDR_W-1:0] FROG_VGA_TEXT_BASE_ADDR = {_sv_hex(r('vga_text').base)}; // cfg: regions.vga_text.base",
        f"    parameter int FROG_VGA_TEXT_SIZE_BYTES = {_sv_hex(r('vga_text').size)}; // cfg: regions.vga_text.size",
        f"    parameter logic [RV_ADDR_W-1:0] FROG_VGA_FONT_BASE_ADDR = {_sv_hex(r('vga_font').base)}; // cfg: regions.vga_font.base",
        f"    parameter int FROG_VGA_FONT_SIZE_BYTES = {_sv_hex(r('vga_font').size)}; // cfg: regions.vga_font.size",
        "    parameter int FROG_VGA_TEXT_SIZE_WORDS = FROG_VGA_TEXT_SIZE_BYTES / 4;",
        "    parameter int FROG_VGA_FONT_SIZE_WORDS = FROG_VGA_FONT_SIZE_BYTES / 4;",
        "    parameter int FROG_VGA_BYTE_IDX_W = $clog2(FROG_VGA_TEXT_SIZE_BYTES);",
        "    parameter int FROG_VGA_WORD_IDX_W = $clog2(FROG_VGA_TEXT_SIZE_WORDS);",
        f"    parameter int FROG_VGA_TEXT_COLS = {vga['text_columns']}; // cfg: registers.vga.text_columns",
        f"    parameter int FROG_VGA_TEXT_ROWS = {vga['text_rows']}; // cfg: registers.vga.text_rows",
        f"    parameter int FROG_VGA_GLYPH_WIDTH = {vga['glyph_width']}; // cfg: registers.vga.glyph_width",
        f"    parameter int FROG_VGA_GLYPH_HEIGHT = {vga['glyph_height']}; // cfg: registers.vga.glyph_height",
        f"    parameter int FROG_VGA_FONT_GLYPHS = {vga['glyph_count']}; // cfg: registers.vga.glyph_count",
        "    parameter int FROG_VGA_TEXT_VISIBLE_BYTES = FROG_VGA_TEXT_COLS * FROG_VGA_TEXT_ROWS;",
        f"    parameter int FROG_VGA_H_VISIBLE = {timing['h_visible']}; // cfg: registers.vga.timing.h_visible",
        f"    parameter int FROG_VGA_H_FRONT_PORCH = {timing['h_front_porch']}; // cfg: registers.vga.timing.h_front_porch",
        f"    parameter int FROG_VGA_H_SYNC = {timing['h_sync']}; // cfg: registers.vga.timing.h_sync",
        f"    parameter int FROG_VGA_H_BACK_PORCH = {timing['h_back_porch']}; // cfg: registers.vga.timing.h_back_porch",
        "    parameter int FROG_VGA_H_TOTAL = FROG_VGA_H_VISIBLE + FROG_VGA_H_FRONT_PORCH +",
        "                                     FROG_VGA_H_SYNC + FROG_VGA_H_BACK_PORCH;",
        f"    parameter int FROG_VGA_V_VISIBLE = {timing['v_visible']}; // cfg: registers.vga.timing.v_visible",
        f"    parameter int FROG_VGA_V_FRONT_PORCH = {timing['v_front_porch']}; // cfg: registers.vga.timing.v_front_porch",
        f"    parameter int FROG_VGA_V_SYNC = {timing['v_sync']}; // cfg: registers.vga.timing.v_sync",
        f"    parameter int FROG_VGA_V_BACK_PORCH = {timing['v_back_porch']}; // cfg: registers.vga.timing.v_back_porch",
        "    parameter int FROG_VGA_V_TOTAL = FROG_VGA_V_VISIBLE + FROG_VGA_V_FRONT_PORCH +",
        "                                     FROG_VGA_V_SYNC + FROG_VGA_V_BACK_PORCH;",
        "",
        "    // Word-aligned device offsets within the MMIO aperture.",
    ]
    symbols = [
        ("status", "STATUS"), ("control", "CONTROL"), ("rx_data", "RX_DATA"),
        ("tx_data", "TX_DATA"), ("debug_addr", "DEBUG_ADDR"), ("debug_data", "DEBUG_DATA"),
        ("hex0", "HEX0"), ("hex1", "HEX1"), ("hex2", "HEX2"), ("hex3", "HEX3"),
        ("hex4", "HEX4"), ("hex5", "HEX5"), ("ledr", "LEDR"), ("switches", "SW"),
        ("keys", "KEY"), ("vga_text_color", "VGA_TEXT_COLOR"), ("vga_status", "VGA_STATUS"),
        ("ps2_data", "PS2_DATA"), ("ps2_status", "PS2_STATUS"), ("ps2_control", "PS2_CONTROL"),
    ]
    for name, symbol in symbols:
        block = "uart_debug" if name in uart["offsets"] else "board"
        rows.append(f"    parameter logic [31:0] MMIO_{symbol}_OFFSET = {_sv_hex(offsets[name])}; // cfg: registers.{block}.offsets.{name}")
    rd, wr = board["read_masks"], board["write_masks"]
    uart_rd, uart_wr = uart["read_masks"], uart["write_masks"]
    uart_terminal = uart["terminal"]
    bits = vga["status_bits"]
    rows.extend([
        "    // Writable/readable masks force reserved register bits to zero.",
        f"    parameter int          UART_TERMINAL_FIFO_DEPTH = {uart_terminal['fifo_depth']}; // cfg: registers.uart_debug.terminal.fifo_depth",
        "    parameter int          UART_TERMINAL_COUNT_W = $clog2(UART_TERMINAL_FIFO_DEPTH + 1);",
        f"    parameter logic [31:0] MMIO_UART_STATUS_RD_MASK = {_sv_hex(uart_rd['status'])}; // cfg: registers.uart_debug.read_masks.status",
        f"    parameter int          MMIO_UART_STATUS_RX_READY_BIT = {_uart_field(model, 'status_fields', 'rx_ready')[0]}; // cfg: registers.uart_debug.terminal.status_fields.rx_ready",
        f"    parameter int          MMIO_UART_STATUS_TX_READY_BIT = {_uart_field(model, 'status_fields', 'tx_ready')[0]}; // cfg: registers.uart_debug.terminal.status_fields.tx_ready",
        f"    parameter int          MMIO_UART_STATUS_RX_FULL_BIT = {_uart_field(model, 'status_fields', 'rx_full')[0]}; // cfg: registers.uart_debug.terminal.status_fields.rx_full",
        f"    parameter int          MMIO_UART_STATUS_TX_BUSY_BIT = {_uart_field(model, 'status_fields', 'tx_busy')[0]}; // cfg: registers.uart_debug.terminal.status_fields.tx_busy",
        f"    parameter int          MMIO_UART_STATUS_RX_COUNT_LSB = {_uart_field(model, 'status_fields', 'rx_count')[0]}; // cfg: registers.uart_debug.terminal.status_fields.rx_count",
        f"    parameter int          MMIO_UART_STATUS_RX_OVERFLOW_BIT = {_uart_field(model, 'status_fields', 'rx_overflow_seen')[0]}; // cfg: registers.uart_debug.terminal.status_fields.rx_overflow_seen",
        f"    parameter int          MMIO_UART_STATUS_RX_FRAME_ERROR_BIT = {_uart_field(model, 'status_fields', 'rx_frame_error_seen')[0]}; // cfg: registers.uart_debug.terminal.status_fields.rx_frame_error_seen",
        f"    parameter int          MMIO_UART_STATUS_TX_OVERFLOW_BIT = {_uart_field(model, 'status_fields', 'tx_overflow_seen')[0]}; // cfg: registers.uart_debug.terminal.status_fields.tx_overflow_seen",
        f"    parameter int          MMIO_UART_STATUS_ACTIVE_BIT = {_uart_field(model, 'status_fields', 'active')[0]}; // cfg: registers.uart_debug.terminal.status_fields.active",
        f"    parameter logic [31:0] MMIO_UART_RX_DATA_RD_MASK = {_sv_hex(uart_rd['rx_data'])}; // cfg: registers.uart_debug.read_masks.rx_data",
        f"    parameter logic [31:0] MMIO_UART_TX_DATA_WR_MASK = {_sv_hex(uart_wr['tx_data'])}; // cfg: registers.uart_debug.write_masks.tx_data",
        f"    parameter logic [31:0] MMIO_UART_CONTROL_WR_MASK = {_sv_hex(uart_wr['control'])}; // cfg: registers.uart_debug.write_masks.control",
        f"    parameter int          MMIO_UART_CONTROL_CLEAR_RX_BIT = {_uart_field(model, 'control_fields', 'clear_rx')[0]}; // cfg: registers.uart_debug.terminal.control_fields.clear_rx",
        f"    parameter int          MMIO_UART_CONTROL_CLEAR_ERRORS_BIT = {_uart_field(model, 'control_fields', 'clear_errors')[0]}; // cfg: registers.uart_debug.terminal.control_fields.clear_errors",
        f"    parameter logic [31:0] MMIO_HEX_WR_MASK = {_sv_hex(wr['hex0_hex5'])}; // cfg: registers.board.write_masks.hex0_hex5",
        f"    parameter logic [31:0] MMIO_LEDR_WR_MASK = {_sv_hex(wr['ledr'])}; // cfg: registers.board.write_masks.ledr",
        f"    parameter logic [31:0] MMIO_VGA_TEXT_COLOR_WR_MASK = {_sv_hex(wr['vga_text_color'])}; // cfg: registers.board.write_masks.vga_text_color",
        f"    parameter logic [31:0] MMIO_VGA_STATUS_RD_MASK = {_sv_hex(rd['vga_status'])}; // cfg: registers.board.read_masks.vga_status",
        f"    parameter int MMIO_VGA_STATUS_VISIBLE_BIT = {bits['visible']}; // cfg: registers.vga.status_bits.visible",
        f"    parameter int MMIO_VGA_STATUS_HBLANK_BIT = {bits['hblank']}; // cfg: registers.vga.status_bits.hblank",
        f"    parameter int MMIO_VGA_STATUS_VBLANK_BIT = {bits['vblank']}; // cfg: registers.vga.status_bits.vblank",
        f"    parameter int          PS2_FIFO_DEPTH = {board['ps2']['fifo_depth']}; // cfg: registers.board.ps2.fifo_depth",
        f"    parameter logic [31:0] MMIO_PS2_DATA_RD_MASK = {_sv_hex(rd['ps2_data'])}; // cfg: registers.board.read_masks.ps2_data",
        f"    parameter int          MMIO_PS2_DATA_PARITY_ERROR_BIT = {_ps2_field(model, 'data_fields', 'parity_error')[0]}; // cfg: registers.board.ps2.data_fields.parity_error",
        f"    parameter int          MMIO_PS2_DATA_FRAME_ERROR_BIT = {_ps2_field(model, 'data_fields', 'frame_error')[0]}; // cfg: registers.board.ps2.data_fields.frame_error",
        f"    parameter logic [31:0] MMIO_PS2_STATUS_RD_MASK = {_sv_hex(rd['ps2_status'])}; // cfg: registers.board.read_masks.ps2_status",
        f"    parameter int          MMIO_PS2_STATUS_VALID_BIT = {_ps2_field(model, 'status_fields', 'valid')[0]}; // cfg: registers.board.ps2.status_fields.valid",
        f"    parameter int          MMIO_PS2_STATUS_EMPTY_BIT = {_ps2_field(model, 'status_fields', 'empty')[0]}; // cfg: registers.board.ps2.status_fields.empty",
        f"    parameter int          MMIO_PS2_STATUS_FULL_BIT = {_ps2_field(model, 'status_fields', 'full')[0]}; // cfg: registers.board.ps2.status_fields.full",
        f"    parameter int          MMIO_PS2_STATUS_COUNT_LSB = {_ps2_field(model, 'status_fields', 'fifo_count')[0]}; // cfg: registers.board.ps2.status_fields.fifo_count",
        f"    parameter int          MMIO_PS2_STATUS_OVERFLOW_BIT = {_ps2_field(model, 'status_fields', 'overflow_seen')[0]}; // cfg: registers.board.ps2.status_fields.overflow_seen",
        f"    parameter int          MMIO_PS2_STATUS_PARITY_ERROR_BIT = {_ps2_field(model, 'status_fields', 'parity_error_seen')[0]}; // cfg: registers.board.ps2.status_fields.parity_error_seen",
        f"    parameter int          MMIO_PS2_STATUS_FRAME_ERROR_BIT = {_ps2_field(model, 'status_fields', 'frame_error_seen')[0]}; // cfg: registers.board.ps2.status_fields.frame_error_seen",
        f"    parameter int          MMIO_PS2_STATUS_ERROR_BIT = {_ps2_field(model, 'status_fields', 'error_seen')[0]}; // cfg: registers.board.ps2.status_fields.error_seen",
        f"    parameter logic [31:0] MMIO_PS2_CONTROL_RD_MASK = {_sv_hex(rd['ps2_control'])}; // cfg: registers.board.read_masks.ps2_control",
        f"    parameter logic [31:0] MMIO_PS2_CONTROL_WR_MASK = {_sv_hex(wr['ps2_control'])}; // cfg: registers.board.write_masks.ps2_control",
        f"    parameter int          MMIO_PS2_CONTROL_ENABLE_BIT = {_ps2_field(model, 'control_fields', 'enable')[0]}; // cfg: registers.board.ps2.control_fields.enable",
        f"    parameter int          MMIO_PS2_CONTROL_CLEAR_FIFO_BIT = {_ps2_field(model, 'control_fields', 'clear_fifo')[0]}; // cfg: registers.board.ps2.control_fields.clear_fifo",
        f"    parameter int          MMIO_PS2_CONTROL_CLEAR_ERRORS_BIT = {_ps2_field(model, 'control_fields', 'clear_errors')[0]}; // cfg: registers.board.ps2.control_fields.clear_errors",
        f"    parameter logic [31:0] FROG_VGA_TEXT_COLOR_RESET = {_sv_hex(board['reset_values']['vga_text_color'])}; // cfg: registers.board.reset_values.vga_text_color",
        SV_END,
    ])
    return "\n".join(rows)


def render_c_header(model: MemoryMapModel) -> str:
    r = model.region
    board = model.registers["board"]
    uart = model.registers["uart_debug"]
    vga = model.registers["vga"]
    rd, wr = board["read_masks"], board["write_masks"]
    uart_rd, uart_wr = uart["read_masks"], uart["write_masks"]
    offsets = {**uart["offsets"], **board["offsets"]}
    rows = [
        "/* Generated from cfg/memory_map.yaml; do not edit.",
        f" * Canonical model SHA-256: {model.canonical_sha256}",
        f" * Regenerate with: {GENERATE_COMMAND}",
        " */", "", "#ifndef FROG_MEMORY_MAP_H", "#define FROG_MEMORY_MAP_H", "",
    ]
    for name in ("imem", "dmem", "mmio", "uart_debug", "vga_text", "vga_font"):
        symbol = name.upper()
        rows.append(f"#define FROG_{symbol}_BASE {_c_hex(r(name).base)} /* cfg: regions.{name}.base */")
        rows.append(f"#define FROG_{symbol}_SIZE {_c_hex(r(name).size)} /* cfg: regions.{name}.size */")
        rows.append("")
    rows.append("/* Device-register offsets are relative to FROG_MMIO_BASE. */")
    symbols = [
        ("status", "STATUS"), ("control", "CONTROL"), ("rx_data", "RX_DATA"),
        ("tx_data", "TX_DATA"), ("debug_addr", "DEBUG_ADDR"), ("debug_data", "DEBUG_DATA"),
        ("hex0", "HEX0"), ("hex1", "HEX1"), ("hex2", "HEX2"), ("hex3", "HEX3"),
        ("hex4", "HEX4"), ("hex5", "HEX5"), ("ledr", "LEDR"), ("switches", "SW"),
        ("keys", "KEY"), ("vga_text_color", "VGA_TEXT_COLOR"), ("vga_status", "VGA_STATUS"),
        ("ps2_data", "PS2_DATA"), ("ps2_status", "PS2_STATUS"), ("ps2_control", "PS2_CONTROL"),
    ]
    for name, symbol in symbols:
        block = "uart_debug" if name in uart["offsets"] else "board"
        rows.append(f"#define FROG_MMIO_{symbol}_OFFSET {_c_hex(offsets[name])} /* cfg: registers.{block}.offsets.{name} */")
    mask = lambda group, name: _ps2_field(model, group, name)[2]
    bits = vga["status_bits"]
    rows.extend([
        "", "/* Public masks exclude reserved bits, which hardware reads as zero. */",
        f"#define FROG_MMIO_UART_STATUS_RX_READY_MASK {_c_hex(_uart_field(model, 'status_fields', 'rx_ready')[2])}",
        f"#define FROG_MMIO_UART_STATUS_TX_READY_MASK {_c_hex(_uart_field(model, 'status_fields', 'tx_ready')[2])}",
        f"#define FROG_MMIO_UART_STATUS_RX_FULL_MASK {_c_hex(_uart_field(model, 'status_fields', 'rx_full')[2])}",
        f"#define FROG_MMIO_UART_STATUS_TX_BUSY_MASK {_c_hex(_uart_field(model, 'status_fields', 'tx_busy')[2])}",
        f"#define FROG_MMIO_UART_STATUS_RX_COUNT_MASK {_c_hex(_uart_field(model, 'status_fields', 'rx_count')[2])}",
        f"#define FROG_MMIO_UART_STATUS_RX_COUNT_SHIFT {_uart_field(model, 'status_fields', 'rx_count')[0]}u",
        f"#define FROG_MMIO_UART_STATUS_RX_OVERFLOW_MASK {_c_hex(_uart_field(model, 'status_fields', 'rx_overflow_seen')[2])}",
        f"#define FROG_MMIO_UART_STATUS_RX_FRAME_ERROR_MASK {_c_hex(_uart_field(model, 'status_fields', 'rx_frame_error_seen')[2])}",
        f"#define FROG_MMIO_UART_STATUS_TX_OVERFLOW_MASK {_c_hex(_uart_field(model, 'status_fields', 'tx_overflow_seen')[2])}",
        f"#define FROG_MMIO_UART_STATUS_ACTIVE_MASK {_c_hex(_uart_field(model, 'status_fields', 'active')[2])}",
        f"#define FROG_MMIO_UART_STATUS_MASK {_c_hex(uart_rd['status'])}",
        f"#define FROG_MMIO_UART_RX_DATA_MASK {_c_hex(uart_rd['rx_data'])}",
        f"#define FROG_MMIO_UART_TX_DATA_MASK {_c_hex(uart_wr['tx_data'])}",
        f"#define FROG_MMIO_UART_CONTROL_CLEAR_RX_MASK {_c_hex(_uart_field(model, 'control_fields', 'clear_rx')[2])}",
        f"#define FROG_MMIO_UART_CONTROL_CLEAR_ERRORS_MASK {_c_hex(_uart_field(model, 'control_fields', 'clear_errors')[2])}",
        f"#define FROG_MMIO_UART_CONTROL_WR_MASK {_c_hex(uart_wr['control'])}",
        f"#define FROG_UART_TERMINAL_FIFO_DEPTH {uart['terminal']['fifo_depth']}u",
        f"#define FROG_MMIO_HEX_MASK {_c_hex(wr['hex0_hex5'])}",
        f"#define FROG_MMIO_LEDR_MASK {_c_hex(wr['ledr'])}",
        f"#define FROG_MMIO_SWITCHES_MASK {_c_hex(rd['switches'])}",
        f"#define FROG_MMIO_KEYS_MASK {_c_hex(rd['keys'])}",
        f"#define FROG_MMIO_VGA_TEXT_COLOR_MASK {_c_hex(wr['vga_text_color'])}",
        f"#define FROG_MMIO_VGA_STATUS_MASK {_c_hex(rd['vga_status'])}",
        f"#define FROG_MMIO_VGA_STATUS_VISIBLE_MASK {_c_hex(1 << bits['visible'])}",
        f"#define FROG_MMIO_VGA_STATUS_HBLANK_MASK {_c_hex(1 << bits['hblank'])}",
        f"#define FROG_MMIO_VGA_STATUS_VBLANK_MASK {_c_hex(1 << bits['vblank'])}",
        f"#define FROG_MMIO_PS2_DATA_SCAN_CODE_MASK {_c_hex(mask('data_fields', 'scan_code'))}",
        f"#define FROG_MMIO_PS2_DATA_PARITY_MASK {_c_hex(mask('data_fields', 'parity_error'))}",
        f"#define FROG_MMIO_PS2_DATA_FRAME_MASK {_c_hex(mask('data_fields', 'frame_error'))}",
        f"#define FROG_MMIO_PS2_DATA_MASK {_c_hex(rd['ps2_data'])}",
        f"#define FROG_MMIO_PS2_STATUS_VALID_MASK {_c_hex(mask('status_fields', 'valid'))}",
        f"#define FROG_MMIO_PS2_STATUS_EMPTY_MASK {_c_hex(mask('status_fields', 'empty'))}",
        f"#define FROG_MMIO_PS2_STATUS_FULL_MASK {_c_hex(mask('status_fields', 'full'))}",
        f"#define FROG_MMIO_PS2_STATUS_COUNT_MASK {_c_hex(mask('status_fields', 'fifo_count'))}",
        f"#define FROG_MMIO_PS2_STATUS_COUNT_SHIFT {_ps2_field(model, 'status_fields', 'fifo_count')[0]}u",
        f"#define FROG_MMIO_PS2_STATUS_OVERFLOW_MASK {_c_hex(mask('status_fields', 'overflow_seen'))}",
        f"#define FROG_MMIO_PS2_STATUS_PARITY_MASK {_c_hex(mask('status_fields', 'parity_error_seen'))}",
        f"#define FROG_MMIO_PS2_STATUS_FRAME_MASK {_c_hex(mask('status_fields', 'frame_error_seen'))}",
        f"#define FROG_MMIO_PS2_STATUS_ERROR_MASK {_c_hex(mask('status_fields', 'error_seen'))}",
        f"#define FROG_MMIO_PS2_STATUS_MASK {_c_hex(rd['ps2_status'])}",
        f"#define FROG_MMIO_PS2_CONTROL_ENABLE_MASK {_c_hex(mask('control_fields', 'enable'))}",
        f"#define FROG_MMIO_PS2_CONTROL_CLEAR_FIFO_MASK {_c_hex(mask('control_fields', 'clear_fifo'))}",
        f"#define FROG_MMIO_PS2_CONTROL_CLEAR_ERRORS_MASK {_c_hex(mask('control_fields', 'clear_errors'))}",
        f"#define FROG_MMIO_PS2_CONTROL_RD_MASK {_c_hex(rd['ps2_control'])}",
        f"#define FROG_MMIO_PS2_CONTROL_WR_MASK {_c_hex(wr['ps2_control'])}",
        f"#define FROG_PS2_FIFO_DEPTH {board['ps2']['fifo_depth']}u", "",
        f"#define FROG_VGA_TEXT_COLUMNS {vga['text_columns']}u",
        f"#define FROG_VGA_TEXT_ROWS {vga['text_rows']}u",
        f"#define FROG_VGA_TEXT_CELL_BYTES {vga['text_cell_bytes']}u",
        f"#define FROG_VGA_GLYPH_WIDTH {vga['glyph_width']}u",
        f"#define FROG_VGA_GLYPH_HEIGHT {vga['glyph_height']}u",
        f"#define FROG_VGA_GLYPH_COUNT {vga['glyph_count']}u", "",
        "#endif /* FROG_MEMORY_MAP_H */", "",
    ])
    return "\n".join(rows)


def render_linker_block(model: MemoryMapModel) -> str:
    rows = [LD_BEGIN, f"/* Generated from cfg/memory_map.yaml ({model.canonical_sha256}); do not edit. */", "MEMORY", "{"]
    for region in model.linker_regions():
        assert region.linker is not None
        rows.append(
            f"    {region.linker['name']} ({region.linker['attributes']}) : ORIGIN = 0x{region.base:08x}, LENGTH = 0x{region.size:08x} /* cfg: regions.{region.name} */"
        )
    rows.extend(["}", LD_END])
    return "\n".join(rows)


def _replace(text: str, begin: str, end: str, replacement: str, relative: Path) -> str:
    if begin in text or end in text:
        if text.count(begin) != 1 or text.count(end) != 1:
            raise MemoryMapError("generated-markers", f"{relative} has invalid marker count", source=str(relative))
        start, finish = text.index(begin), text.index(end) + len(end)
        return text[:start] + replacement + text[finish:]
    if relative == SV_RELATIVE:
        first = "    parameter int FROG_IMEM_SIZE_BYTES"
        last = "    parameter logic [31:0] FROG_VGA_TEXT_COLOR_RESET = 32'h0000_00f4;"
        if first in text and last in text:
            start, finish = text.index(first), text.index(last) + len(last)
            return text[:start] + replacement + text[finish:]
    if relative == LINKER_RELATIVE:
        match = re.search(r"(?ms)^MEMORY\s*\n\{.*?^\}\s*", text)
        if match:
            return text[: match.start()] + replacement + "\n\n" + text[match.end() :]
    raise MemoryMapError(
        "generated-markers",
        f"{relative} is missing its generated block markers",
        source=str(relative),
    )


def expected_consumers(repo_root: Path, model: MemoryMapModel) -> dict[Path, str]:
    sv = (repo_root / SV_RELATIVE).read_text(encoding="utf-8").replace("\r\n", "\n")
    linker = (repo_root / LINKER_RELATIVE).read_text(encoding="utf-8").replace("\r\n", "\n")
    return {
        SV_RELATIVE: _replace(sv, SV_BEGIN, SV_END, render_sv_block(model), SV_RELATIVE),
        C_RELATIVE: render_c_header(model),
        LINKER_RELATIVE: _replace(linker, LD_BEGIN, LD_END, render_linker_block(model), LINKER_RELATIVE),
    }


def _atomic_write(path: Path, text: str) -> None:
    descriptor, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as output:
            output.write(text)
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def generate_contract(repo_root: Path) -> dict[str, Any]:
    model = load_repo_model(repo_root)
    outputs = expected_consumers(repo_root, model)
    changed: list[str] = []
    for relative, expected in outputs.items():
        path = repo_root / relative
        observed = path.read_text(encoding="utf-8").replace("\r\n", "\n") if path.exists() else ""
        if observed != expected:
            _atomic_write(path, expected)
            changed.append(relative.as_posix())
    return {
        "schema": REPORT_SCHEMA, "ok": True, "action": "generate",
        "model": {"schema": MODEL_SCHEMA, "sha256": model.canonical_sha256},
        "changed": changed, "consumers": [path.as_posix() for path in outputs], "diagnostics": [],
    }


def _difference(expected: str, observed: str) -> tuple[int, str, str, str]:
    left, right = expected.splitlines(), observed.splitlines()
    for index in range(max(len(left), len(right))):
        wanted = left[index] if index < len(left) else "<missing>"
        found = right[index] if index < len(right) else "<missing>"
        if wanted != found:
            yaml_key = "generated-consumer"
            for prior in reversed(left[: index + 1]):
                match = re.search(r"cfg: ([A-Za-z0-9_.-]+)", prior)
                if match:
                    yaml_key = match.group(1)
                    break
            return index + 1, wanted, found, yaml_key
    return 1, "<unknown>", "<unknown>", "generated-consumer"


def check_contract(repo_root: Path) -> dict[str, Any]:
    try:
        model = load_repo_model(repo_root)
        outputs = expected_consumers(repo_root, model)
    except (MemoryMapError, OSError) as exc:
        error = exc if isinstance(exc, MemoryMapError) else MemoryMapError("consumer-read", str(exc))
        return {"schema": REPORT_SCHEMA, "ok": False, "action": "check", "diagnostics": [error.diagnostic()]}
    diagnostics: list[dict[str, Any]] = []
    consumers: list[dict[str, str]] = []
    for relative, expected in outputs.items():
        try:
            observed = (repo_root / relative).read_text(encoding="utf-8").replace("\r\n", "\n")
        except OSError as exc:
            diagnostics.append({
                "code": "consumer-read", "message": f"cannot read {relative}: {exc}",
                "consumer_path": relative.as_posix(), "yaml_key": "generated-consumer",
                "remediation": GENERATE_COMMAND,
            })
            consumers.append({"path": relative.as_posix(), "status": "missing"})
            continue
        if observed != expected:
            line, wanted, found, yaml_key = _difference(expected, observed)
            diagnostics.append({
                "code": "generated-drift", "message": f"{relative.as_posix()} differs at line {line}",
                "consumer_path": relative.as_posix(), "line": line, "yaml_key": yaml_key,
                "expected": wanted, "observed": found, "remediation": GENERATE_COMMAND,
            })
            consumers.append({"path": relative.as_posix(), "status": "stale"})
        else:
            consumers.append({"path": relative.as_posix(), "status": "current"})
    return {
        "schema": REPORT_SCHEMA, "ok": not diagnostics, "action": "check",
        "model": {"schema": MODEL_SCHEMA, "sha256": model.canonical_sha256},
        "consumers": consumers, "diagnostics": diagnostics,
    }


def resolve_region_reference(
    reference: dict[str, Any],
    model: MemoryMapModel,
    *,
    key: str,
) -> int:
    if "address" in reference:
        raise MemoryMapError(
            "literal-address",
            f"{key}.address duplicates the canonical memory map; use region/offset",
            yaml_key=f"{key}.address",
        )
    region_name = _string(_required(reference, "region", key), f"{key}.region")
    region = model.region(region_name)
    raw_offset = _required(reference, "offset", key)
    if isinstance(raw_offset, str):
        try:
            offset = int(raw_offset, 0)
        except ValueError as exc:
            raise MemoryMapError(
                "region-offset", f"{key}.offset is not an integer", yaml_key=f"{key}.offset"
            ) from exc
    else:
        offset = _integer(raw_offset, f"{key}.offset")
    if offset < 0 or offset + model.data_width // 8 > region.size:
        raise MemoryMapError(
            "region-offset",
            f"{key}.offset is outside region {region_name}",
            yaml_key=f"{key}.offset",
        )
    return region.base + offset


def validate_selector_manifest(manifest: dict[str, Any], model: MemoryMapModel, *, source: str) -> None:
    if manifest.get("memory_map") != CONFIG_RELATIVE.as_posix():
        raise MemoryMapError(
            "selector-memory-map", f"{source}: memory_map must be {CONFIG_RELATIVE.as_posix()}",
            yaml_key="memory_map", source=source,
        )
    declared = _mapping(manifest.get("memory_regions"), "memory_regions")
    expected = {
        item.name: {"section": item.linker["section"]}
        for item in model.image_regions()
        if item.linker
    }
    if declared != expected:
        raise MemoryMapError(
            "selector-regions", f"{source}: memory_regions must equal {expected}",
            yaml_key="memory_regions", source=source,
        )
    signature = manifest.get("expected_signature")
    if signature is not None:
        signature_mapping = _mapping(signature, "expected_signature")
        if {"address", "region", "offset"}.intersection(signature_mapping):
            resolve_region_reference(
                signature_mapping,
                model,
                key="expected_signature",
            )


def validate_generated_manifest(manifest: dict[str, Any], model: MemoryMapModel, *, source: str) -> None:
    checks = {
        "memory_map": CONFIG_RELATIVE.as_posix(),
        "memory_map_schema": MODEL_SCHEMA,
        "memory_map_sha256": model.canonical_sha256,
        "memory_regions": model.metadata([item.name for item in model.image_regions()]),
    }
    for key, expected in checks.items():
        if manifest.get(key) != expected:
            raise MemoryMapError(
                "image-memory-map", f"{source}: {key} does not match the canonical contract",
                yaml_key=key, source=source,
            )


def _emit(report: dict[str, Any], as_json: bool) -> None:
    if as_json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return
    print("RESULT: PASS" if report.get("ok") else "RESULT: FAIL")
    print(f"ACTION: memory-map-{report.get('action', 'check')}")
    for diagnostic in report.get("diagnostics", []):
        print(f"ERROR: {diagnostic.get('message')}")
        print(f"YAML KEY: {diagnostic.get('yaml_key')}")
        print(f"REMEDIATION: {diagnostic.get('remediation')}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="validate or generate the canonical FROG memory map")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true")
    action.add_argument("--generate", action="store_true")
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        report = generate_contract(args.repo_root) if args.generate else check_contract(args.repo_root)
    except MemoryMapError as exc:
        report = {
            "schema": REPORT_SCHEMA, "ok": False,
            "action": "generate" if args.generate else "check", "diagnostics": [exc.diagnostic()],
        }
    _emit(report, args.json)
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
