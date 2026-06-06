from __future__ import print_function

import os
import sys
import importlib


STATUS_PATH = os.environ.get("PRINTABLE_THREADS_SMOKE_STATUS", "/private/tmp/printable_threads_rhino_smoke.txt")


def write_status(message):
    with open(STATUS_PATH, "w") as handle:
        handle.write(message)
        if not message.endswith("\n"):
            handle.write("\n")


write_status("STARTED\nstage=imports\n")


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
    import System
except ImportError:
    write_status("ERROR\nstage=rhino_imports\nThis script must be run inside Rhino with RunPythonScript.\n")
    print("This script must be run inside Rhino with RunPythonScript.")
    sys.exit(1)

write_status("STARTED\nstage=project_imports\n")

try:
    write_status("STARTED\nstage=import_printable_threads\n")
    import printable_threads
    write_status("STARTED\nstage=import_rhino_printable_threads\n")
    import rhino_printable_threads
    write_status("STARTED\nstage=import_metric_screw_common\n")
    import metric_screw_common

    try:
        reload_module = importlib.reload
    except AttributeError:
        try:
            reload_module = reload
        except NameError:
            from imp import reload as reload_module

    write_status("STARTED\nstage=reload_printable_threads\n")
    printable_threads = reload_module(printable_threads)
    write_status("STARTED\nstage=reload_rhino_printable_threads\n")
    rhino_printable_threads = reload_module(rhino_printable_threads)
    write_status("STARTED\nstage=reload_metric_screw_common\n")
    metric_screw_common = reload_module(metric_screw_common)

    write_status("STARTED\nstage=from_imports\n")
    from printable_threads import coupling_pair_meshes, mesh_edge_counts
    from rhino_printable_threads import (
        add_mesh_object,
        add_rhino_brep_object,
        add_rhino_mesh_object,
        create_hex_bolt_recess_cutter_meshes,
        create_nurbs_bolt_thread_cutter_breps,
        create_nurbs_bolt_thread_breps,
        create_nurbs_hex_bolt_recess_cutter_breps,
        create_nurbs_threaded_hex_bolt_breps,
        create_nurbs_threaded_hex_nut_breps,
        create_threaded_hex_bolt_meshes,
        create_threaded_hex_nut_meshes,
    )
except BaseException as exc:
    write_status("ERROR\nstage=project_imports\n%s\n" % exc)
    sys.exit(1)


def _dotnet_list(item_type, values):
    result = System.Collections.Generic.List[item_type]()
    for value in values:
        result.Add(value)
    return result


def _box_brep(name):
    bbox = Rhino.Geometry.BoundingBox(
        Rhino.Geometry.Point3d(-18.0, -18.0, -8.0),
        Rhino.Geometry.Point3d(18.0, 18.0, 10.0),
    )
    brep = Rhino.Geometry.Brep.CreateFromBox(bbox)
    if brep is None or not brep.IsSolid:
        raise RuntimeError("Could not create %s fixture Brep." % name)
    return brep


def _box_mesh(name):
    mesh = Rhino.Geometry.Mesh()
    points = [
        (-18.0, -18.0, -8.0),
        (18.0, -18.0, -8.0),
        (18.0, 18.0, -8.0),
        (-18.0, 18.0, -8.0),
        (-18.0, -18.0, 10.0),
        (18.0, -18.0, 10.0),
        (18.0, 18.0, 10.0),
        (-18.0, 18.0, 10.0),
    ]
    for x, y, z in points:
        mesh.Vertices.Add(float(x), float(y), float(z))
    for face in ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)):
        mesh.Faces.AddFace(face[0], face[1], face[2], face[3])
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    if not mesh.IsValid or not mesh.IsClosed:
        raise RuntimeError("Could not create %s fixture mesh." % name)
    return mesh


def _assert_brep_boolean_difference(cutters, name):
    tolerance = sc.doc.ModelAbsoluteTolerance
    current = [_box_brep("%s_brep_boolean_host" % name)]
    for brep, cutter_name in cutters:
        first = _dotnet_list(Rhino.Geometry.Brep, current)
        second = _dotnet_list(Rhino.Geometry.Brep, [brep])
        results = Rhino.Geometry.Brep.CreateBooleanDifference(first, second, tolerance)
        if results is None or len(results) == 0:
            raise RuntimeError("%s NURBS BooleanDifference returned no result for %s." % (name, cutter_name))
        current = list(results)
    checked = []
    for result in current:
        if not result.IsValid:
            raise RuntimeError("%s NURBS BooleanDifference produced an invalid Brep." % name)
        checked.append(add_rhino_brep_object(result, "%s_boolean_result" % name, "PrintableThreads::smoke test"))
    return checked


def _assert_mesh_boolean_difference(cutters, name):
    first = _dotnet_list(Rhino.Geometry.Mesh, [_box_mesh("%s_mesh_boolean_host" % name)])
    second = _dotnet_list(Rhino.Geometry.Mesh, [mesh for mesh, mesh_data in cutters])
    results = Rhino.Geometry.Mesh.CreateBooleanDifference(first, second)
    if results is None or len(results) == 0:
        raise RuntimeError("%s MeshBooleanDifference returned no result." % name)
    checked = []
    for index, result in enumerate(results):
        if not result.IsValid:
            raise RuntimeError("%s MeshBooleanDifference produced an invalid mesh." % name)
        if not result.IsClosed:
            raise RuntimeError("%s MeshBooleanDifference produced an open mesh." % name)
        checked.append(
            add_rhino_mesh_object(result, "%s_mesh_boolean_result_%d" % (name, index + 1), "PrintableThreads::smoke test")
        )
    return checked


def main():
    object_ids = []
    headless_doc = None
    try:
        if getattr(sc, "doc", None) is None and Rhino.RhinoDoc.ActiveDoc is None:
            headless_doc = Rhino.RhinoDoc.CreateHeadless(None)
            sc.doc = headless_doc
            rhino_printable_threads.sc.doc = headless_doc
        rhino_printable_threads.ensure_model_units_mm()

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

        mesh_nut_results, mesh_nut_data, mesh_nut_cutters, mesh_nut_name = create_threaded_hex_nut_meshes(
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
        boundary, nonmanifold = mesh_edge_counts(mesh_nut_data)
        if boundary != 0 or nonmanifold != 0:
            raise RuntimeError("%s mesh nut is not closed" % mesh_nut_name)
        object_ids.append(add_rhino_mesh_object(mesh_nut_results[0], mesh_nut_name, "PrintableThreads::smoke test"))

        nurbs_nut_results, nurbs_nut_name = create_nurbs_threaded_hex_nut_breps(
            12.0,
            3.5,
            0.2,
            nut_length=12.0,
            across_flats=22.0,
            radial_samples=24,
            axial_samples_per_pitch=8,
            hand="right",
            outer_chamfer=0.9,
            entry_chamfer=0.8,
        )
        for brep, name in nurbs_nut_results:
            if not brep.IsValid:
                raise RuntimeError("%s NURBS nut is not valid" % name)
            if not brep.IsSolid:
                raise RuntimeError("%s NURBS nut is not a closed solid" % name)
            if brep.SolidOrientation != Rhino.Geometry.BrepSolidOrientation.Outward:
                raise RuntimeError("%s NURBS nut is not outward-oriented" % name)
            naked_edges = brep.DuplicateNakedEdgeCurves(True, True)
            if naked_edges is not None and len(naked_edges) > 0:
                raise RuntimeError("%s NURBS nut has naked edges" % name)
            object_ids.append(add_rhino_brep_object(brep, name, "PrintableThreads::smoke test"))

        bolt_results, bolt_data, bolt_name = create_threaded_hex_bolt_meshes(
            12.0,
            3.5,
            0.2,
            thread_length=8.0,
            head_length=6.0,
            head_across_flats=22.0,
            radial_segments=24,
            axial_segments_per_pitch=8,
            hand="right",
            head_chamfer=0.9,
        )
        boundary, nonmanifold = mesh_edge_counts(bolt_data)
        if boundary != 0 or nonmanifold != 0:
            raise RuntimeError("%s mesh is not closed" % bolt_name)
        object_ids.append(add_rhino_mesh_object(bolt_results[0], bolt_name, "PrintableThreads::smoke test"))

        nurbs_bolt_results, nurbs_bolt_name = create_nurbs_threaded_hex_bolt_breps(
            12.0,
            3.5,
            0.2,
            thread_length=8.0,
            head_length=6.0,
            head_across_flats=22.0,
            radial_samples=24,
            axial_samples_per_pitch=8,
            hand="right",
            head_chamfer=0.9,
        )
        for brep, name in nurbs_bolt_results:
            if not brep.IsValid:
                raise RuntimeError("%s NURBS bolt is not valid" % name)
            if not brep.IsSolid:
                raise RuntimeError("%s NURBS bolt is not a closed solid" % name)
            if brep.SolidOrientation != Rhino.Geometry.BrepSolidOrientation.Outward:
                raise RuntimeError("%s NURBS bolt is not outward-oriented" % name)
            naked_edges = brep.DuplicateNakedEdgeCurves(True, True)
            if naked_edges is not None and len(naked_edges) > 0:
                raise RuntimeError("%s NURBS bolt has naked edges" % name)
            object_ids.append(add_rhino_brep_object(brep, name, "PrintableThreads::smoke test"))

        nurbs_bolt_thread_results, nurbs_bolt_thread_name = create_nurbs_bolt_thread_breps(
            12.0,
            3.5,
            0.2,
            thread_length=8.0,
            radial_samples=24,
            axial_samples_per_pitch=8,
            hand="right",
        )
        for brep, name in nurbs_bolt_thread_results:
            if not brep.IsValid:
                raise RuntimeError("%s NURBS bolt thread is not valid" % name)
            if not brep.IsSolid:
                raise RuntimeError("%s NURBS bolt thread is not a closed solid" % name)
            if brep.SolidOrientation != Rhino.Geometry.BrepSolidOrientation.Outward:
                raise RuntimeError("%s NURBS bolt thread is not outward-oriented" % name)
            naked_edges = brep.DuplicateNakedEdgeCurves(True, True)
            if naked_edges is not None and len(naked_edges) > 0:
                raise RuntimeError("%s NURBS bolt thread has naked edges" % name)
            object_ids.append(add_rhino_brep_object(brep, name, "PrintableThreads::smoke test"))

        bolt_cutters = create_hex_bolt_recess_cutter_meshes(
            12.0,
            3.5,
            0.2,
            thread_length=8.0,
            head_length=6.0,
            head_across_flats=22.0,
            radial_segments=24,
            axial_segments_per_pitch=8,
            hand="right",
            head_chamfer=0.9,
            head_clearance=0.2,
            cutter_overrun=3.5,
        )
        for rhino_mesh, mesh_data in bolt_cutters:
            boundary, nonmanifold = mesh_edge_counts(mesh_data)
            if boundary != 0 or nonmanifold != 0:
                raise RuntimeError("%s mesh is not closed" % mesh_data.name)
            object_ids.append(add_rhino_mesh_object(rhino_mesh, mesh_data.name, "PrintableThreads::smoke test"))
        object_ids.extend(_assert_mesh_boolean_difference(bolt_cutters, "hex_bolt_recess"))

        nurbs_cutters = create_nurbs_hex_bolt_recess_cutter_breps(
            12.0,
            3.5,
            0.2,
            thread_length=8.0,
            head_length=6.0,
            head_across_flats=22.0,
            radial_samples=24,
            axial_samples_per_pitch=8,
            hand="right",
            head_chamfer=0.9,
            head_clearance=0.2,
            cutter_overrun=3.5,
        )
        for brep, name in nurbs_cutters:
            if not brep.IsSolid:
                raise RuntimeError("%s NURBS cutter is not a closed solid" % name)
            if brep.SolidOrientation != Rhino.Geometry.BrepSolidOrientation.Outward:
                raise RuntimeError("%s NURBS cutter is not outward-oriented" % name)
            object_ids.append(add_rhino_brep_object(brep, name, "PrintableThreads::smoke test"))
        object_ids.extend(_assert_brep_boolean_difference(nurbs_cutters, "nurbs_hex_bolt_recess"))

        nurbs_thread_cutters, nurbs_thread_cutter_name = create_nurbs_bolt_thread_cutter_breps(
            12.0,
            3.5,
            0.2,
            thread_length=8.0,
            radial_samples=24,
            axial_samples_per_pitch=8,
            hand="right",
            cutter_overrun=3.5,
        )
        for brep, name in nurbs_thread_cutters:
            if not brep.IsValid:
                raise RuntimeError("%s NURBS thread-only cutter is not valid" % name)
            if not brep.IsSolid:
                raise RuntimeError("%s NURBS thread-only cutter is not a closed solid" % name)
            if brep.SolidOrientation != Rhino.Geometry.BrepSolidOrientation.Outward:
                raise RuntimeError("%s NURBS thread-only cutter is not outward-oriented" % name)
            naked_edges = brep.DuplicateNakedEdgeCurves(True, True)
            if naked_edges is not None and len(naked_edges) > 0:
                raise RuntimeError("%s NURBS thread-only cutter has naked edges" % name)
            object_ids.append(add_rhino_brep_object(brep, name, "PrintableThreads::smoke test"))
        object_ids.extend(_assert_brep_boolean_difference(nurbs_thread_cutters, "nurbs_bolt_thread_cutter"))

        metric_screw_ids = []
        metric_cases = [
            ("M1.6", "HexHead", "left"),
            ("M2", "ThreadOnly", "left"),
            ("M3", "HexHead", "right"),
            ("M3", "ThreadOnly", "right"),
        ]
        for size_name, style, hand in metric_cases:
            spec = metric_screw_common.metric_screw_spec(size_name)
            created_metric_ids = metric_screw_common.create_nurbs_metric_screw_from_values(
                rhino_printable_threads,
                size_name,
                style,
                thread_length=metric_screw_common.default_thread_length(spec["nominal"]),
                offset=0.0,
                hand=hand,
            )
            metric_screw_ids.extend(created_metric_ids)
            object_ids.extend(created_metric_ids)
        for object_id in metric_screw_ids:
            rhino_object = sc.doc.Objects.FindId(object_id)
            if rhino_object is None:
                raise RuntimeError("Metric screw object was not found.")
            brep = rhino_object.Geometry
            if not isinstance(brep, Rhino.Geometry.Brep):
                raise RuntimeError("Metric screw object is not a Brep.")
            if not brep.IsValid or not brep.IsSolid:
                raise RuntimeError("%s metric screw Brep is not valid and closed." % rhino_object.Attributes.Name)
            if brep.SolidOrientation != Rhino.Geometry.BrepSolidOrientation.Outward:
                raise RuntimeError("%s metric screw Brep is not outward-oriented." % rhino_object.Attributes.Name)

        sc.doc.Views.Redraw()
        write_status(
            "OK\nobjects=%d\nvertices=%d\nfaces=%d\nmesh_hex_nut_results=%d\nmesh_hex_nut_name=%s\nmesh_hex_nut_cutters=%d\nnurbs_hex_nut_results=%d\nnurbs_hex_nut_name=%s\nnurbs_hex_nut_method=brep\nhex_bolt_results=%d\nhex_bolt_name=%s\nhex_bolt_method=direct_shell\nnurbs_hex_bolt_results=%d\nnurbs_hex_bolt_name=%s\nnurbs_hex_bolt_method=brep\nnurbs_bolt_thread_results=%d\nnurbs_bolt_thread_name=%s\nnurbs_bolt_thread_method=brep\nhex_bolt_recess_cutters=%d\nhex_bolt_recess_mesh_boolean=passed\nnurbs_hex_bolt_recess_cutters=%d\nnurbs_hex_bolt_recess_boolean=passed\nnurbs_bolt_thread_cutters=%d\nnurbs_bolt_thread_cutter_name=%s\nnurbs_bolt_thread_cutter_boolean=passed\nmetric_screw_results=%d\ncleanup=deleted_test_objects\n"
            % (
                len(object_ids),
                sum(len(mesh.vertices) for mesh in meshes.values()),
                sum(len(mesh.faces) for mesh in meshes.values()),
                len(mesh_nut_results),
                mesh_nut_name,
                len(mesh_nut_cutters),
                len(nurbs_nut_results),
                nurbs_nut_name,
                len(bolt_results),
                bolt_name,
                len(nurbs_bolt_results),
                nurbs_bolt_name,
                len(nurbs_bolt_thread_results),
                nurbs_bolt_thread_name,
                len(bolt_cutters),
                len(nurbs_cutters),
                len(nurbs_thread_cutters),
                nurbs_thread_cutter_name,
                len(metric_screw_ids),
            )
        )
        return 0
    except Exception as exc:
        write_status("ERROR\n%s\n" % exc)
        print("PrintableThreads Rhino smoke failed: %s" % exc)
        return 1
    finally:
        for object_id in object_ids:
            sc.doc.Objects.Delete(object_id, True)
        if getattr(sc, "doc", None) is not None:
            sc.doc.Views.Redraw()
        if headless_doc is not None:
            headless_doc.Dispose()
            sc.doc = None
            rhino_printable_threads.sc.doc = None


write_status("STARTED\nstage=main_entry\n")
sys.exit(main())
