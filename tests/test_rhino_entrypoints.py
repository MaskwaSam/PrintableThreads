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

import rhino_printable_threads
import metric_screw_common


class FakeRhinoScriptSyntax:
    def AddGroup(self, name):
        return name

    def AddObjectsToGroup(self, object_ids, group_name):
        return True


class FakeNut:
    name = "fake_mesh_nut"


class FakeRhinoDocument:
    ModelUnitSystem = "Millimeters"


class FakeRhinoForDocumentFallback:
    class UnitSystem:
        Millimeters = "Millimeters"

    class RhinoDoc:
        ActiveDoc = FakeRhinoDocument()


class FakeScriptContextWithoutDoc:
    doc = None


class RhinoEntryPointTest(unittest.TestCase):
    def patch_module(self, **replacements):
        original = {}
        for name, value in replacements.items():
            original[name] = getattr(rhino_printable_threads, name)
            setattr(rhino_printable_threads, name, value)
        self.addCleanup(lambda: [setattr(rhino_printable_threads, name, value) for name, value in original.items()])

    def test_nurbs_hex_nut_entrypoint_passes_sample_counts(self):
        calls = {}

        def fake_nurbs_breps(
            nominal,
            pitch,
            offset,
            nut_length,
            across_flats,
            radial_samples,
            axial_samples_per_pitch,
            hand,
            outer_chamfer=1.0,
            entry_chamfer=0.0,
        ):
            calls["samples"] = (radial_samples, axial_samples_per_pitch)
            return [("fake_brep", "fake_nurbs_nut")], "fake_nurbs_nut"

        self.patch_module(
            get_common_options=lambda label="mesh": (12.0, 3.5, 0.2, "right", 24, 8),
            get_hex_nut_options=lambda nominal, pitch: (12.0, 22.0, 0.9, 0.0),
            create_nurbs_threaded_hex_nut_breps=fake_nurbs_breps,
            add_rhino_brep_object=lambda brep, name, layer, color=None: name,
            _color=lambda r, g, b: (r, g, b),
            rs=FakeRhinoScriptSyntax(),
        )

        with redirect_stdout(StringIO()):
            result = rhino_printable_threads.create_nurbs_hex_nut()
        self.assertEqual(["fake_nurbs_nut"], result)
        self.assertEqual((24, 8), calls["samples"])

    def test_model_unit_check_uses_active_doc_when_scriptcontext_doc_is_none(self):
        FakeScriptContextWithoutDoc.doc = None
        self.patch_module(Rhino=FakeRhinoForDocumentFallback, sc=FakeScriptContextWithoutDoc)

        rhino_printable_threads.ensure_model_units_mm()

        self.assertIs(FakeScriptContextWithoutDoc.doc, FakeRhinoForDocumentFallback.RhinoDoc.ActiveDoc)

    def test_mesh_hex_nut_entrypoint_still_uses_mesh_builder(self):
        calls = {}

        def fake_meshes(
            nominal,
            pitch,
            offset,
            nut_length,
            across_flats,
            radial_segments,
            axial_segments_per_pitch,
            hand,
            outer_chamfer=1.0,
            entry_chamfer=0.0,
        ):
            calls["segments"] = (radial_segments, axial_segments_per_pitch)
            return ["fake_mesh"], FakeNut(), [], "fake_mesh_nut"

        self.patch_module(
            get_common_options=lambda label="mesh": (12.0, 3.5, 0.2, "right", 24, 8),
            get_hex_nut_options=lambda nominal, pitch: (12.0, 22.0, 0.9, 0.0),
            create_threaded_hex_nut_meshes=fake_meshes,
            add_rhino_mesh_object=lambda mesh, name, layer, color=None: name,
            _color=lambda r, g, b: (r, g, b),
            rs=FakeRhinoScriptSyntax(),
        )

        with redirect_stdout(StringIO()):
            result = rhino_printable_threads.create_mesh_hex_nut()
        self.assertEqual(["fake_mesh_nut"], result)
        self.assertEqual((24, 8), calls["segments"])

    def test_nurbs_bolt_entrypoint_passes_sample_counts(self):
        calls = {}

        def fake_bolt_breps(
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
            calls["samples"] = (radial_samples, axial_samples_per_pitch)
            calls["sizes"] = (thread_length, head_length, head_across_flats, head_chamfer)
            return [("fake_brep", "fake_nurbs_bolt")], "fake_nurbs_bolt"

        self.patch_module(
            get_common_options=lambda label="mesh": (12.0, 3.5, 0.2, "right", 24, 8),
            get_real=lambda prompt, default, minimum=None: 8.0,
            get_bolt_head_options=lambda nominal, pitch: (6.0, 22.0, 0.9),
            create_nurbs_threaded_hex_bolt_breps=fake_bolt_breps,
            add_rhino_brep_object=lambda brep, name, layer, color=None: name,
            _color=lambda r, g, b: (r, g, b),
            rs=FakeRhinoScriptSyntax(),
        )

        with redirect_stdout(StringIO()):
            result = rhino_printable_threads.create_nurbs_bolt()
        self.assertEqual(["fake_nurbs_bolt"], result)
        self.assertEqual((24, 8), calls["samples"])
        self.assertEqual((8.0, 6.0, 22.0, 0.9), calls["sizes"])

    def test_nurbs_bolt_thread_entrypoint_passes_sample_counts(self):
        calls = {}

        def fake_thread_breps(
            nominal,
            pitch,
            offset,
            thread_length,
            radial_samples,
            axial_samples_per_pitch,
            hand,
        ):
            calls["samples"] = (radial_samples, axial_samples_per_pitch)
            calls["thread_length"] = thread_length
            return [("fake_brep", "fake_nurbs_bolt_thread")], "fake_nurbs_bolt_thread"

        self.patch_module(
            get_common_options=lambda label="mesh": (12.0, 3.5, 0.2, "right", 24, 8),
            get_real=lambda prompt, default, minimum=None: 8.0,
            create_nurbs_bolt_thread_breps=fake_thread_breps,
            add_rhino_brep_object=lambda brep, name, layer, color=None: name,
            _color=lambda r, g, b: (r, g, b),
            rs=FakeRhinoScriptSyntax(),
        )

        with redirect_stdout(StringIO()):
            result = rhino_printable_threads.create_nurbs_bolt_thread()
        self.assertEqual(["fake_nurbs_bolt_thread"], result)
        self.assertEqual((24, 8), calls["samples"])
        self.assertEqual(8.0, calls["thread_length"])

    def test_nurbs_bolt_thread_cutter_entrypoint_passes_sample_counts(self):
        calls = {}

        def fake_thread_cutter_breps(
            nominal,
            pitch,
            offset,
            thread_length,
            radial_samples,
            axial_samples_per_pitch,
            hand,
            cutter_overrun=2.0,
        ):
            calls["samples"] = (radial_samples, axial_samples_per_pitch)
            calls["thread_length"] = thread_length
            calls["cutter_overrun"] = cutter_overrun
            return [("fake_brep", "fake_nurbs_bolt_thread_cutter")], "fake_nurbs_bolt_thread_cutter"

        real_values = [8.0, 3.5]

        self.patch_module(
            get_common_options=lambda label="mesh": (12.0, 3.5, 0.2, "right", 24, 8),
            get_real=lambda prompt, default, minimum=None: real_values.pop(0),
            create_nurbs_bolt_thread_cutter_breps=fake_thread_cutter_breps,
            add_rhino_brep_object=lambda brep, name, layer, color=None: name,
            _color=lambda r, g, b: (r, g, b),
            rs=FakeRhinoScriptSyntax(),
        )

        with redirect_stdout(StringIO()):
            result = rhino_printable_threads.create_nurbs_bolt_thread_cutter()
        self.assertEqual(["fake_nurbs_bolt_thread_cutter"], result)
        self.assertEqual((24, 8), calls["samples"])
        self.assertEqual(8.0, calls["thread_length"])
        self.assertEqual(3.5, calls["cutter_overrun"])

    def test_nurbs_bolt_cutter_entrypoint_forwards_head_and_cutter_options(self):
        calls = {}

        def fake_cutter_breps(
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
            head_clearance=0.2,
            cutter_overrun=2.0,
        ):
            calls["args"] = (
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
                head_clearance,
                cutter_overrun,
            )
            return [("head_brep", "head_cutter"), ("thread_brep", "thread_cutter")]

        real_values = [8.0, 0.3, 3.5]

        self.patch_module(
            get_common_options=lambda label="mesh": (12.0, 3.5, 0.2, "right", 24, 8),
            get_real=lambda prompt, default, minimum=None: real_values.pop(0),
            get_bolt_head_options=lambda nominal, pitch: (6.0, 22.0, 0.9),
            create_nurbs_hex_bolt_recess_cutter_breps=fake_cutter_breps,
            add_rhino_brep_object=lambda brep, name, layer, color=None: name,
            _color=lambda r, g, b: (r, g, b),
            rs=FakeRhinoScriptSyntax(),
        )

        with redirect_stdout(StringIO()):
            result = rhino_printable_threads.create_nurbs_bolt_cutter()
        self.assertEqual(["head_cutter", "thread_cutter"], result)
        self.assertEqual(
            (12.0, 3.5, 0.2, 8.0, 6.0, 22.0, 24, 8, "right", 0.9, 0.3, 3.5),
            calls["args"],
        )

    def test_nurbs_cutter_builders_reject_invalid_clearance_and_overrun(self):
        with self.assertRaises(ValueError):
            rhino_printable_threads.create_nurbs_hex_bolt_recess_cutter_breps(
                12.0,
                3.5,
                0.2,
                8.0,
                6.0,
                22.0,
                24,
                8,
                "right",
                head_clearance=-0.1,
            )
        with self.assertRaises(ValueError):
            rhino_printable_threads.create_nurbs_hex_bolt_recess_cutter_breps(
                12.0,
                3.5,
                0.2,
                8.0,
                6.0,
                22.0,
                24,
                8,
                "right",
                cutter_overrun=-0.1,
            )
        with self.assertRaises(ValueError):
            rhino_printable_threads.create_nurbs_bolt_thread_cutter_breps(
                12.0,
                3.5,
                0.2,
                8.0,
                24,
                8,
                "right",
                cutter_overrun=-0.1,
            )

    def test_nurbs_mesh_toggle_dispatches_only_selected_family(self):
        calls = []

        self.patch_module(
            create_nurbs_hex_nut=lambda: calls.append("nurbs_nut") or ["nurbs_nut"],
            create_nurbs_bolt=lambda: calls.append("nurbs_bolt") or ["nurbs_bolt"],
            create_nurbs_bolt_thread=lambda: calls.append("nurbs_thread") or ["nurbs_thread"],
            create_nurbs_bolt_cutter=lambda: calls.append("nurbs_cutter") or ["nurbs_cutter"],
            create_nurbs_bolt_thread_cutter=lambda: calls.append("nurbs_thread_cutter")
            or ["nurbs_thread_cutter"],
            create_mesh_hex_nut=lambda: calls.append("mesh_nut") or ["mesh_nut"],
            create_bolt=lambda: calls.append("mesh_bolt") or ["mesh_bolt"],
            create_bolt_cutter=lambda: calls.append("mesh_cutter") or ["mesh_cutter"],
            create_pair=lambda: calls.append("mesh_pair") or ["mesh_pair"],
            create_external=lambda: calls.append("mesh_external") or ["mesh_external"],
            create_internal_cutter=lambda: calls.append("mesh_internal_cutter") or ["mesh_internal_cutter"],
            create_profiles_only=lambda: calls.append("profiles") or ["profiles"],
        )

        cases = [
            ("NURBS", "HexNut", "nurbs_nut"),
            ("NURBS", "Bolt", "nurbs_bolt"),
            ("NURBS", "BoltThread", "nurbs_thread"),
            ("NURBS", "BoltCutter", "nurbs_cutter"),
            ("NURBS", "BoltThreadCutter", "nurbs_thread_cutter"),
            ("Mesh", "Pair", "mesh_pair"),
            ("Mesh", "HexNut", "mesh_nut"),
            ("Mesh", "Bolt", "mesh_bolt"),
            ("Mesh", "BoltCutter", "mesh_cutter"),
            ("Mesh", "ExternalThread", "mesh_external"),
            ("Mesh", "InternalCutter", "mesh_internal_cutter"),
        ]
        for geometry_type, tool_mode, expected in cases:
            with self.subTest(geometry_type=geometry_type, tool_mode=tool_mode):
                calls[:] = []
                self.assertEqual([expected], rhino_printable_threads.create_selected_tool(geometry_type, tool_mode))
                self.assertEqual([expected], calls)

    def test_metric_screw_dispatches_from_nurbs_launcher(self):
        calls = []
        original = metric_screw_common.create_nurbs_metric_screw
        metric_screw_common.create_nurbs_metric_screw = lambda rhino_module: calls.append(rhino_module.__name__) or [
            "metric_screw"
        ]
        self.addCleanup(lambda: setattr(metric_screw_common, "create_nurbs_metric_screw", original))

        self.assertEqual(["metric_screw"], rhino_printable_threads.create_selected_tool("NURBS", "MetricScrew"))
        self.assertEqual(["rhino_printable_threads"], calls)

    def test_post_generation_hints_are_specific_to_boolean_modes(self):
        self.assertIn("BooleanDifference", " ".join(rhino_printable_threads.post_generation_hints("NURBS", "BoltCutter")))
        self.assertIn(
            "MeshBooleanDifference",
            " ".join(rhino_printable_threads.post_generation_hints("Mesh", "BoltCutter")),
        )
        self.assertEqual([], rhino_printable_threads.post_generation_hints("NURBS", "Bolt"))


if __name__ == "__main__":
    unittest.main()
