import os
import sys
import types
import unittest
from contextlib import redirect_stdout
from io import StringIO
from importlib.util import module_from_spec, spec_from_file_location


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
RHINO_DIR = os.path.join(ROOT_DIR, "rhino")
COMBO_DIR = os.path.join(RHINO_DIR, "nurbs_bolt_combos")
SRC_DIR = os.path.join(ROOT_DIR, "src")
for path in (COMBO_DIR, RHINO_DIR, SRC_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

import combo_common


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


class FakeViews:
    def Redraw(self):
        return None


class FakeDoc:
    Views = FakeViews()


class FakeScriptContext:
    doc = FakeDoc()


class NurbsBoltComboTest(unittest.TestCase):
    combo_scripts = [
        "nurbs_bolt_only.py",
        "nurbs_bolt_with_nurbs_nut.py",
        "nurbs_bolt_with_mesh_nut.py",
        "nurbs_bolt_with_nurbs_cutters.py",
        "nurbs_bolt_with_both_nuts.py",
        "nurbs_bolt_with_nurbs_nut_and_nurbs_cutters.py",
        "nurbs_bolt_with_mesh_nut_and_nurbs_cutters.py",
        "nurbs_bolt_full_set.py",
    ]

    def patch_combo(self, **replacements):
        originals = {}
        for name, value in replacements.items():
            originals[name] = getattr(combo_common, name)
            setattr(combo_common, name, value)
        self.addCleanup(lambda: [setattr(combo_common, name, value) for name, value in originals.items()])

    def patch_threads(self, **replacements):
        originals = {}
        module = combo_common.rhino_printable_threads
        for name, value in replacements.items():
            originals[name] = getattr(module, name)
            setattr(module, name, value)
        self.addCleanup(lambda: [setattr(module, name, value) for name, value in originals.items()])

    def configure_fake_combo(self):
        added = []
        fake_rs = FakeRhinoScriptSyntax()

        def add_brep(brep, name, layer, color=None):
            object_id = "brep:%s:%s" % (layer, name)
            added.append(("brep", layer, name))
            return object_id

        def add_mesh(mesh, name, layer, color=None):
            object_id = "mesh:%s:%s" % (layer, name)
            added.append(("mesh", layer, name))
            return object_id

        self.patch_combo(
            Rhino=object(),
            rs=fake_rs,
            _translated_brep=lambda brep, x_offset: (brep, x_offset),
            _translated_mesh=lambda mesh, x_offset: (mesh, x_offset),
        )
        self.patch_threads(
            get_common_options=lambda label="mesh": (12.0, 3.5, 0.2, "right", 24, 8),
            get_real=lambda prompt, default, minimum=None: float(default),
            get_bolt_head_options=lambda nominal, pitch: (6.0, 22.0, 0.9),
            get_hex_nut_options=lambda nominal, pitch: (12.0, 22.0, 0.9, 0.0),
            create_nurbs_threaded_hex_bolt_breps=lambda *args, **kwargs: ([("bolt_brep", "bolt")], "bolt"),
            create_nurbs_threaded_hex_nut_breps=lambda *args, **kwargs: ([("nut_brep", "nurbs_nut")], "nurbs_nut"),
            create_threaded_hex_nut_meshes=lambda *args, **kwargs: (["nut_mesh"], object(), [], "mesh_nut"),
            create_nurbs_hex_bolt_recess_cutter_breps=lambda *args, **kwargs: [
                ("head_cutter_brep", "head_cutter"),
                ("thread_cutter_brep", "thread_cutter"),
            ],
            add_rhino_brep_object=add_brep,
            add_rhino_mesh_object=add_mesh,
            _color=lambda r, g, b: (r, g, b),
        )
        return added, fake_rs

    def assert_combo(self, combo_name, expected_added, **flags):
        added, fake_rs = self.configure_fake_combo()
        with redirect_stdout(StringIO()):
            object_ids = combo_common.run_nurbs_bolt_combo(combo_name, **flags)
        self.assertEqual(len(expected_added), len(object_ids))
        self.assertEqual(expected_added, [(kind, name) for kind, layer, name in added])
        self.assertEqual(1, len(fake_rs.groups))
        self.assertEqual(1, len(fake_rs.members))
        self.assertEqual(object_ids, fake_rs.members[0][0])

    def test_all_nurbs_bolt_combo_variants(self):
        cases = [
            ("bolt_only", {}, [("brep", "bolt")]),
            ("with_nurbs_nut", {"include_nurbs_nut": True}, [("brep", "bolt"), ("brep", "nurbs_nut")]),
            ("with_mesh_nut", {"include_mesh_nut": True}, [("brep", "bolt"), ("mesh", "mesh_nut")]),
            (
                "with_cutters",
                {"include_nurbs_cutters": True},
                [("brep", "bolt"), ("brep", "head_cutter"), ("brep", "thread_cutter")],
            ),
            (
                "with_both_nuts",
                {"include_nurbs_nut": True, "include_mesh_nut": True},
                [("brep", "bolt"), ("brep", "nurbs_nut"), ("mesh", "mesh_nut")],
            ),
            (
                "with_nurbs_nut_and_cutters",
                {"include_nurbs_nut": True, "include_nurbs_cutters": True},
                [("brep", "bolt"), ("brep", "nurbs_nut"), ("brep", "head_cutter"), ("brep", "thread_cutter")],
            ),
            (
                "with_mesh_nut_and_cutters",
                {"include_mesh_nut": True, "include_nurbs_cutters": True},
                [("brep", "bolt"), ("mesh", "mesh_nut"), ("brep", "head_cutter"), ("brep", "thread_cutter")],
            ),
            (
                "full_set",
                {"include_nurbs_nut": True, "include_mesh_nut": True, "include_nurbs_cutters": True},
                [
                    ("brep", "bolt"),
                    ("brep", "nurbs_nut"),
                    ("mesh", "mesh_nut"),
                    ("brep", "head_cutter"),
                    ("brep", "thread_cutter"),
                ],
            ),
        ]
        for combo_name, flags, expected in cases:
            with self.subTest(combo_name=combo_name):
                self.assert_combo(combo_name, expected, **flags)

    def test_combo_folder_inventory_and_docs(self):
        scripts = sorted(name for name in os.listdir(COMBO_DIR) if name.startswith("nurbs_bolt_") and name.endswith(".py"))
        self.assertEqual(sorted(self.combo_scripts), scripts)

        docs = []
        for path in (
            os.path.join(COMBO_DIR, "README.md"),
            os.path.join(ROOT_DIR, "README.md"),
        ):
            with open(path, "r") as handle:
                docs.append(handle.read())
        for script_name in self.combo_scripts:
            for text in docs:
                self.assertIn(script_name, text)

    def test_combo_scripts_set_path_before_common_import(self):
        for script_name in self.combo_scripts:
            with self.subTest(script_name=script_name):
                with open(os.path.join(COMBO_DIR, script_name), "r") as handle:
                    text = handle.read()
                self.assertIn("THIS_DIR = os.path.dirname(os.path.abspath(__file__))", text)
                self.assertLess(text.index("THIS_DIR ="), text.index("from combo_common import"))

    def test_combo_script_wrappers_pass_expected_flags(self):
        cases = {
            "nurbs_bolt_only.py": ("nurbs_bolt_only", {}),
            "nurbs_bolt_with_nurbs_nut.py": ("nurbs_bolt_with_nurbs_nut", {"include_nurbs_nut": True}),
            "nurbs_bolt_with_mesh_nut.py": ("nurbs_bolt_with_mesh_nut", {"include_mesh_nut": True}),
            "nurbs_bolt_with_nurbs_cutters.py": (
                "nurbs_bolt_with_nurbs_cutters",
                {"include_nurbs_cutters": True},
            ),
            "nurbs_bolt_with_both_nuts.py": (
                "nurbs_bolt_with_both_nuts",
                {"include_nurbs_nut": True, "include_mesh_nut": True},
            ),
            "nurbs_bolt_with_nurbs_nut_and_nurbs_cutters.py": (
                "nurbs_bolt_with_nurbs_nut_and_nurbs_cutters",
                {"include_nurbs_nut": True, "include_nurbs_cutters": True},
            ),
            "nurbs_bolt_with_mesh_nut_and_nurbs_cutters.py": (
                "nurbs_bolt_with_mesh_nut_and_nurbs_cutters",
                {"include_mesh_nut": True, "include_nurbs_cutters": True},
            ),
            "nurbs_bolt_full_set.py": (
                "nurbs_bolt_full_set",
                {"include_nurbs_nut": True, "include_mesh_nut": True, "include_nurbs_cutters": True},
            ),
        }
        original_combo_common = sys.modules.get("combo_common")
        try:
            for script_name, expected in cases.items():
                with self.subTest(script_name=script_name):
                    calls = []

                    def fake_run(combo_name, **flags):
                        calls.append((combo_name, flags))
                        return ["created"]

                    fake_combo_common = types.ModuleType("combo_common")
                    fake_combo_common.Rhino = object()
                    fake_combo_common.sc = FakeScriptContext()
                    fake_combo_common.run_nurbs_bolt_combo = fake_run
                    sys.modules["combo_common"] = fake_combo_common

                    module_name = "combo_wrapper_test_%s" % script_name.replace(".", "_")
                    script_path = os.path.join(COMBO_DIR, script_name)
                    spec = spec_from_file_location(module_name, script_path)
                    module = module_from_spec(spec)
                    with redirect_stdout(StringIO()):
                        spec.loader.exec_module(module)
                        module.main()

                    self.assertEqual([expected], calls)
        finally:
            if original_combo_common is None:
                sys.modules.pop("combo_common", None)
            else:
                sys.modules["combo_common"] = original_combo_common


if __name__ == "__main__":
    unittest.main()
