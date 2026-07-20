import os
import sys
import unittest


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from x_quick_fastener_printable.printable_x_quick_fastener_nurbs import (
    PrintableXFastenerSpec,
    default_spec,
    derived_dimensions,
    part_names,
    sixty_degree_spec,
    validate_spec,
)


class PrintableXQuickFastenerSpecTest(unittest.TestCase):
    def test_default_spec_matches_medium_printable_quarter_turn_design(self):
        spec = default_spec()
        self.assertEqual(4, spec.prong_count)
        self.assertEqual(45.0, spec.lock_angle_degrees)
        self.assertEqual(54.0, spec.receiver_outer_diameter)
        self.assertEqual(14.0, spec.receiver_height)
        self.assertEqual(20.0, spec.stem_diameter)
        self.assertEqual(46.0, spec.plug_collar_diameter)
        self.assertEqual(7.5, spec.prong_width)
        self.assertEqual(11.0, spec.prong_radial_extension)
        self.assertEqual(0.45, spec.clearance)

    def test_derived_dimensions_leave_positive_receiver_wall(self):
        spec = default_spec()
        derived = derived_dimensions(spec)
        self.assertGreater(derived["receiver_wall_thickness"], 0.0)
        self.assertLess(derived["slot_outer_radius"], derived["receiver_radius"])
        self.assertGreater(derived["track_outer_radius"], derived["track_inner_radius"])

    def test_clearance_and_slot_dimensions_are_valid(self):
        spec = default_spec()
        derived = derived_dimensions(spec)
        self.assertGreater(spec.clearance, 0.0)
        self.assertGreater(derived["slot_width"], spec.prong_width)
        self.assertGreater(derived["slot_half_angle_degrees"], 0.0)
        self.assertGreater(
            derived["track_roof_outer_z"],
            derived["plug_prong_top_outer_z"] + spec.clearance,
        )

    def test_support_faces_stay_within_45_degree_limit(self):
        spec = default_spec()
        derived = derived_dimensions(spec)
        self.assertLessEqual(
            derived["max_support_overhang_degrees"],
            spec.max_self_support_angle_degrees,
        )
        self.assertAlmostEqual(45.0, derived["support_angle_from_vertical_degrees"])
        self.assertAlmostEqual(45.0, derived["support_angle_from_bed_degrees"])
        self.assertLessEqual(spec.max_self_support_angle_degrees, 45.0)

    def test_sixty_degree_overhang_variant_fits_default_receiver(self):
        spec = sixty_degree_spec()
        derived = derived_dimensions(spec)
        self.assertAlmostEqual(60.0, derived["support_angle_from_vertical_degrees"])
        self.assertAlmostEqual(30.0, derived["support_angle_from_bed_degrees"])
        self.assertGreater(derived["plug_prong_bottom_outer_z"], 0.0)
        self.assertGreater(
            derived["track_roof_outer_z"],
            derived["plug_prong_top_outer_z"] + spec.clearance,
        )

    def test_part_names_are_stable(self):
        self.assertEqual(
            {
                "plug": "printable_x_quick_fastener_plug",
                "receiver": "printable_x_quick_fastener_receiver",
                "cutter": "printable_x_quick_fastener_receiver_cutter",
            },
            part_names(),
        )

    def test_validation_rejects_non_four_prong_designs(self):
        with self.assertRaises(ValueError):
            validate_spec(PrintableXFastenerSpec(prong_count=3))

    def test_validation_rejects_non_45_degree_lock_travel(self):
        with self.assertRaises(ValueError):
            validate_spec(PrintableXFastenerSpec(lock_angle_degrees=30.0))

    def test_validation_rejects_receiver_with_too_little_outer_wall(self):
        with self.assertRaises(ValueError):
            validate_spec(PrintableXFastenerSpec(receiver_outer_diameter=44.0))

    def test_validation_rejects_invalid_clearance(self):
        with self.assertRaises(ValueError):
            validate_spec(PrintableXFastenerSpec(clearance=0.0))

    def test_validation_rejects_support_faces_over_60_degree_limit(self):
        with self.assertRaises(ValueError):
            validate_spec(PrintableXFastenerSpec(max_self_support_angle_degrees=75.0))

    def test_sixty_degrees_from_bed_does_not_fit_default_height(self):
        with self.assertRaises(ValueError):
            validate_spec(PrintableXFastenerSpec(max_self_support_angle_degrees=30.0))


if __name__ == "__main__":
    unittest.main()
