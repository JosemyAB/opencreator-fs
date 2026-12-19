import json
import pathlib
import textwrap
import unittest

import jinja2

ROOT = pathlib.Path(__file__).resolve().parents[1]
MISC = ROOT / "fs" / "usr" / "data" / "config" / "printer.misc.cfg"
CREATOR5 = ROOT / "fs" / "usr" / "data" / "config" / "printer.creator5.cfg"
BASE = ROOT / "fs" / "usr" / "data" / "config" / "printer.base.cfg"
FLUIDD = ROOT / "fs" / "usr" / "data" / "opencreator" / "fluidd" / "macros.json"
ON_OFF = "On / Off"


def macro(name):
    section = MISC.read_text(encoding="utf-8").split("[gcode_macro %s]\n" % name, 1)[1].split("\n[", 1)[0]
    return textwrap.dedent(section.split("gcode:\n", 1)[1])


def render(name, printer):
    said = []

    def respond_info(message):
        # Klipper's version also renders as an empty string
        said.append(message)
        return ""
    out = jinja2.Environment("{%", "%}", "{", "}").from_string(macro(name)).render(
        printer=printer, params={}, action_respond_info=respond_info)
    lines = [line.strip() for line in out.splitlines()
             if line.strip() and not line.strip().startswith("#")]
    return said, lines


def misc_printer(light):
    printer = {"output_pin %s" % name: {"value": 0.} for name in (
        "flow_calibration", "purge", "purge_line", "bed_leveling", "bed_soak",
        "clog_detection", "lower_bed_on_end", "quiet_mode", "chamber_wait", "door_notify")}
    # light=None models a Kalico without the chamber_light switch (default off).
    if light is not None:
        printer["output_pin chamber_light"] = {"value": float(light)}
    return printer


class ChamberLightSwitchTest(unittest.TestCase):
    def test_default_is_off(self):
        text = CREATOR5.read_text(encoding="utf-8")
        self.assertIn("\n#chamber_light_default: False\n", text)

    def test_misc_status_shows_the_chamber_light_switch(self):
        for light, shown in ((True, "ON"), (False, "OFF"), (None, "OFF")):
            with self.subTest(light=light):
                said, lines = render("C5_MISC", misc_printer(light))
                self.assertEqual(len(said), 1)
                self.assertIn("runout delay: OFF; chamber light: %s" % shown,
                              said[0])
                self.assertEqual(lines, ["C5_DOORS"])

    def test_on_and_off_set_the_switch_then_show_the_status(self):
        self.assertEqual(render("C5_MISC_CHAMBER_LIGHT_ON", {})[1],
                         ["SET_PIN PIN=chamber_light VALUE=1", "C5_MISC"])
        self.assertEqual(render("C5_MISC_CHAMBER_LIGHT_OFF", {})[1],
                         ["SET_PIN PIN=chamber_light VALUE=0", "C5_MISC"])

    def test_existing_chamber_led_and_set_led_control_remain(self):
        self.assertIn("[led chamber_led]\nwhite_pin: PB5\n",
                      BASE.read_text(encoding="utf-8"))
        self.assertNotIn("permanent", BASE.read_text(encoding="utf-8").split(
            "[led chamber_led]", 1)[1].split("\n[", 1)[0])

    def test_fluidd_lists_both_in_the_on_off_group(self):
        data = json.loads(FLUIDD.read_text(encoding="utf-8"))
        group = next(c["id"] for c in data["categories"] if c["name"] == ON_OFF)
        entries = {e["name"]: e for e in data["stored"]}
        for name in ("C5_MISC_CHAMBER_LIGHT_ON", "C5_MISC_CHAMBER_LIGHT_OFF"):
            with self.subTest(name=name):
                self.assertEqual(entries[name]["categoryId"], group)
                self.assertTrue(entries[name]["visible"])
                self.assertIn("[gcode_macro %s]" % name, MISC.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
