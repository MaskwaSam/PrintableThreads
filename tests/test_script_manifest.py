import json
import os
import unittest


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
MANIFEST_PATH = os.path.join(ROOT_DIR, "rhino", "script_manifest.json")


class RhinoScriptManifestTest(unittest.TestCase):
    def load_manifest(self):
        with open(MANIFEST_PATH, "r") as handle:
            return json.load(handle)

    def manifest_paths(self):
        manifest = self.load_manifest()
        paths = []
        for group_name in ("launchers", "direct_buttons", "combo_scripts"):
            paths.extend(item["path"] for item in manifest[group_name])
        return paths

    def manifest_items(self):
        manifest = self.load_manifest()
        items = []
        for group_name in ("launchers", "direct_buttons", "combo_scripts"):
            items.extend(manifest[group_name])
        return items

    def test_manifest_paths_exist(self):
        for path in self.manifest_paths():
            with self.subTest(path=path):
                self.assertTrue(os.path.exists(os.path.join(ROOT_DIR, path)))

    def test_manifest_covers_all_rhino_entrypoint_scripts(self):
        expected = set()
        rhino_dir = os.path.join(ROOT_DIR, "rhino")
        for filename in os.listdir(rhino_dir):
            if filename.endswith(".py") and (
                filename.startswith("generate_") or filename.startswith("00_") or filename.startswith("01_")
            ):
                expected.add("rhino/%s" % filename)

        combo_dir = os.path.join(rhino_dir, "nurbs_bolt_combos")
        for filename in os.listdir(combo_dir):
            if filename.startswith("nurbs_bolt_") and filename.endswith(".py"):
                expected.add("rhino/nurbs_bolt_combos/%s" % filename)

        self.assertEqual(expected, set(self.manifest_paths()))

    def test_manifest_entries_are_categorized(self):
        for item in self.manifest_items():
            with self.subTest(path=item["path"]):
                self.assertIn("category", item)
                self.assertTrue(item["category"])

    def test_manifest_paths_are_documented(self):
        with open(os.path.join(ROOT_DIR, "README.md"), "r") as handle:
            readme = handle.read()
        with open(os.path.join(ROOT_DIR, "rhino", "nurbs_bolt_combos", "README.md"), "r") as handle:
            combo_readme = handle.read()
        docs = readme + "\n" + combo_readme
        for path in self.manifest_paths():
            with self.subTest(path=path):
                self.assertIn(path, docs)


if __name__ == "__main__":
    unittest.main()
