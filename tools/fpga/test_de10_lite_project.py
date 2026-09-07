from __future__ import annotations

import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
BOARD_ROOT = REPO_ROOT / "src" / "fpga" / "rv_cpu" / "de10_lite"

LOCATION_ASSIGNMENT_RE = re.compile(
    r"^[ \t]*set_location_assignment\s+(PIN_[A-Z0-9]+)\s+-to\s+([^\s#]+)",
    re.MULTILINE,
)


def parse_location_assignments(qsf: str) -> list[tuple[str, str]]:
    return LOCATION_ASSIGNMENT_RE.findall(qsf)


class De10LiteProjectContractTests(unittest.TestCase):
    def test_checked_in_project_contract_is_complete(self) -> None:
        required = {
            "frog_cpu_de10_lite_top.sv",
            "frog_de10_25mhz_pll.sv",
            "frog_clock_divider.sv",
            "rv_button_reset_sync.sv",
            "frog_cpu_de10_lite.qpf",
            "frog_cpu_de10_lite.qsf",
            "frog_cpu_de10_lite.sdc",
            "build.yaml",
        }
        self.assertTrue(all((BOARD_ROOT / name).is_file() for name in required))

        manifest = (BOARD_ROOT / "build.yaml").read_text(encoding="utf-8")
        for contract in (
            "schema: frog.fpga_board.v1",
            "device: 10M50DAF484C7G",
            "top: frog_cpu_de10_lite_top",
            "system_hz: 25000000",
            "default_selector: frog-welcome",
            "required_memories: [imem, dmem, vga_text, vga_font]",
            "generated_root: workdir/fpga/rv_cpu/de10_lite",
        ):
            self.assertIn(contract, manifest)

    def test_qsf_sources_resolve_and_pins_are_unique(self) -> None:
        qsf = (BOARD_ROOT / "frog_cpu_de10_lite.qsf").read_text(
            encoding="utf-8"
        )
        sources = re.findall(
            r"SYSTEMVERILOG_FILE\s+([^\s#]+)", qsf
        )
        self.assertGreaterEqual(len(sources), 30)
        missing = [
            source for source in sources
            if not (BOARD_ROOT / source).resolve().is_file()
        ]
        self.assertEqual(missing, [])

        assignments = parse_location_assignments(qsf)
        pins = [pin for pin, _ in assignments]
        targets = [target for _, target in assignments]
        self.assertEqual(len(pins), len(set(pins)), "package pins must be unique")
        target_to_pin = {target: pin for pin, target in assignments}
        self.assertEqual(
            {"UART_RXD": "PIN_AB5", "UART_TXD": "PIN_AB6"},
            {
                target: target_to_pin.get(target)
                for target in ("UART_RXD", "UART_TXD")
            },
        )
        self.assertEqual(target_to_pin.get("JOYSTICK_SW_N"), "PIN_AB7")
        self.assertIn('IO_STANDARD "3.3-V LVTTL" -to JOYSTICK_SW_N', qsf)
        self.assertIn('WEAK_PULL_UP_RESISTOR ON -to JOYSTICK_SW_N', qsf)
        self.assertEqual(
            len(targets), len(set(targets)), "top-level pin targets must be unique"
        )
        for target in (
            "MAX10_CLK1_50", "KEY[0]", "KEY[1]", "SW[9]", "LEDR[9]",
            "HEX0[0]", "HEX5[7]", "UART_RXD", "UART_TXD", "PS2_CLK",
            "PS2_DAT", "VGA_R[3]", "VGA_G[3]", "VGA_B[3]", "VGA_HS",
            "VGA_VS", "JOYSTICK_SW_N",
        ):
            self.assertIn(target, targets)

    def test_qsf_location_parser_ignores_commented_assignments(self) -> None:
        qsf = """
# set_location_assignment PIN_W9 -to UART_RXD
    # set_location_assignment PIN_W8 -to UART_TXD
  set_location_assignment PIN_AB5 -to UART_RXD
\tset_location_assignment PIN_AB6 -to UART_TXD
"""
        self.assertEqual(
            [
                ("PIN_AB5", "UART_RXD"),
                ("PIN_AB6", "UART_TXD"),
            ],
            parse_location_assignments(qsf),
        )

    def test_top_and_timing_contract_name_expected_interfaces(self) -> None:
        top = (BOARD_ROOT / "frog_cpu_de10_lite_top.sv").read_text(
            encoding="utf-8"
        )
        for port in (
            "MAX10_CLK1_50", "SW", "KEY", "LEDR", "HEX0", "HEX5",
            "UART_RXD", "UART_TXD", "PS2_CLK", "PS2_DAT", "VGA_R",
            "VGA_G", "VGA_B", "VGA_HS", "VGA_VS", "JOYSTICK_SW_N",
        ):
            self.assertRegex(top, rf"\b{re.escape(port)}\b")
        for instance in (
            "u_rv_cpu", "u_rv_memory_subsystem", "u_uart_ctrl",
            "u_rv_uart_host_ctrl", "u_frog_de10_25mhz_pll",
            "u_rv_button_reset_sync_ref",
            "u_rv_button_reset_sync_soc",
        ):
            self.assertIn(instance, top)
        self.assertIn(".rst_25MHz", top)
        self.assertIn("assign UART_TXD = packet_uart_tx", top)
        self.assertIn("uart_application_input_req", top)
        for removed_mode_marker in (
            "uart_terminal_mode", "terminal_uart_tx", "debug_uart_rst",
            "SW[9] ?", "? terminal_uart_tx",
        ):
            self.assertNotIn(removed_mode_marker, top)

        qsf = (BOARD_ROOT / "frog_cpu_de10_lite.qsf").read_text(encoding="utf-8")
        self.assertIn("uart_application_input.sv", qsf)
        self.assertNotIn("uart_terminal.sv", qsf)

        sdc = (BOARD_ROOT / "frog_cpu_de10_lite.sdc").read_text(
            encoding="utf-8"
        )
        self.assertIn("-period 20.000", sdc)
        self.assertIn("-name soc_clk_25", sdc)
        self.assertIn("-divide_by 2", sdc)
        self.assertIn("UART_RXD PS2_CLK PS2_DAT", sdc)

        self.assertIn("parameter int UART_CLKS_PER_BIT = 25", top)
        for instance in (
            "u_uart_ctrl", "u_rv_uart_host_ctrl", "u_rv_cpu",
            "u_rv_memory_subsystem",
        ):
            instance_body = top.split(instance, 1)[1].split(");", 1)[0]
            self.assertIn("(clk_25MHz)", instance_body)
            self.assertIn("(rst_soc)", instance_body)


if __name__ == "__main__":
    unittest.main()
