from __future__ import print_function

import os
import sys
import importlib


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(THIS_DIR, os.pardir))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

try:
    import Rhino
    import rhinoscriptsyntax as rs
    import scriptcontext as sc
except ImportError:
    print("This script must be run inside Rhino with RunPythonScript.")
    sys.exit(0)

import printable_threads
import rhino_printable_threads

try:
    reload_module = importlib.reload
except AttributeError:
    try:
        reload_module = reload
    except NameError:
        from imp import reload as reload_module

printable_threads = reload_module(printable_threads)
rhino_printable_threads = reload_module(rhino_printable_threads)

from printable_threads import coupling_pair_meshes, mesh_edge_counts
from rhino_printable_threads import add_mesh_object, add_rhino_mesh_object, create_threaded_hex_nut_meshes


STATUS_PATH = "/private/tmp/printable_threads_rhino_smoke.txt"


def write_status(message):
    with open(STATUS_PATH, "w") as handle:
        handle.write(message)
        if not message.endswith("\n"):
            handle.write("\n")


def main():
    object_ids = []
    try:
        meshes = coupling_pair_meshes(
            12.0,
            3.5,
            0.2,
            rod_length=5.0,
            gap=0.5,
            radial_segments=24,
            axial_segments_per_pitch=8,
        )
        for key in ("left_external_half", "right_external_half", "hex_nut_blank", "internal_nut_cutter"):
            boundary, nonmanifold = mesh_edge_counts(meshes[key])
            if boundary != 0 or nonmanifold != 0:
                raise RuntimeError("%s mesh is not closed" % key)
            object_ids.append(add_mesh_object(meshes[key], "PrintableThreads::smoke test"))

        nut_results, nut_data, cutters, nut_name = create_threaded_hex_nut_meshes(
            12.0,
            3.5,
            0.2,
            nut_length=12.0,
            across_flats=22.0,
            radial_segments=24,
            axial_segments_per_pitch=8,
            hand="right",
            outer_chamfer=0.9,
            entry_chamfer=0.8,
        )
        object_ids.append(add_rhino_mesh_object(nut_results[0], nut_name, "PrintableThreads::smoke test"))

        sc.doc.Views.Redraw()
        write_status(
            "OK\nobjects=%d\nvertices=%d\nfaces=%d\nhex_nut_results=%d\nhex_nut_name=%s\nhex_nut_method=direct_shell\nhex_nut_cutters=%d\ncleanup=deleted_test_objects\n"
            % (
                len(object_ids),
                sum(len(mesh.vertices) for mesh in meshes.values()),
                sum(len(mesh.faces) for mesh in meshes.values()),
                len(nut_results),
                nut_name,
                len(cutters),
            )
        )
    except Exception as exc:
        write_status("ERROR\n%s\n" % exc)
    finally:
        for object_id in object_ids:
            sc.doc.Objects.Delete(object_id, True)
        sc.doc.Views.Redraw()


if __name__ == "__main__":
    main()
