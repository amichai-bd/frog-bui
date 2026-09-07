"""Adversarial unit tests for the canonical cross-layer memory-map contract."""

from __future__ import annotations

import copy
from contextlib import redirect_stderr
import hashlib
import io
import json
from pathlib import Path
import shutil
import tempfile
import unittest

from tools.build import frog_builder, memory_map


REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).parent / "fixtures" / "memory_map"


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _set_path(document: object, path: list[object], value: object) -> None:
    cursor = document
    for component in path[:-1]:
        cursor = cursor[component]  # type: ignore[index]
    cursor[path[-1]] = value  # type: ignore[index]


def _copy_contract(destination: Path) -> None:
    for relative in (
        memory_map.CONFIG_RELATIVE,
        memory_map.SCHEMA_RELATIVE,
        memory_map.SV_RELATIVE,
        memory_map.C_RELATIVE,
        memory_map.LINKER_RELATIVE,
    ):
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / relative, target)


class MemoryMapContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.text = (REPO_ROOT / memory_map.CONFIG_RELATIVE).read_text(encoding="utf-8")
        cls.document = memory_map.parse_yaml(
            cls.text, source=memory_map.CONFIG_RELATIVE.as_posix()
        )

    def test_checked_in_model_preserves_committed_architecture(self) -> None:
        model = memory_map.load_repo_model(REPO_ROOT)
        self.assertEqual((model.address_width, model.data_width, model.endianness), (32, 32, "little"))
        expected_regions = {
            "imem": (0, 0x00000000, 0x00010000, "rx", None, "program", {"name": "IMEM", "attributes": "rx", "section": ".text"}),
            "dmem": (1, 0x10000000, 0x00010000, "rw", None, "data", {"name": "DMEM", "attributes": "rw", "section": ".data"}),
            "mmio": (2, 0x20000000, 0x00010000, "mmio", None, "none", None),
            "uart_ctrl": (3, 0x20000000, 0x00000100, "mmio", "mmio", "none", None),
            "vga_text": (4, 0x20001000, 0x00001000, "rw", "mmio", "display_text", {"name": "VGA_TEXT", "attributes": "rw", "section": ".vga_text"}),
            "vga_font": (5, 0x20002000, 0x00001000, "rw", "mmio", "display_font", {"name": "VGA_FONT", "attributes": "rw", "section": ".vga_font"}),
        }
        self.assertEqual(
            {
                name: (
                    region.order, region.base, region.size, region.access,
                    region.parent, region.image, region.linker,
                )
                for name, region in model.regions.items()
            },
            expected_regions,
        )
        self.assertEqual(
            model.registers["uart_ctrl"],
            {
                "base_region": "uart_ctrl",
                "access_width": 32,
                "behavior": "unified_packet_transport_with_application_input_fifo",
                "offsets": {
                    "status": 0x00, "control": 0x04, "rx_data": 0x08,
                    "tx_data": 0x0C, "debug_addr": 0x10, "debug_data": 0x14,
                },
                "access": {
                    "status": "ro", "control": "wo_w1p",
                    "rx_data": "ro_pop_on_read", "tx_data": "reserved",
                    "debug_addr": "reserved", "debug_data": "reserved",
                },
                "read_masks": {"status": 0x3F5, "rx_data": 0xFF},
                "write_masks": {"control": 0x3},
                "application_input": {
                    "fifo_depth": 16,
                    "data_fields": {"data": "7:0"},
                    "status_fields": {
                        "ready": 0, "full": 2, "count": "8:4",
                        "overflow_seen": 9,
                    },
                    "control_fields": {"clear_rx": 0, "clear_errors": 1},
                },
            },
        )
        board = model.registers["board"]
        self.assertEqual((board["base_region"], board["access_width"]), ("mmio", 32))
        self.assertEqual(
            board["offsets"],
            {
                "hex0": 0x20, "hex1": 0x24, "hex2": 0x28, "hex3": 0x2C,
                "hex4": 0x30, "hex5": 0x34, "ledr": 0x38, "switches": 0x3C,
                "keys": 0x40, "vga_text_color": 0x44, "vga_status": 0x48,
                "ps2_data": 0x4C, "ps2_status": 0x50, "ps2_control": 0x54,
                "joystick_x": 0x58, "joystick_y": 0x5c, "joystick_status": 0x60,
            },
        )
        self.assertEqual(
            board["access"],
            {
                "hex0_hex5": "rw", "ledr": "rw", "switches": "ro",
                "keys": "ro", "vga_text_color": "rw", "vga_status": "ro",
                "ps2_data": "ro_pop_on_read", "ps2_status": "ro",
                "ps2_control": "rw_w1p",
                "joystick_x": "ro", "joystick_y": "ro", "joystick_status": "ro",
            },
        )
        self.assertEqual(
            board["read_masks"],
            {
                "hex0_hex5": 0xFF, "ledr": 0x3FF, "switches": 0x3FF,
                "keys": 0x3, "vga_text_color": 0xFF, "vga_status": 0x7,
                "ps2_data": 0x3FF, "ps2_status": 0xFFF, "ps2_control": 0x1,
                "joystick_x": 0xfff, "joystick_y": 0xfff, "joystick_status": 1,
            },
        )
        self.assertEqual(
            board["write_masks"],
            {"hex0_hex5": 0xFF, "ledr": 0x3FF, "vga_text_color": 0xFF, "ps2_control": 0x7},
        )
        self.assertEqual(
            board["reset_values"],
            {"hex0_hex5": 0, "ledr": 0, "vga_text_color": 0xF4, "ps2_control": 0},
        )
        self.assertEqual(
            board["ps2"],
            {
                "fifo_depth": 8,
                "data_fields": {"scan_code": "7:0", "parity_error": 8, "frame_error": 9},
                "status_fields": {
                    "valid": 0, "empty": 1, "full": 2, "fifo_count": "6:3",
                    "overflow_seen": 7, "parity_error_seen": 8,
                    "frame_error_seen": 9, "error_seen": 10,
                    "clock_activity_seen": 11,
                },
                "control_fields": {
                    "enable": {"bit": 0, "access": "rw", "readback": "persistent"},
                    "clear_fifo": {"bit": 1, "access": "w1p", "readback": "zero"},
                    "clear_errors": {"bit": 2, "access": "w1p", "readback": "zero"},
                },
            },
        )
        self.assertEqual(
            model.registers["vga"],
            {
                "text_base_region": "vga_text", "font_base_region": "vga_font",
                "text_columns": 80, "text_rows": 30, "text_cell_bytes": 1,
                "glyph_width": 8, "glyph_height": 16, "glyph_count": 256,
                "timing": {
                    "pixel_clock_hz": 25_000_000,
                    "h_visible": 640, "h_front_porch": 16, "h_sync": 96,
                    "h_back_porch": 48, "h_total": 800,
                    "v_visible": 480, "v_front_porch": 10, "v_sync": 2,
                    "v_back_porch": 33, "v_total": 525,
                    "hsync_active_low": True, "vsync_active_low": True,
                },
                "status_bits": {"visible": 0, "hblank": 1, "vblank": 2},
            },
        )

    def test_invalid_mutation_fixtures_fail_with_specific_codes(self) -> None:
        cases = json.loads((FIXTURES / "invalid_cases.json").read_text(encoding="utf-8"))
        for case in cases:
            with self.subTest(case=case["name"]):
                document = copy.deepcopy(self.document)
                _set_path(document, case["path"], case["value"])
                with self.assertRaises(memory_map.MemoryMapError) as raised:
                    memory_map.MemoryMapModel(document, source=case["name"])
                self.assertEqual(raised.exception.code, case["code"])
                self.assertNotEqual(raised.exception.yaml_key, "<document>")

    def test_strict_subtrees_reject_false_pass_shapes(self) -> None:
        mutations = (
            (["registers", "board", "access", "ledr"], "write_only", "register-access"),
            (["registers", "board", "ps2", "fifo_depth"], 16, "fifo-depth"),
            (["registers", "board", "ps2", "control_fields", "enable", "readback"], "zero", "field-access"),
            (["registers", "vga", "text_columns"], 79, "vga-geometry"),
            (["registers", "vga", "glyph_width"], 9, "vga-layout"),
        )
        for path, value, code in mutations:
            with self.subTest(path=path):
                document = copy.deepcopy(self.document)
                _set_path(document, path, value)
                with self.assertRaises(memory_map.MemoryMapError) as raised:
                    memory_map.MemoryMapModel(document)
                self.assertEqual(raised.exception.code, code)
        document = copy.deepcopy(self.document)
        document["registers"]["vga"]["timing"]["undeclared"] = 1
        with self.assertRaises(memory_map.MemoryMapError) as raised:
            memory_map.MemoryMapModel(document)
        self.assertEqual(raised.exception.code, "schema-additional-property")

        schema = json.loads(
            (REPO_ROOT / memory_map.SCHEMA_RELATIVE).read_text(encoding="utf-8")
        )
        self.assertFalse(schema["additionalProperties"])
        self.assertFalse(schema["properties"]["registers"]["additionalProperties"])
        self.assertFalse(schema["$defs"]["boardBlock"]["additionalProperties"])

    def test_malformed_numeric_and_duplicate_yaml_keys_never_parse(self) -> None:
        malformed = self.text.replace("base: 0x00000000", "base: 0xG0000000", 1)
        with self.assertRaises(memory_map.YamlContractError) as raised:
            memory_map.parse_yaml(malformed, source="malformed.yaml")
        self.assertEqual(raised.exception.code, "yaml-number")

        duplicate = "schema: frog.memory_map.v1\nschema: frog.memory_map.v1\n"
        with self.assertRaises(memory_map.YamlContractError) as raised:
            memory_map.parse_yaml(duplicate, source="duplicate.yaml")
        self.assertEqual(raised.exception.code, "yaml-duplicate-key")

    def test_explicit_order_makes_hash_and_rendering_source_order_independent(self) -> None:
        normal = memory_map.MemoryMapModel(copy.deepcopy(self.document))
        reordered_document = copy.deepcopy(self.document)
        reordered_document["regions"].reverse()
        reordered = memory_map.MemoryMapModel(reordered_document)
        self.assertEqual(normal.canonical_sha256, reordered.canonical_sha256)
        self.assertEqual(memory_map.render_sv_block(normal), memory_map.render_sv_block(reordered))
        self.assertEqual(memory_map.render_c_header(normal), memory_map.render_c_header(reordered))
        self.assertEqual(memory_map.render_linker_block(normal), memory_map.render_linker_block(reordered))

    def test_one_canonical_value_changes_outputs_and_build_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _copy_contract(root)
            config = root / memory_map.CONFIG_RELATIVE
            changed_text = config.read_text(encoding="utf-8").replace(
                "base: 0x10000000", "base: 0x10010000", 1
            )
            config.write_text(changed_text, encoding="utf-8")
            report = memory_map.generate_contract(root)
            self.assertEqual(
                set(report["changed"]),
                {
                    memory_map.SV_RELATIVE.as_posix(),
                    memory_map.C_RELATIVE.as_posix(),
                    memory_map.LINKER_RELATIVE.as_posix(),
                },
            )
            self.assertIn("1001_0000", (root / memory_map.SV_RELATIVE).read_text(encoding="utf-8"))
            self.assertIn("0x10010000u", (root / memory_map.C_RELATIVE).read_text(encoding="utf-8"))
            self.assertIn("ORIGIN = 0x10010000", (root / memory_map.LINKER_RELATIVE).read_text(encoding="utf-8"))
            changed = memory_map.load_repo_model(root)
            self.assertEqual(changed.metadata(["dmem"])["dmem"]["base"], 0x10010000)
            self.assertEqual(
                memory_map.resolve_region_reference(
                    {"region": "dmem", "offset": "0x0"},
                    changed,
                    key="expected_signature",
                ),
                0x10010000,
            )

    def test_check_is_write_free_and_generation_is_idempotent(self) -> None:
        paths = [
            REPO_ROOT / relative
            for relative in (
                memory_map.CONFIG_RELATIVE,
                memory_map.SCHEMA_RELATIVE,
                memory_map.SV_RELATIVE,
                memory_map.C_RELATIVE,
                memory_map.LINKER_RELATIVE,
            )
        ]
        before = {path: (_sha256(path), path.stat().st_mtime_ns) for path in paths}
        report = memory_map.check_contract(REPO_ROOT)
        after = {path: (_sha256(path), path.stat().st_mtime_ns) for path in paths}
        self.assertTrue(report["ok"], report)
        self.assertEqual(before, after)

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _copy_contract(root)
            generated = memory_map.generate_contract(root)
            self.assertEqual(generated["changed"], [])

    def test_stale_consumer_is_a_hard_failure_with_remediation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            _copy_contract(root)
            stale = root / memory_map.C_RELATIVE
            stale.write_text(stale.read_text(encoding="utf-8") + "/* stale */\n", encoding="utf-8")
            report = memory_map.check_contract(root)
        self.assertFalse(report["ok"])
        diagnostic = report["diagnostics"][0]
        self.assertEqual(diagnostic["code"], "generated-drift")
        self.assertEqual(diagnostic["consumer_path"], memory_map.C_RELATIVE.as_posix())
        self.assertIn("-memory_map_generate", diagnostic["remediation"])

    def test_checked_in_selectors_use_canonical_regions_not_address_literals(self) -> None:
        model = memory_map.load_repo_model(REPO_ROOT)
        manifests = sorted(
            (REPO_ROOT / "src" / "sw" / "assets" / "software_images").glob(
                "*.manifest.json"
            )
        )
        self.assertGreaterEqual(len(manifests), 5)
        for path in manifests:
            with self.subTest(path=path.name):
                manifest = json.loads(path.read_text(encoding="utf-8"))
                memory_map.validate_selector_manifest(
                    manifest, model, source=path.relative_to(REPO_ROOT).as_posix()
                )
        literal = {
            "region": "dmem",
            "offset": "0x0",
            "address": "0x10000000",
        }
        with self.assertRaises(memory_map.MemoryMapError) as raised:
            memory_map.resolve_region_reference(
                literal, model, key="expected_signature"
            )
        self.assertEqual(raised.exception.code, "literal-address")

    def test_builder_action_rejects_unknown_flags_without_checking(self) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr):
            result = frog_builder.main(["-memory_map_check", "-bogus"])
        self.assertEqual(result, 2)
        self.assertIn("unrecognized arguments", stderr.getvalue())

    def test_generated_manifest_metadata_is_exact_and_hash_bound(self) -> None:
        model = memory_map.load_repo_model(REPO_ROOT)
        manifest = {
            "memory_map": memory_map.CONFIG_RELATIVE.as_posix(),
            "memory_map_schema": memory_map.MODEL_SCHEMA,
            "memory_map_sha256": model.canonical_sha256,
            "memory_regions": model.metadata(
                [region.name for region in model.image_regions()]
            ),
        }
        memory_map.validate_generated_manifest(manifest, model, source="fixture")
        manifest["memory_map_sha256"] = "0" * 64
        with self.assertRaises(memory_map.MemoryMapError) as raised:
            memory_map.validate_generated_manifest(manifest, model, source="fixture")
        self.assertEqual(raised.exception.yaml_key, "memory_map_sha256")


if __name__ == "__main__":
    unittest.main()
