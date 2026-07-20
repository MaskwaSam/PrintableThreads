import os
import sys
import unittest


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from x_quick_fastener.x_quick_fastener_nurbs import (
    XFastenerSpec,
    default_spec,
    derived_dimensions,
    part_names,
    validate_spec,
)


class XQuickFastenerSpecTest(unittest.TestCase):
    def test_default_spec_matches_medium_quarter_turn_design(self):
        spec = default_spec()
        self.assertEqual(4, spec.prong_count)
        self.assertEqual(45.0, spec.lock_angle_degrees)
        self.assertEqual(45.0, spec.insert_angle_degrees)
        self.assertEqual(50.0, spec.receiver_outer_diameter)
        self.assertEqual(22.0, spec.stem_diameter)

    def test_derived_dimensions_leave_receiver_wall_and_pocket_clearance(self):
        spec = default_spec()
        derived = derived_dimensions(spec)
        self.assertAlmostEqual(25.0, derived["receiver_radius"])
        self.assertAlmostEqual(22.0, derived["collar_radius"])
        self.assertAlmostEqual(22.0, derived["prong_outer_radius"])
        self.assertLess(derived["slot_outer_radius"], derived["receiver_radius"])
        self.assertGreater(derived["pocket_z_min"], 0.0)
        self.assertLess(derived["pocket_z_max"], spec.receiver_height)
        self.assertGreater(derived["prong_z_min"], derived["pocket_z_min"])
        self.assertLess(derived["prong_z_max"], derived["pocket_z_max"])

    def test_part_names_are_stable(self):
        self.assertEqual(
            {
                "plug": "x_quick_fastener_plug",
                "receiver": "x_quick_fastener_receiver",
                "cutter": "x_quick_fastener_receiver_cutter",
            },
            part_names(),
        )

    def test_validation_rejects_non_four_prong_designs(self):
        with self.assertRaises(ValueError):
            validate_spec(XFastenerSpec(prong_count=3))

    def test_validation_rejects_receiver_with_too_little_outer_wall(self):
        with self.assertRaises(ValueError):
            validate_spec(XFastenerSpec(receiver_outer_diameter=45.0))

    def test_validation_rejects_prongs_that_do_not_fit_lock_pocket(self):
        with self.assertRaises(ValueError):
            validate_spec(XFastenerSpec(prong_thickness=4.0))


if __name__ == "__main__":
    unittest.main()
