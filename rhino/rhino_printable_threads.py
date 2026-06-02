from __future__ import print_function

import os
import sys


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(THIS_DIR, os.pardir))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)

from printable_threads import (
    DEFAULT_OFFSETS,
    coupling_pair_meshes,
    surface_profile_points,
    thread_dimensions,
    threaded_hex_nut_mesh,
    thread_mesh,
    tooth_profile_polygon,
)

try:
    import Rhino
    import rhinoscriptsyntax as rs
    import scriptcontext as sc
    import System.Drawing
except ImportError:
    Rhino = None
    rs = None
    sc = None


LAYER_ROOT = "PrintableThreads"


def _color(r, g, b):
    return System.Drawing.Color.FromArgb(int(r), int(g), int(b))


def ensure_layer(name, color=None):
    parts = name.split("::")
    parent_index = -1
    full = []
    for index, part in enumerate(parts):
        full.append(part)
        full_path = "::".join(full)
        layer_index = sc.doc.Layers.FindByFullPath(full_path, -1)
        if layer_index < 0:
            layer = Rhino.DocObjects.Layer()
            layer.Name = part
            if parent_index >= 0:
                layer.ParentLayerId = sc.doc.Layers[parent_index].Id
            if color is not None and index == len(parts) - 1:
                layer.Color = color
            layer_index = sc.doc.Layers.Add(layer)
        parent_index = layer_index
    return parent_index


def set_object_attributes(object_id, name, layer_index, color=None):
    rhino_object = sc.doc.Objects.FindId(object_id)
    attributes = rhino_object.Attributes
    attributes.Name = name
    attributes.LayerIndex = layer_index
    if color is not None:
        attributes.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
        attributes.ObjectColor = color
    sc.doc.Objects.ModifyAttributes(object_id, attributes, True)


def mesh_data_to_rhino_mesh(mesh_data):
    mesh = Rhino.Geometry.Mesh()
    for x, y, z in mesh_data.vertices:
        mesh.Vertices.Add(float(x), float(y), float(z))
    for face in mesh_data.faces:
        if len(face) == 3:
            mesh.Faces.AddFace(int(face[0]), int(face[1]), int(face[2]))
        elif len(face) == 4:
            mesh.Faces.AddFace(int(face[0]), int(face[1]), int(face[2]), int(face[3]))
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    return mesh


def add_rhino_mesh_object(mesh, name, layer_name, color=None):
    layer_index = ensure_layer(layer_name, color)
    object_id = sc.doc.Objects.AddMesh(mesh)
    set_object_attributes(object_id, name, layer_index, color)
    return object_id


def add_mesh_object(mesh_data, layer_name, color=None):
    return add_rhino_mesh_object(mesh_data_to_rhino_mesh(mesh_data), mesh_data.name, layer_name, color)


def create_threaded_hex_nut_meshes(
    nominal,
    pitch,
    offset,
    nut_length,
    across_flats,
    radial_segments,
    axial_segments_per_pitch,
    hand,
    outer_chamfer=1.0,
    entry_chamfer=0.0,
):
    internal = thread_dimensions(nominal, pitch, offset, "internal")
    z_min = -float(nut_length) / 2.0
    nut = threaded_hex_nut_mesh(
        internal,
        nut_length,
        across_flats,
        outer_chamfer=outer_chamfer,
        entry_chamfer=entry_chamfer,
        radial_segments=radial_segments,
        axial_segments_per_pitch=axial_segments_per_pitch,
        z_min=z_min,
        hand=hand,
        name="%s_%s_threaded_hex_nut" % (internal.designation, internal.thread_class),
    )
    return [mesh_data_to_rhino_mesh(nut)], nut, [], nut.name


def add_polyline(points, layer_name, name, origin=(0.0, 0.0, 0.0), color=None):
    layer_index = ensure_layer(layer_name, color)
    ox, oy, oz = origin
    rhino_points = [Rhino.Geometry.Point3d(ox + axial, oy + radius, oz) for axial, radius in points]
    object_id = sc.doc.Objects.AddPolyline(rhino_points)
    set_object_attributes(object_id, name, layer_index, color)
    return object_id


def get_real(prompt, default, minimum=None):
    value = rs.GetReal("%s <%s>" % (prompt, default), default, minimum)
    if value is None:
        raise KeyboardInterrupt()
    return float(value)


def get_integer(prompt, default, minimum=None):
    value = rs.GetInteger("%s <%s>" % (prompt, default), default, minimum)
    if value is None:
        raise KeyboardInterrupt()
    return int(value)


def get_common_options():
    nominal = get_real("Nominal diameter in mm", 20.0, 1.0)
    pitch = get_real("Pitch in mm", 3.5, 0.1)
    offset = get_real("Tolerance offset in mm: %s" % ", ".join(str(v) for v in DEFAULT_OFFSETS), 0.2, 0.0)
    hand = rs.GetString("Thread hand", "Right", ["Right", "Left"])
    if hand is None:
        raise KeyboardInterrupt()
    radial_segments = get_integer("Radial mesh segments", 96, 12)
    axial_segments_per_pitch = get_integer("Axial mesh segments per pitch", 48, 8)
    return nominal, pitch, offset, hand.lower(), radial_segments, axial_segments_per_pitch


def add_profiles(nominal, pitch, offset, origin_x=None):
    external = thread_dimensions(nominal, pitch, offset, "external")
    internal = thread_dimensions(nominal, pitch, offset, "internal")
    if origin_x is None:
        origin_x = max(nominal * 1.7, nominal + 10.0)
    layer = "%s::profiles" % LAYER_ROOT
    blue = _color(70, 120, 220)
    red = _color(220, 80, 70)
    objects = []
    objects.append(
        add_polyline(
            surface_profile_points(external),
            layer,
            "%s_%s_external_surface_profile" % (external.designation, external.thread_class),
            (origin_x, 0.0, 0.0),
            blue,
        )
    )
    objects.append(
        add_polyline(
            tooth_profile_polygon(external),
            layer,
            "%s_%s_external_tooth_polygon" % (external.designation, external.thread_class),
            (origin_x, 0.0, 0.0),
            blue,
        )
    )
    objects.append(
        add_polyline(
            surface_profile_points(internal),
            layer,
            "%s_%s_internal_cutter_surface_profile" % (internal.designation, internal.thread_class),
            (origin_x, nominal * 0.8, 0.0),
            red,
        )
    )
    objects.append(
        add_polyline(
            tooth_profile_polygon(internal),
            layer,
            "%s_%s_internal_cutter_tooth_polygon" % (internal.designation, internal.thread_class),
            (origin_x, nominal * 0.8, 0.0),
            red,
        )
    )
    return objects


def create_pair():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    rod_length = get_real("Threaded length of each external half in mm", 18.0, pitch)
    gap = get_real("Gap between the two external halves in mm", 1.0, 0.0)
    nut_length = get_real("Coupling nut or cutter length in mm", 2.0 * rod_length + gap, pitch)
    across_flats = get_real("Hex nut blank across-flats size in mm", max(nominal * 1.8, nominal + 8.0), nominal)

    meshes = coupling_pair_meshes(
        nominal,
        pitch,
        offset,
        rod_length,
        gap,
        nut_length,
        across_flats,
        radial_segments,
        axial_segments_per_pitch,
        hand,
    )
    ids = []
    ids.append(add_mesh_object(meshes["left_external_half"], "%s::external halves" % LAYER_ROOT, _color(70, 120, 220)))
    ids.append(add_mesh_object(meshes["right_external_half"], "%s::external halves" % LAYER_ROOT, _color(70, 120, 220)))
    ids.append(add_mesh_object(meshes["hex_nut_blank"], "%s::nut blank" % LAYER_ROOT, _color(160, 160, 160)))
    ids.append(add_mesh_object(meshes["internal_nut_cutter"], "%s::boolean cutters" % LAYER_ROOT, _color(220, 80, 70)))
    ids.extend(add_profiles(nominal, pitch, offset))
    group_name = rs.AddGroup("PrintableThreads_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    return ids


def create_external():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    length = get_real("Thread length in mm", 18.0, pitch)
    dims = thread_dimensions(nominal, pitch, offset, "external")
    mesh = thread_mesh(dims, length, radial_segments, axial_segments_per_pitch, hand=hand)
    ids = [add_mesh_object(mesh, "%s::external threads" % LAYER_ROOT, _color(70, 120, 220))]
    ids.extend(add_profiles(nominal, pitch, offset))
    return ids


def create_internal_cutter():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    length = get_real("Cutter length in mm", 36.0, pitch)
    dims = thread_dimensions(nominal, pitch, offset, "internal")
    mesh = thread_mesh(
        dims,
        length,
        radial_segments,
        axial_segments_per_pitch,
        z_min=-length / 2.0,
        hand=hand,
        name="%s_%s_internal_boolean_cutter" % (dims.designation, dims.thread_class),
    )
    ids = [add_mesh_object(mesh, "%s::boolean cutters" % LAYER_ROOT, _color(220, 80, 70))]
    ids.extend(add_profiles(nominal, pitch, offset))
    return ids


def create_hex_nut():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    nut_length = get_real("Finished hex nut length in mm", max(nominal, pitch * 6.0), pitch)
    across_flats = get_real("Hex nut across-flats size in mm", max(nominal * 1.8, nominal + 8.0), nominal)
    default_outer_chamfer = round(min(pitch * 0.45, across_flats * 0.06, nut_length * 0.12), 3)
    outer_chamfer = get_real("Outer face chamfer in mm, 0 for none", default_outer_chamfer, 0.0)
    entry_chamfer = get_real("Thread opening lead-in in mm, 0 recommended", 0.0, 0.0)
    nut_meshes, nut, cutters, name = create_threaded_hex_nut_meshes(
        nominal,
        pitch,
        offset,
        nut_length,
        across_flats,
        radial_segments,
        axial_segments_per_pitch,
        hand,
        outer_chamfer=outer_chamfer,
        entry_chamfer=entry_chamfer,
    )
    ids = []
    for index, nut_mesh in enumerate(nut_meshes):
        suffix = "" if len(nut_meshes) == 1 else "_%d" % (index + 1)
        ids.append(
            add_rhino_mesh_object(
                nut_mesh,
                name + suffix,
                "%s::finished hex nuts" % LAYER_ROOT,
                _color(95, 170, 120),
            )
        )
    ids.extend(add_profiles(nominal, pitch, offset))
    group_name = rs.AddGroup("PrintableThreads_hex_nut_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated finished hex nut mesh %s." % nut.name)
    return ids


def create_profiles_only():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    return add_profiles(nominal, pitch, offset, 0.0)


def main():
    if Rhino is None:
        print("This script must be run inside Rhino with RunPythonScript.")
        return

    mode = rs.GetString(
        "Printable thread tool",
        "Pair",
        ["Pair", "HexNut", "External", "InternalCutter", "Profiles"],
    )
    if mode is None:
        return

    try:
        if mode == "Pair":
            created = create_pair()
        elif mode == "HexNut":
            created = create_hex_nut()
        elif mode == "External":
            created = create_external()
        elif mode == "InternalCutter":
            created = create_internal_cutter()
        else:
            created = create_profiles_only()
    except KeyboardInterrupt:
        print("Printable thread creation cancelled.")
        return

    sc.doc.Views.Redraw()
    print("Created %d PrintableThreads object(s)." % len(created))
    print("For a nut/body, subtract the red internal cutter from the gray blank/body with MeshBooleanDifference.")


if __name__ == "__main__":
    main()
