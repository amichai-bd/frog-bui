"""Builder ADC generation failure and clean-checkout source contracts."""
from pathlib import Path
import tempfile
import unittest
from unittest import mock
import xml.etree.ElementTree as ET

from tools.build import quartus_flow


class JoystickAdcTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        repo = Path(__file__).resolve().parents[2]
        manifest = quartus_flow.load_board_manifest(repo / quartus_flow.BOARD_MANIFEST)
        self.adc = manifest["adc_ip"]
        self.plan = {"manifest": manifest, "project_dir": root, "flow_root": root}

    def test_qsys_enables_only_required_channels_and_exports_streams(self):
        repo = Path(__file__).resolve().parents[2]
        plan = quartus_flow.build_plan(repo, "frog-welcome", "quartus_synth")
        source = repo / quartus_flow.BOARD_MANIFEST.parent / self.adc["source"]
        self.assertIn(source.resolve(), [p.resolve() for p in plan["source_paths"]])
        root = ET.parse(source).getroot()
        module = root.find("module")
        self.assertEqual(module.attrib["kind"], "altera_modular_adc")
        params = {p.attrib["name"]: p.attrib["value"] for p in module.findall("parameter")}
        self.assertEqual(params["CORE_VAR"], "3")
        self.assertEqual(params["clkdiv"], "2")
        self.assertEqual(params["ip_is_for_which_adc"], "1")
        self.assertEqual({k for k, v in params.items() if k.startswith("use_ch") and v == "true"},
                         {"use_ch1", "use_ch2"})
        self.assertEqual({p.attrib["name"] for p in root.findall("interface")},
                         {"clock", "reset_sink", "adc_pll_clock", "adc_pll_locked", "command", "response"})

    def test_missing_generator_fails(self):
        with mock.patch.object(quartus_flow.shutil, "which", return_value=None):
            with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "qsys-generate is missing"):
                quartus_flow._generate_adc_ip(self.plan, str(self.plan["flow_root"] / "missing"))

    def test_failed_generation_and_missing_qip_are_not_success(self):
        for result in [{"ok": False, "output": "vendor failure"},
                       {"ok": True, "output": "missing output"}]:
            with self.subTest(result=result), \
                 mock.patch.object(quartus_flow.shutil, "which", return_value="qsys-generate"), \
                 mock.patch.object(quartus_flow, "_run_command", return_value=result):
                with self.assertRaisesRegex(quartus_flow.QuartusFlowError, "ADC IP generation failed"):
                    quartus_flow._generate_adc_ip(self.plan, "quartus_map")
                self.assertEqual((self.plan["flow_root"] / "reports/adc-ip.log").read_text(), result["output"])

    def test_generation_command_and_required_output(self):
        def generate(command, cwd, timeout):
            self.assertEqual(command[1:], ["frog_joystick_adc.qsys", "--synthesis=VERILOG",
                                          "--output-directory=frog_joystick_adc"])
            self.assertEqual(cwd, self.plan["project_dir"])
            self.assertEqual(timeout, 300)
            qip = cwd / self.adc["qip"]
            qip.parent.mkdir(parents=True)
            qip.write_text("# generated QIP")
            return {"ok": True, "output": "generated"}
        with mock.patch.object(quartus_flow.shutil, "which", return_value="qsys-generate"), \
             mock.patch.object(quartus_flow, "_run_command", side_effect=generate):
            report = quartus_flow._generate_adc_ip(self.plan, "quartus_map")
            self.assertTrue(report["ok"])
            self.assertTrue(report["required"])


if __name__ == "__main__":
    unittest.main()
