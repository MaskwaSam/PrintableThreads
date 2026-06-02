from __future__ import print_function

import os
import sys


ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
SRC = os.path.join(ROOT, "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from printable_threads import (
    MeshData,
    coupling_pair_meshes,
    export_obj,
    export_stl_ascii,
    surface_profile_points,
    thread_dimensions,
    tooth_profile_polygon,
    write_profile_csv,
    write_profile_dxf,
)


def main():
    out_dir = os.path.join(ROOT, "examples")
    if not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    nominal = 20.0
    pitch = 3.5
    offset = 0.2
    meshes = coupling_pair_meshes(
        nominal,
        pitch,
        offset,
        rod_length=18.0,
        gap=1.0,
        radial_segments=72,
        axial_segments_per_pitch=32,
    )

    mesh_list = [
        meshes["left_external_half"],
        meshes["right_external_half"],
        meshes["hex_nut_blank"],
        meshes["internal_nut_cutter"],
    ]
    export_obj(os.path.join(out_dir, "M20x3_5_O2_pair_and_cutter.obj"), mesh_list)

    combined = MeshData("M20x3_5_O2_pair_and_cutter")
    for mesh in mesh_list:
        combined.add_mesh(mesh)
    export_stl_ascii(os.path.join(out_dir, "M20x3_5_O2_pair_and_cutter.stl"), combined)

    external = thread_dimensions(nominal, pitch, offset, "external")
    internal = thread_dimensions(nominal, pitch, offset, "internal")
    profiles = [
        ("external_surface", surface_profile_points(external)),
        ("external_tooth_polygon", tooth_profile_polygon(external)),
        ("internal_cutter_surface", surface_profile_points(internal)),
        ("internal_cutter_tooth_polygon", tooth_profile_polygon(internal)),
    ]
    write_profile_csv(os.path.join(out_dir, "M20x3_5_O2_profiles.csv"), profiles)
    write_profile_dxf(os.path.join(out_dir, "M20x3_5_O2_profiles.dxf"), profiles)

    print("Wrote examples for %s %s" % (external.designation, external.thread_class))
    print("External major/pitch/minor diameters: %.4f %.4f %.4f" % (
        external.major_diameter,
        external.pitch_diameter,
        external.minor_diameter,
    ))
    print("Internal major/pitch/minor diameters: %.4f %.4f %.4f" % (
        internal.major_diameter,
        internal.pitch_diameter,
        internal.minor_diameter,
    ))


if __name__ == "__main__":
    main()
