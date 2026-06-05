import os
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
RHINO_DIR = os.path.join(ROOT_DIR, "rhino")
SRC_DIR = os.path.join(ROOT_DIR, "src")
for path in (RHINO_DIR, SRC_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

import metric_screw_common


class FakeRhinoScriptSyntax:
    def __init__(self):
        self.groups = []
        self.members = []

    def AddGroup(self, name):
        self.groups.append(name)
        return name

    def AddObjectsToGroup(self, object_ids, group_name):
        self.members.append((list(object_ids), group_name))
        return True


class FakeRhinoPrintableThreads:
    LAYER_ROOT = "PrintableThreads"

    def __init__(self):
        self.calls = []
        self.rs = FakeRhinoScriptSyntax()

    def _color(self, r, g, b):
        return (r, g, b)

    def create_nurbs_threaded_hex_bolt_breps(
        self,
        nominal,
        pitch,
        offset,
        thread_length,
        head_length,
        head_across_flats,
        radial_samples,
        axial_samples_per_pitch,
        hand,
        head_chamfer=1.0,
    ):
        self.calls.append(
            (
                "hex",
                nominal,
                pitch,
                offset,
                thread_length,
                head_length,
                head_across_flats,
                radial_samples,
                axial_samples_per_pitch,
                hand,
                head_chamfer,
            )
        )
        return [("hex_brep", "hex_name")], "hex_name"

    def create_nurbs_bolt_thread_breps(
        self,
        nominal,
        pitch,
        offset,
        thread_length,
        radial_samples,
        axial_samples_per_pitch,
        hand,
    ):
        self.calls.append(
            (
                "thread",
                nominal,
                pitch,
                offset,
                thread_length,
                radial_samples,
                axial_samples_per_pitch,
                hand,
            )
        )
        return [("thread_brep", "thread_name")], "thread_name"

    def add_rhino_brep_object(self, brep, name, layer, color=None):
        self.calls.append(("add", brep, name, layer, color))
        return "object:%s" % name


class NurbsMetricScrewTest(unittest.TestCase):
    def test_m3_coarse_defaults_are_available(self):
        spec = metric_screw_common.metric_screw_spec("M3")
        self.assertEqual("M3", spec["name"])
        self.assertEqual(3.0, spec["nominal"])
        self.assertEqual(0.5, spec["pitch"])
        self.assertEqual(5.5, spec["head_across_flats"])
        self.assertEqual(2.0, spec["head_length"])
        self.assertEqual(spec, metric_screw_common.metric_screw_spec("3"))
        self.assertEqual(spec, metric_screw_common.metric_screw_spec("m3"))

    def test_small_metric_defaults_use_quality_floor(self):
        self.assertGreaterEqual(metric_screw_common.default_radial_samples(1.6), 48)
        self.assertGreaterEqual(metric_screw_common.default_radial_samples(3.0), 48)
        self.assertEqual(0, metric_screw_common.default_radial_samples(3.0) % 2)
        self.assertEqual(12, metric_screw_common.default_axial_samples_per_pitch(3.0))

    def test_hex_head_uses_m3_pitch_and_defaults(self):
        fake = FakeRhinoPrintableThreads()

        with redirect_stdout(StringIO()):
            result = metric_screw_common.create_nurbs_metric_screw_from_values(
                fake,
                "M3",
                "HexHead",
                thread_length=8.0,
                offset=0.0,
                hand="right",
                radial_samples=36,
                axial_samples_per_pitch=8,
            )

        self.assertEqual(["object:M3_hex_name"], result)
        self.assertEqual(
            ("hex", 3.0, 0.5, 0.0, 8.0, 2.0, 5.5, 36, 8, "right", 0.225),
            fake.calls[0],
        )
        self.assertEqual("PrintableThreads::NURBS metric screws", fake.calls[1][3])

    def test_thread_only_uses_m3_pitch(self):
        fake = FakeRhinoPrintableThreads()

        with redirect_stdout(StringIO()):
            result = metric_screw_common.create_nurbs_metric_screw_from_values(
                fake,
                "M3",
                "ThreadOnly",
                thread_length=8.0,
                offset=0.05,
                hand="left",
                radial_samples=36,
                axial_samples_per_pitch=8,
            )

        self.assertEqual(["object:M3_thread_name"], result)
        self.assertEqual(("thread", 3.0, 0.5, 0.05, 8.0, 36, 8, "left"), fake.calls[0])
        self.assertEqual("PrintableThreads::NURBS metric screw threads", fake.calls[1][3])

    def test_small_metric_table_dispatches_all_supported_styles(self):
        for size_name in ("M1.6", "M2", "M3"):
            for style in ("HexHead", "ThreadOnly"):
                with self.subTest(size_name=size_name, style=style):
                    fake = FakeRhinoPrintableThreads()
                    with redirect_stdout(StringIO()):
                        result = metric_screw_common.create_nurbs_metric_screw_from_values(
                            fake,
                            size_name,
                            style,
                            thread_length=8.0,
                            offset=0.0,
                            hand="right",
                        )
                    self.assertEqual(1, len(result))
                    self.assertIn(fake.calls[0][0], ("hex", "thread"))

    def test_rejects_impossible_m3_offset(self):
        fake = FakeRhinoPrintableThreads()
        with self.assertRaises(ValueError):
            metric_screw_common.create_nurbs_metric_screw_from_values(
                fake,
                "M3",
                "ThreadOnly",
                thread_length=8.0,
                offset=99.0,
            )


if __name__ == "__main__":
    unittest.main()
