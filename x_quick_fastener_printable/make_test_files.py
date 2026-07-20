from __future__ import print_function

import os
import struct
import sys
import tempfile


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

try:
    import Rhino
    import scriptcontext as sc
except ImportError:
    Rhino = None
    sc = None

import generate_printable_x_quick_fastener
from printable_x_quick_fastener_nurbs import (
    create_printable_x_fastener_set,
    default_spec,
)


OUTPUT_DIR = os.path.join(THIS_DIR, "test_files")
OUTPUT_3DM = os.path.join(OUTPUT_DIR, "printable_x_quick_fastener_test_layout.3dm")
STL_PATHS = {
    "plug": os.path.join(OUTPUT_DIR, "printable_x_quick_fastener_plug.stl"),
    "receiver": os.path.join(OUTPUT_DIR, "printable_x_quick_fastener_receiver.stl"),
    "cutter": os.path.join(OUTPUT_DIR, "printable_x_quick_fastener_receiver_cutter.stl"),
}
STATUS_PATH = os.path.join(tempfile.gettempdir(), "printable_x_quick_fastener_make_test_files_status.txt")


def _write_status(message):
    with open(STATUS_PATH, "w") as handle:
        handle.write(message)
        handle.write("\n")


def _new_headless_doc():
    doc = Rhino.RhinoDoc.CreateHeadless(None)
    if doc is None:
        raise RuntimeError("Could not create a headless Rhino document.")
    sc.doc = doc
    if doc.ModelUnitSystem != Rhino.UnitSystem.Millimeters:
        doc.ModelUnitSystem = Rhino.UnitSystem.Millimeters
    return doc


def _save_doc(doc, path):
    errors = []
    try:
        options = Rhino.FileIO.FileWriteOptions()
        for name, value in (
            ("SuppressDialogBoxes", True),
            ("WriteSelectedObjectsOnly", False),
            ("WriteGeometryOnly", False),
        ):
            try:
                setattr(options, name, value)
            except Exception:
                pass
        if doc.WriteFile(path, options):
            return
        errors.append("WriteFile returned False")
    except Exception as exc:
        errors.append("WriteFile failed: %s" % exc)

    try:
        if doc.Write3dmFile(path, 8):
            return
        errors.append("Write3dmFile returned False")
    except Exception as exc:
        errors.append("Write3dmFile failed: %s" % exc)

    try:
        if doc.SaveAs(path):
            return
        errors.append("SaveAs returned False")
    except Exception as exc:
        errors.append("SaveAs failed: %s" % exc)

    raise RuntimeError("Could not save %s. %s" % (path, "; ".join(errors)))


def _mesh_triangles_from_brep(brep, name):
    parameters = Rhino.Geometry.MeshingParameters()
    parameters.JaggedSeams = False
    parameters.SimplePlanes = True
    parameters.RefineGrid = True
    parameters.Tolerance = 0.05
    parameters.MinimumEdgeLength = 0.05
    parameters.MaximumEdgeLength = 1.2

    meshes = Rhino.Geometry.Mesh.CreateFromBrep(brep, parameters)
    if meshes is None or len(meshes) == 0:
        raise RuntimeError("Could not mesh %s for STL export." % name)

    triangles = []
    for mesh in meshes:
        mesh.Faces.ConvertQuadsToTriangles()
        mesh.Normals.ComputeNormals()
        mesh.Compact()
        for face in mesh.Faces:
            if not face.IsTriangle:
                raise RuntimeError("Non-triangle face remained in %s STL mesh." % name)
            triangles.append(
                (
                    mesh.Vertices[face.A],
                    mesh.Vertices[face.B],
                    mesh.Vertices[face.C],
                )
            )
    if not triangles:
        raise RuntimeError("%s STL mesh has no triangles." % name)
    return triangles


def _normal_for_triangle(a, b, c):
    ux, uy, uz = b.X - a.X, b.Y - a.Y, b.Z - a.Z
    vx, vy, vz = c.X - a.X, c.Y - a.Y, c.Z - a.Z
    nx = uy * vz - uz * vy
    ny = uz * vx - ux * vz
    nz = ux * vy - uy * vx
    length = (nx * nx + ny * ny + nz * nz) ** 0.5
    if length <= 0.0:
        return 0.0, 0.0, 0.0
    return nx / length, ny / length, nz / length


def _write_binary_stl(path, name, triangles):
    header = ("Printable X quick fastener %s" % name).encode("ascii")[:80]
    header = header + (b" " * (80 - len(header)))
    with open(path, "wb") as handle:
        handle.write(header)
        handle.write(struct.pack("<I", len(triangles)))
        for a, b, c in triangles:
            normal = _normal_for_triangle(a, b, c)
            handle.write(struct.pack("<3f", *normal))
            for vertex in (a, b, c):
                handle.write(struct.pack("<3f", float(vertex.X), float(vertex.Y), float(vertex.Z)))
            handle.write(struct.pack("<H", 0))


def _write_stl_files():
    sizes = {}
    for key, name, brep in create_printable_x_fastener_set(default_spec()):
        path = STL_PATHS[key]
        triangles = _mesh_triangles_from_brep(brep, name)
        _write_binary_stl(path, name, triangles)
        size = os.path.getsize(path)
        if size <= 0:
            raise RuntimeError("Saved STL file is empty: %s" % path)
        sizes[key] = size
    return sizes


def main():
    if Rhino is None:
        print("This script must be run inside Rhino with RunPythonScript.")
        return
    try:
        if not os.path.isdir(OUTPUT_DIR):
            os.makedirs(OUTPUT_DIR)
        doc = _new_headless_doc()
        generate_printable_x_quick_fastener.main()
        _save_doc(doc, OUTPUT_3DM)
        stl_sizes = _write_stl_files()
        size = os.path.getsize(OUTPUT_3DM)
        if size <= 0:
            raise RuntimeError("Saved file is empty: %s" % OUTPUT_3DM)
        message = "OK %s bytes=%d stl=%s" % (OUTPUT_3DM, size, stl_sizes)
        _write_status(message)
        print(message)
    except Exception as exc:
        _write_status("FAIL %s" % exc)
        raise


if __name__ == "__main__":
    main()
