from __future__ import print_function

import importlib
import os
import sys


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
RHINO_DIR = os.path.abspath(os.path.join(THIS_DIR, os.pardir))
ROOT_DIR = os.path.abspath(os.path.join(RHINO_DIR, os.pardir))
SRC_DIR = os.path.join(ROOT_DIR, "src")
for path in (SRC_DIR, RHINO_DIR, THIS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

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

from rhino_printable_threads import Rhino, rs, sc


COMBO_LAYER = "%s::NURBS bolt combos" % rhino_printable_threads.LAYER_ROOT


def _translated_brep(brep, x_offset):
    copy = brep.DuplicateBrep()
    if x_offset:
        vector = Rhino.Geometry.Vector3d(float(x_offset), 0.0, 0.0)
        copy.Transform(Rhino.Geometry.Transform.Translation(vector))
    return copy


def _translated_mesh(mesh, x_offset):
    copy = mesh.DuplicateMesh()
    if x_offset:
        vector = Rhino.Geometry.Vector3d(float(x_offset), 0.0, 0.0)
        copy.Transform(Rhino.Geometry.Transform.Translation(vector))
    return copy


def _add_breps(items, layer, color, x_offset=0.0):
    object_ids = []
    for brep, name in items:
        object_ids.append(
            rhino_printable_threads.add_rhino_brep_object(
                _translated_brep(brep, x_offset),
                name,
                layer,
                color,
            )
        )
    return object_ids


def _add_meshes(items, layer, color, x_offset=0.0):
    object_ids = []
    for mesh, name in items:
        object_ids.append(
            rhino_printable_threads.add_rhino_mesh_object(
                _translated_mesh(mesh, x_offset),
                name,
                layer,
                color,
            )
        )
    return object_ids


def _next_slot(slot_index, spacing):
    result = float(slot_index) * float(spacing)
    return result, slot_index + 1


def run_nurbs_bolt_combo(combo_name, include_nurbs_nut=False, include_mesh_nut=False, include_nurbs_cutters=False):
    if Rhino is None:
        print("This script must be run inside Rhino with RunPythonScript.")
        return []

    nominal, pitch, offset, hand, radial_samples, axial_samples_per_pitch = (
        rhino_printable_threads.get_common_options("NURBS sample")
    )
    thread_length = rhino_printable_threads.get_real("Thread length in mm", 18.0, pitch)
    head_length, head_across_flats, head_chamfer = rhino_printable_threads.get_bolt_head_options(nominal, pitch)
    spacing = max(float(head_across_flats) * 1.75, float(nominal) * 2.5, 30.0)

    ids = []
    slot = 0
    x_offset, slot = _next_slot(slot, spacing)
    bolt_breps, bolt_name = rhino_printable_threads.create_nurbs_threaded_hex_bolt_breps(
        nominal,
        pitch,
        offset,
        thread_length,
        head_length,
        head_across_flats,
        radial_samples,
        axial_samples_per_pitch,
        hand,
        head_chamfer=head_chamfer,
    )
    ids.extend(
        _add_breps(
            bolt_breps,
            "%s::finished bolts" % COMBO_LAYER,
            rhino_printable_threads._color(80, 140, 210),
            x_offset,
        )
    )

    if include_nurbs_nut or include_mesh_nut:
        nut_length, nut_across_flats, outer_chamfer, entry_chamfer = rhino_printable_threads.get_hex_nut_options(
            nominal,
            pitch,
        )
        spacing = max(spacing, float(nut_across_flats) * 1.75, 30.0)
        if include_nurbs_nut:
            x_offset, slot = _next_slot(slot, spacing)
            nut_breps, nut_name = rhino_printable_threads.create_nurbs_threaded_hex_nut_breps(
                nominal,
                pitch,
                offset,
                nut_length,
                nut_across_flats,
                radial_samples,
                axial_samples_per_pitch,
                hand,
                outer_chamfer=outer_chamfer,
                entry_chamfer=entry_chamfer,
            )
            ids.extend(
                _add_breps(
                    nut_breps,
                    "%s::NURBS nuts" % COMBO_LAYER,
                    rhino_printable_threads._color(95, 170, 120),
                    x_offset,
                )
            )
        if include_mesh_nut:
            x_offset, slot = _next_slot(slot, spacing)
            nut_meshes, mesh_nut, cutters, mesh_nut_name = rhino_printable_threads.create_threaded_hex_nut_meshes(
                nominal,
                pitch,
                offset,
                nut_length,
                nut_across_flats,
                radial_samples,
                axial_samples_per_pitch,
                hand,
                outer_chamfer=outer_chamfer,
                entry_chamfer=entry_chamfer,
            )
            ids.extend(
                _add_meshes(
                    [(mesh, mesh_nut_name) for mesh in nut_meshes],
                    "%s::mesh nuts" % COMBO_LAYER,
                    rhino_printable_threads._color(95, 170, 120),
                    x_offset,
                )
            )

    if include_nurbs_cutters:
        head_clearance = rhino_printable_threads.get_real("Hex head pocket clearance in mm", max(offset, 0.2), 0.0)
        cutter_overrun = rhino_printable_threads.get_real("Cutter overrun beyond open faces in mm", max(pitch, 1.0), 0.0)
        spacing = max(spacing, (float(head_across_flats) + 2.0 * float(head_clearance)) * 1.75, 30.0)
        x_offset, slot = _next_slot(slot, spacing)
        cutters = rhino_printable_threads.create_nurbs_hex_bolt_recess_cutter_breps(
            nominal,
            pitch,
            offset,
            thread_length,
            head_length,
            head_across_flats,
            radial_samples,
            axial_samples_per_pitch,
            hand,
            head_chamfer=head_chamfer,
            head_clearance=head_clearance,
            cutter_overrun=cutter_overrun,
        )
        ids.extend(
            _add_breps(
                cutters,
                "%s::NURBS recess cutters" % COMBO_LAYER,
                rhino_printable_threads._color(210, 65, 95),
                x_offset,
            )
        )

    group_name = rs.AddGroup(
        "PrintableThreads_%s_%s_x_%s_O_%s" % (combo_name, nominal, pitch, offset)
    )
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated %s combo from %s." % (combo_name, bolt_name))
    return ids
