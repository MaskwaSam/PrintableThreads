import math
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from printable_threads import (
    MeshData,
    chamfered_hex_prism_mesh,
    circular_frustum_mesh,
    coupling_pair_meshes,
    export_obj,
    export_stl_ascii,
    hex_bolt_recess_cutter_meshes,
    mesh_edge_counts,
    radius_at_phase,
    surface_profile_points,
    max_external_thread_offset,
    thread_dimensions,
    threaded_hex_bolt_mesh,
    threaded_hex_nut_mesh,
    thread_mesh,
    tooth_profile_polygon,
    write_profile_csv,
    write_profile_dxf,
)


UPSTREAM_XML = os.path.join(ROOT, "vendor", "3DPrintable_Metric_CustomThreads", "3DPrintedMetricV3.xml")
BALZ_XML = os.path.join(ROOT, "vendor", "CustomThreads", "3DPrintedMetricV3.xml")


def upstream_thread(designation, gender, class_name):
    tree = ET.parse(UPSTREAM_XML)
    root = tree.getroot()
    for designation_element in root.findall(".//Designation"):
        if designation_element.findtext("ThreadDesignation") != designation:
            continue
        for thread_element in designation_element.findall("Thread"):
            if thread_element.findtext("Gender") == gender and thread_element.findtext("Class") == class_name:
                return {
                    "major": float(thread_element.findtext("MajorDia")),
                    "pitch": float(thread_element.findtext("PitchDia")),
                    "minor": float(thread_element.findtext("MinorDia")),
                    "tap_drill": (
                        None
                        if thread_element.findtext("TapDrill") is None
                        else float(thread_element.findtext("TapDrill"))
                    ),
                }
    raise AssertionError("Could not find %s %s %s in upstream XML" % (designation, gender, class_name))


class PrintableThreadsTest(unittest.TestCase):
    def assert_close_to_upstream(self, nominal, pitch, offset, gender):
        dims = thread_dimensions(nominal, pitch, offset, gender)
        source = upstream_thread(dims.designation, gender, dims.thread_class)
        self.assertTrue(math.isclose(dims.major_diameter, source["major"], abs_tol=0.005))
        self.assertTrue(math.isclose(dims.pitch_diameter, source["pitch"], abs_tol=0.005))
        self.assertTrue(math.isclose(dims.minor_diameter, source["minor"], abs_tol=0.005))
        if gender == "internal":
            self.assertTrue(math.isclose(dims.tap_drill, source["tap_drill"], abs_tol=0.005))

    def test_dimensions_match_upstream_fusion_xml(self):
        cases = [
            (8, 3.5, 0.0, "external"),
            (8, 5.0, 0.8, "internal"),
            (20, 3.5, 0.2, "external"),
            (20, 3.5, 0.2, "internal"),
            (50, 5.0, 0.4, "external"),
            (50, 5.0, 0.4, "internal"),
        ]
        for case in cases:
            self.assert_close_to_upstream(*case)

    def test_rejects_offsets_that_collapse_external_thread(self):
        max_offset = max_external_thread_offset(3.0, 0.5)
        self.assertGreater(max_offset, 0.0)
        with self.assertRaises(ValueError):
            thread_dimensions(3.0, 0.5, max_offset + 0.01, "external")

    def test_rejects_internal_threads_with_nonpositive_tap_drill(self):
        with self.assertRaises(ValueError):
            thread_dimensions(3.0, 3.0, 0.0, "internal")

    def test_vendored_upstreams_have_same_v3_profiles(self):
        with open(UPSTREAM_XML, "rb") as cuban_file:
            cuban_xml = cuban_file.read()
        with open(BALZ_XML, "rb") as balz_file:
            balz_xml = balz_file.read()
        self.assertEqual(cuban_xml, balz_xml)

    def test_profile_radius_has_expected_flats(self):
        dims = thread_dimensions(20, 3.5, 0.2, "external")
        self.assertAlmostEqual(radius_at_phase(dims, 0.0), dims.major_radius)
        self.assertAlmostEqual(radius_at_phase(dims, dims.pitch / 32.0), dims.major_radius)
        self.assertAlmostEqual(radius_at_phase(dims, dims.pitch / 2.0), dims.minor_radius)
        self.assertAlmostEqual(radius_at_phase(dims, 3.0 * dims.pitch / 8.0), dims.minor_radius)

    def test_profile_shapes_are_importable_polylines(self):
        dims = thread_dimensions(20, 3.5, 0.2, "external")
        surface = surface_profile_points(dims)
        tooth = tooth_profile_polygon(dims)
        self.assertEqual(len(surface), 6)
        self.assertEqual(tooth[0], tooth[-1])
        self.assertEqual(len(tooth), 5)

    def test_thread_mesh_is_closed(self):
        dims = thread_dimensions(20, 3.5, 0.2, "external")
        mesh = thread_mesh(dims, 8.0, radial_segments=32, axial_segments_per_pitch=12)
        boundary, nonmanifold = mesh_edge_counts(mesh)
        self.assertEqual(boundary, 0)
        self.assertEqual(nonmanifold, 0)
        self.assertGreater(len(mesh.vertices), 0)
        self.assertGreater(len(mesh.faces), 0)

    def test_internal_cutter_mesh_is_closed(self):
        dims = thread_dimensions(20, 3.5, 0.2, "internal")
        mesh = thread_mesh(dims, 8.0, radial_segments=32, axial_segments_per_pitch=12)
        boundary, nonmanifold = mesh_edge_counts(mesh)
        self.assertEqual(boundary, 0)
        self.assertEqual(nonmanifold, 0)

    def test_pair_meshes_include_required_objects(self):
        meshes = coupling_pair_meshes(20, 3.5, 0.2, rod_length=8.0, radial_segments=32, axial_segments_per_pitch=12)
        self.assertEqual(
            sorted(meshes.keys()),
            ["hex_nut_blank", "internal_nut_cutter", "left_external_half", "right_external_half"],
        )
        for mesh in meshes.values():
            boundary, nonmanifold = mesh_edge_counts(mesh)
            self.assertEqual(boundary, 0)
            self.assertEqual(nonmanifold, 0)

    def test_refined_nut_support_meshes_are_closed(self):
        blank = chamfered_hex_prism_mesh(16.0, 28.0, chamfer=1.25)
        top_entry = circular_frustum_mesh(1.2, 8.0, 9.2, radial_segments=32)
        bottom_entry = circular_frustum_mesh(1.2, 9.2, 8.0, radial_segments=32)
        for mesh in (blank, top_entry, bottom_entry):
            boundary, nonmanifold = mesh_edge_counts(mesh)
            self.assertEqual(boundary, 0)
            self.assertEqual(nonmanifold, 0)

    def test_direct_threaded_hex_nut_mesh_is_closed(self):
        dims = thread_dimensions(20, 3.5, 0.2, "internal")
        mesh = threaded_hex_nut_mesh(
            dims,
            18.0,
            36.0,
            outer_chamfer=1.2,
            entry_chamfer=0.0,
            radial_segments=48,
            axial_segments_per_pitch=12,
        )
        boundary, nonmanifold = mesh_edge_counts(mesh)
        self.assertEqual(boundary, 0)
        self.assertEqual(nonmanifold, 0)
        self.assertGreater(len(mesh.vertices), 0)
        self.assertGreater(len(mesh.faces), 0)

    def test_direct_threaded_hex_nut_rejects_entry_chamfer_without_wall(self):
        dims = thread_dimensions(3.0, 0.5, 0.0, "internal")
        with self.assertRaises(ValueError):
            threaded_hex_nut_mesh(
                dims,
                3.0,
                3.5,
                outer_chamfer=0.0,
                entry_chamfer=0.5,
                radial_segments=48,
                axial_segments_per_pitch=12,
            )

    def test_direct_threaded_hex_bolt_mesh_is_closed(self):
        dims = thread_dimensions(20, 3.5, 0.2, "external")
        mesh = threaded_hex_bolt_mesh(
            dims,
            thread_length=18.0,
            head_length=10.0,
            head_across_flats=36.0,
            head_chamfer=1.2,
            radial_segments=48,
            axial_segments_per_pitch=12,
        )
        boundary, nonmanifold = mesh_edge_counts(mesh)
        self.assertEqual(boundary, 0)
        self.assertEqual(nonmanifold, 0)
        self.assertGreater(len(mesh.vertices), 0)
        self.assertGreater(len(mesh.faces), 0)

    def test_hex_bolt_recess_cutters_are_closed(self):
        dims = thread_dimensions(20, 3.5, 0.2, "internal")
        cutters = hex_bolt_recess_cutter_meshes(
            dims,
            thread_length=18.0,
            head_length=10.0,
            head_across_flats=36.0,
            head_chamfer=1.2,
            head_clearance=0.3,
            cutter_overrun=3.5,
            radial_segments=48,
            axial_segments_per_pitch=12,
        )
        self.assertEqual(sorted(cutters.keys()), ["head_cutter", "thread_cutter"])
        for mesh in cutters.values():
            boundary, nonmanifold = mesh_edge_counts(mesh)
            self.assertEqual(boundary, 0)
            self.assertEqual(nonmanifold, 0)
            self.assertGreater(len(mesh.vertices), 0)
            self.assertGreater(len(mesh.faces), 0)

    def test_exports_write_files(self):
        dims = thread_dimensions(12, 3.5, 0.1, "external")
        mesh = thread_mesh(dims, 4.0, radial_segments=24, axial_segments_per_pitch=8)
        combined = MeshData("combined")
        combined.add_mesh(mesh)
        with tempfile.TemporaryDirectory() as tmp:
            obj_path = os.path.join(tmp, "thread.obj")
            stl_path = os.path.join(tmp, "thread.stl")
            csv_path = os.path.join(tmp, "profile.csv")
            dxf_path = os.path.join(tmp, "profile.dxf")
            export_obj(obj_path, [mesh])
            export_stl_ascii(stl_path, combined)
            write_profile_csv(csv_path, [("tooth", tooth_profile_polygon(dims))])
            write_profile_dxf(dxf_path, [("tooth", tooth_profile_polygon(dims))])
            for path in (obj_path, stl_path, csv_path, dxf_path):
                self.assertTrue(os.path.getsize(path) > 0)


if __name__ == "__main__":
    unittest.main()
