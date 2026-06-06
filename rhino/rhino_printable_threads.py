from __future__ import print_function

import math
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
    hex_bolt_recess_cutter_meshes,
    radius_at_phase,
    surface_profile_points,
    thread_dimensions,
    threaded_hex_bolt_mesh,
    threaded_hex_nut_mesh,
    thread_mesh,
    tooth_profile_polygon,
)

try:
    import Rhino
    import rhinoscriptsyntax as rs
    import scriptcontext as sc
    import System
    import System.Drawing
except ImportError:
    Rhino = None
    rs = None
    sc = None


LAYER_ROOT = "PrintableThreads"
GEOMETRY_OPTIONS = ["NURBS", "Mesh"]
NURBS_TOOL_OPTIONS = [
    "HexNut",
    "Bolt",
    "BoltThread",
    "MetricScrew",
    "BoltCutter",
    "BoltThreadCutter",
    "Profiles",
]
MESH_TOOL_OPTIONS = [
    "Pair",
    "HexNut",
    "Bolt",
    "BoltCutter",
    "ExternalThread",
    "InternalCutter",
    "Profiles",
]


def active_rhino_doc():
    if Rhino is None or sc is None:
        return None
    doc = getattr(sc, "doc", None)
    if doc is None:
        doc = Rhino.RhinoDoc.ActiveDoc
        if doc is not None:
            sc.doc = doc
    return doc


def _color(r, g, b):
    return System.Drawing.Color.FromArgb(int(r), int(g), int(b))


def ensure_model_units_mm():
    if Rhino is None or sc is None:
        return
    doc = active_rhino_doc()
    if doc is None:
        raise RuntimeError("PrintableThreads needs an active Rhino document.")
    if doc.ModelUnitSystem != Rhino.UnitSystem.Millimeters:
        raise RuntimeError(
            "PrintableThreads expects millimeter model units. Current Rhino units are %s."
            % doc.ModelUnitSystem
        )


def max_external_thread_offset_for_prompt(nominal_diameter, pitch):
    h = (float(pitch) / 2.0) / math.tan(math.radians(30.0))
    pitch_diameter = float(nominal_diameter) - 2.0 * (3.0 * h / 8.0)
    minor_diameter = float(nominal_diameter) - 2.0 * (5.0 * h / 8.0)
    return min(float(nominal_diameter), pitch_diameter, minor_diameter) - 0.001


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
    if not mesh.IsValid:
        raise RuntimeError("%s Rhino mesh is not valid after conversion." % mesh_data.name)
    if not mesh.IsClosed:
        raise RuntimeError("%s Rhino mesh is not closed after conversion." % mesh_data.name)
    return mesh


def add_rhino_mesh_object(mesh, name, layer_name, color=None):
    layer_index = ensure_layer(layer_name, color)
    object_id = sc.doc.Objects.AddMesh(mesh)
    set_object_attributes(object_id, name, layer_index, color)
    return object_id


def add_mesh_object(mesh_data, layer_name, color=None):
    return add_rhino_mesh_object(mesh_data_to_rhino_mesh(mesh_data), mesh_data.name, layer_name, color)


def add_rhino_brep_object(brep, name, layer_name, color=None):
    layer_index = ensure_layer(layer_name, color)
    object_id = sc.doc.Objects.AddBrep(brep)
    set_object_attributes(object_id, name, layer_index, color)
    return object_id


def _dotnet_list(item_type, values):
    result = System.Collections.Generic.List[item_type]()
    for value in values:
        result.Add(value)
    return result


def _hand_sign(hand):
    text = str(hand).lower()
    if text in ("right", "rh", "r"):
        return 1.0
    if text in ("left", "lh", "l"):
        return -1.0
    raise ValueError("hand must be 'right' or 'left'")


def _closed_nurbs_curve_from_points(points, smooth=False):
    if smooth and len(points) >= 5:
        try:
            point_list = _dotnet_list(Rhino.Geometry.Point3d, points)
            curve = Rhino.Geometry.Curve.CreateInterpolatedCurve(
                point_list,
                3,
                Rhino.Geometry.CurveKnotStyle.Periodic,
            )
            if curve is not None and curve.IsClosed:
                return curve
        except Exception:
            pass

    polyline = Rhino.Geometry.Polyline()
    for point in points:
        polyline.Add(point)
    polyline.Add(points[0])
    return polyline.ToNurbsCurve()


def _brep_from_lofted_closed_curves(curves, name):
    tolerance = sc.doc.ModelAbsoluteTolerance
    breps = Rhino.Geometry.Brep.CreateFromLoft(
        _dotnet_list(Rhino.Geometry.Curve, curves),
        Rhino.Geometry.Point3d.Unset,
        Rhino.Geometry.Point3d.Unset,
        Rhino.Geometry.LoftType.Normal,
        False,
    )
    if breps is None or len(breps) == 0:
        raise RuntimeError("Could not loft %s." % name)

    brep = breps[0]
    capped = brep.CapPlanarHoles(tolerance)
    if capped is not None:
        brep = capped

    if not brep.IsSolid:
        pieces = [brep]
        for curve in (curves[0], curves[-1]):
            caps = Rhino.Geometry.Brep.CreatePlanarBreps(curve, tolerance)
            if caps is not None:
                for cap in caps:
                    pieces.append(cap)
        joined = Rhino.Geometry.Brep.JoinBreps(_dotnet_list(Rhino.Geometry.Brep, pieces), tolerance)
        if joined is not None and len(joined) > 0:
            brep = joined[0]
            capped = brep.CapPlanarHoles(tolerance)
            if capped is not None:
                brep = capped

    if not brep.IsSolid:
        raise RuntimeError("%s NURBS cutter is not a closed solid." % name)
    return _validate_outward_solid_brep(brep, name)


def _thread_ring_points(dimensions, z, radial_samples, hand, origin=(0.0, 0.0, 0.0), radial_offset=0.0):
    sign = _hand_sign(hand)
    ox, oy, oz = origin
    points = []
    for i in range(int(radial_samples)):
        theta = 2.0 * math.pi * float(i) / float(radial_samples)
        phase = float(z) - sign * dimensions.pitch * theta / (2.0 * math.pi)
        radius = radius_at_phase(dimensions, phase) + float(radial_offset)
        points.append(
            Rhino.Geometry.Point3d(
                ox + radius * math.cos(theta),
                oy + radius * math.sin(theta),
                oz + float(z),
            )
        )
    return points


def _thread_ring_curve(dimensions, z, radial_samples, hand, origin=(0.0, 0.0, 0.0), radial_offset=0.0):
    points = _thread_ring_points(dimensions, z, radial_samples, hand, origin, radial_offset)
    return _closed_nurbs_curve_from_points(points, smooth=True)


def _loft_open_brep_from_closed_curves(curves, name):
    tolerance = sc.doc.ModelAbsoluteTolerance
    breps = Rhino.Geometry.Brep.CreateFromLoft(
        _dotnet_list(Rhino.Geometry.Curve, curves),
        Rhino.Geometry.Point3d.Unset,
        Rhino.Geometry.Point3d.Unset,
        Rhino.Geometry.LoftType.Normal,
        False,
    )
    if breps is None or len(breps) == 0:
        raise RuntimeError("Could not loft %s." % name)
    if len(breps) == 1:
        return breps[0]
    joined = Rhino.Geometry.Brep.JoinBreps(_dotnet_list(Rhino.Geometry.Brep, breps), tolerance)
    if joined is not None and len(joined) > 0:
        return _best_joined_brep(joined, name)
    raise RuntimeError("Could not join loft pieces for %s." % name)


def _orient_single_face_brep_z(brep, desired_z_sign):
    if desired_z_sign is None:
        return brep
    if brep is None or brep.Faces.Count == 0:
        return brep

    face = brep.Faces[0]
    u_domain = face.Domain(0)
    v_domain = face.Domain(1)
    u = (u_domain.T0 + u_domain.T1) * 0.5
    v = (v_domain.T0 + v_domain.T1) * 0.5
    normal = face.NormalAt(u, v)
    if normal is not None and normal.Z * float(desired_z_sign) < 0.0:
        brep.Flip()
    return brep


def _planar_breps_from_curve(curve, name, desired_z_sign=None):
    tolerance = sc.doc.ModelAbsoluteTolerance
    caps = Rhino.Geometry.Brep.CreatePlanarBreps(curve, tolerance)
    if caps is None or len(caps) == 0:
        raise RuntimeError("Could not cap %s." % name)
    return [_orient_single_face_brep_z(cap, desired_z_sign) for cap in caps]


def _planar_annular_brep(outer_curve, inner_curve, name, desired_z_sign=None):
    tolerance = sc.doc.ModelAbsoluteTolerance
    tolerances = (tolerance, tolerance * 2.0)
    for active_tolerance in tolerances:
        for reverse_inner in (True, False):
            outer = outer_curve.DuplicateCurve()
            inner = inner_curve.DuplicateCurve()
            if reverse_inner:
                inner.Reverse()
            curves = _dotnet_list(Rhino.Geometry.Curve, [outer, inner])
            caps = Rhino.Geometry.Brep.CreatePlanarBreps(curves, active_tolerance)
            if caps is None or len(caps) == 0:
                continue
            for cap in caps:
                if cap is None or not cap.IsValid:
                    continue
                for face in cap.Faces:
                    if face.Loops.Count == 2:
                        return _orient_single_face_brep_z(cap, desired_z_sign)
    for reverse_inner in (True, False):
        outer = outer_curve.DuplicateCurve()
        inner = inner_curve.DuplicateCurve()
        if reverse_inner:
            inner.Reverse()
        curves = _dotnet_list(Rhino.Geometry.Curve, [outer, inner])
        caps = Rhino.Geometry.Brep.CreatePlanarBreps(curves, tolerance)
        if caps is None or len(caps) == 0:
            continue
        for cap in caps:
            if cap is None:
                continue
            for face in cap.Faces:
                if face.Loops.Count >= 2:
                    return _orient_single_face_brep_z(cap, desired_z_sign)
    raise RuntimeError("Could not create annular cap for %s." % name)


def _validate_outward_solid_brep(brep, name):
    if not brep.IsSolid:
        raise RuntimeError("%s NURBS Brep is not a closed solid." % name)
    if not brep.IsValid:
        raise RuntimeError("%s NURBS Brep is not valid." % name)
    if brep.SolidOrientation == Rhino.Geometry.BrepSolidOrientation.Inward:
        brep.Flip()
    if brep.SolidOrientation != Rhino.Geometry.BrepSolidOrientation.Outward:
        raise RuntimeError("%s NURBS Brep solid orientation is unknown." % name)
    return brep


def _best_joined_brep(joined, name):
    best = None
    best_score = -1
    diagnostics = []
    for index, candidate in enumerate(joined):
        score = 0
        if candidate is not None:
            if candidate.IsValid:
                score += 4
            if candidate.IsSolid:
                score += 8
            if candidate.SolidOrientation == Rhino.Geometry.BrepSolidOrientation.Outward:
                score += 2
            elif candidate.SolidOrientation == Rhino.Geometry.BrepSolidOrientation.Inward:
                score += 1
        diagnostics.append(
            "%d:valid=%s,solid=%s,orientation=%s"
            % (
                index,
                None if candidate is None else candidate.IsValid,
                None if candidate is None else candidate.IsSolid,
                None if candidate is None else candidate.SolidOrientation,
            )
        )
        if score > best_score:
            best = candidate
            best_score = score

    if best is not None and best.IsSolid:
        return _validate_outward_solid_brep(best, name)
    raise RuntimeError("Could not find valid closed solid for %s. Candidates: %s" % (name, "; ".join(diagnostics)))


def _outward_oriented_solid_brep(pieces, name):
    tolerance = sc.doc.ModelAbsoluteTolerance
    joined = Rhino.Geometry.Brep.JoinBreps(_dotnet_list(Rhino.Geometry.Brep, pieces), tolerance)
    if joined is None or len(joined) == 0:
        joined = Rhino.Geometry.Brep.JoinBreps(_dotnet_list(Rhino.Geometry.Brep, pieces), tolerance * 2.0)
    if joined is None or len(joined) == 0:
        raise RuntimeError("Could not join %s." % name)

    return _best_joined_brep(joined, name)


def create_nurbs_thread_cutter_brep(
    dimensions,
    length,
    radial_samples=96,
    axial_samples_per_pitch=24,
    z_min=0.0,
    hand="right",
    origin=(0.0, 0.0, 0.0),
    name=None,
):
    length = float(length)
    radial_samples = int(radial_samples)
    axial_samples_per_pitch = int(axial_samples_per_pitch)
    if dimensions.gender != "internal":
        raise ValueError("create_nurbs_thread_cutter_brep requires internal thread dimensions")
    if length <= 0:
        raise ValueError("length must be positive")
    if radial_samples < 12:
        raise ValueError("radial_samples must be at least 12")
    if axial_samples_per_pitch < 8:
        raise ValueError("axial_samples_per_pitch must be at least 8")

    turns = length / dimensions.pitch
    z_segments = max(1, int(math.ceil(turns * axial_samples_per_pitch)))
    curves = []
    for j in range(z_segments + 1):
        local_z = length * float(j) / float(z_segments)
        curves.append(_thread_ring_curve(dimensions, float(z_min) + local_z, radial_samples, hand, origin))

    brep_name = name or "%s_%s_nurbs_thread_cutter" % (dimensions.designation, dimensions.thread_class)
    return _brep_from_lofted_closed_curves(curves, brep_name), brep_name


def create_nurbs_external_thread_brep(
    dimensions,
    length,
    radial_samples=96,
    axial_samples_per_pitch=48,
    z_min=0.0,
    hand="right",
    origin=(0.0, 0.0, 0.0),
    name=None,
):
    length = float(length)
    radial_samples = int(radial_samples)
    axial_samples_per_pitch = int(axial_samples_per_pitch)
    if dimensions.gender != "external":
        raise ValueError("create_nurbs_external_thread_brep requires external thread dimensions")
    if length <= 0:
        raise ValueError("length must be positive")
    if radial_samples < 12:
        raise ValueError("radial_samples must be at least 12")
    if axial_samples_per_pitch < 8:
        raise ValueError("axial_samples_per_pitch must be at least 8")

    turns = length / dimensions.pitch
    z_segments = max(1, int(math.ceil(turns * axial_samples_per_pitch)))
    brep_name = name or "%s_%s_nurbs_bolt_thread" % (dimensions.designation, dimensions.thread_class)

    curves = []
    for j in range(z_segments + 1):
        local_z = length * float(j) / float(z_segments)
        curves.append(_thread_ring_curve(dimensions, float(z_min) + local_z, radial_samples, hand, origin))

    pieces = [_loft_open_brep_from_closed_curves(curves, "%s_thread" % brep_name)]
    for cap in _planar_breps_from_curve(curves[0].DuplicateCurve(), "%s_start" % brep_name, -1.0):
        pieces.append(cap)
    for cap in _planar_breps_from_curve(curves[-1].DuplicateCurve(), "%s_end" % brep_name, 1.0):
        pieces.append(cap)

    return _outward_oriented_solid_brep(pieces, brep_name), brep_name


def _hex_ring_points(across_flats, z, origin=(0.0, 0.0, 0.0)):
    ox, oy, oz = origin
    circumradius = float(across_flats) / math.sqrt(3.0)
    points = []
    for i in range(6):
        theta = math.pi / 6.0 + 2.0 * math.pi * float(i) / 6.0
        points.append(
            Rhino.Geometry.Point3d(
                ox + circumradius * math.cos(theta),
                oy + circumradius * math.sin(theta),
                oz + float(z),
            )
        )
    return points


def create_nurbs_chamfered_hex_brep(
    length,
    across_flats,
    chamfer=1.0,
    z_min=0.0,
    origin=(0.0, 0.0, 0.0),
    name="nurbs_chamfered_hex",
):
    length = float(length)
    across_flats = float(across_flats)
    chamfer = float(chamfer)
    if length <= 0:
        raise ValueError("length must be positive")
    if across_flats <= 0:
        raise ValueError("across_flats must be positive")
    if chamfer < 0:
        raise ValueError("chamfer must be zero or positive")
    if chamfer * 2.0 >= length:
        chamfer = 0.0

    z0 = float(z_min)
    end_across_flats = across_flats - 2.0 * chamfer
    if chamfer <= 0 or end_across_flats <= 0:
        ring_specs = [(across_flats, z0), (across_flats, z0 + length)]
    else:
        ring_specs = [
            (end_across_flats, z0),
            (across_flats, z0 + chamfer),
            (across_flats, z0 + length - chamfer),
            (end_across_flats, z0 + length),
        ]

    tolerance = sc.doc.ModelAbsoluteTolerance
    rings = [_hex_ring_points(ring_across_flats, z, origin) for ring_across_flats, z in ring_specs]
    pieces = []
    for ring_index in range(len(rings) - 1):
        lower = rings[ring_index]
        upper = rings[ring_index + 1]
        for i in range(6):
            ni = (i + 1) % 6
            face = Rhino.Geometry.Brep.CreateFromCornerPoints(lower[i], lower[ni], upper[ni], upper[i], tolerance)
            if face is None:
                raise RuntimeError("Could not build side face for %s." % name)
            pieces.append(face)

    for ring, desired_z_sign in ((rings[0], -1.0), (rings[-1], 1.0)):
        for cap in _planar_breps_from_curve(_closed_nurbs_curve_from_points(ring), name, desired_z_sign):
            pieces.append(cap)

    return _outward_oriented_solid_brep(pieces, name)


def create_nurbs_hex_bolt_recess_cutter_breps(
    nominal,
    pitch,
    offset,
    thread_length,
    head_length,
    head_across_flats,
    radial_samples,
    axial_samples_per_pitch,
    hand,
    head_chamfer=1.0,
    head_clearance=0.2,
    cutter_overrun=2.0,
):
    thread_length = float(thread_length)
    head_length = float(head_length)
    head_across_flats = float(head_across_flats)
    head_chamfer = float(head_chamfer)
    head_clearance = float(head_clearance)
    cutter_overrun = float(cutter_overrun)
    radial_samples = int(radial_samples)
    axial_samples_per_pitch = int(axial_samples_per_pitch)
    internal = thread_dimensions(nominal, pitch, offset, "internal")
    if thread_length <= 0:
        raise ValueError("thread_length must be positive")
    if head_length <= 0:
        raise ValueError("head_length must be positive")
    if head_across_flats <= internal.major_diameter:
        raise ValueError("head_across_flats must be larger than the thread major diameter")
    if head_chamfer < 0 or head_clearance < 0 or cutter_overrun < 0:
        raise ValueError("head_chamfer, head_clearance, and cutter_overrun must be zero or positive")
    if radial_samples < 12:
        raise ValueError("radial_samples must be at least 12")
    if axial_samples_per_pitch < 8:
        raise ValueError("axial_samples_per_pitch must be at least 8")

    base_name = "%s_%s_nurbs_hex_bolt_recess" % (internal.designation, internal.thread_class)
    thread_brep, thread_name = create_nurbs_thread_cutter_brep(
        internal,
        thread_length + 2.0 * cutter_overrun,
        radial_samples=radial_samples,
        axial_samples_per_pitch=axial_samples_per_pitch,
        z_min=-cutter_overrun,
        hand=hand,
        name="%s_thread_cutter" % base_name,
    )
    head_name = "%s_head_cutter" % base_name
    head_brep = create_nurbs_chamfered_hex_brep(
        head_length + cutter_overrun,
        head_across_flats + 2.0 * head_clearance,
        chamfer=head_chamfer,
        z_min=-head_length - cutter_overrun,
        name=head_name,
    )
    return [(head_brep, head_name), (thread_brep, thread_name)]


def create_nurbs_bolt_thread_cutter_breps(
    nominal,
    pitch,
    offset,
    thread_length,
    radial_samples,
    axial_samples_per_pitch,
    hand,
    cutter_overrun=2.0,
):
    thread_length = float(thread_length)
    cutter_overrun = float(cutter_overrun)
    radial_samples = int(radial_samples)
    axial_samples_per_pitch = int(axial_samples_per_pitch)
    internal = thread_dimensions(nominal, pitch, offset, "internal")
    if thread_length <= 0:
        raise ValueError("thread_length must be positive")
    if cutter_overrun < 0:
        raise ValueError("cutter_overrun must be zero or positive")
    if radial_samples < 12:
        raise ValueError("radial_samples must be at least 12")
    if axial_samples_per_pitch < 8:
        raise ValueError("axial_samples_per_pitch must be at least 8")

    base_name = "%s_%s_nurbs_bolt_thread_cutter" % (internal.designation, internal.thread_class)
    thread_brep, thread_name = create_nurbs_thread_cutter_brep(
        internal,
        thread_length + 2.0 * cutter_overrun,
        radial_samples=radial_samples,
        axial_samples_per_pitch=axial_samples_per_pitch,
        z_min=-cutter_overrun,
        hand=hand,
        name=base_name,
    )
    return [(thread_brep, thread_name)], thread_name


def create_nurbs_threaded_hex_nut_brep(
    dimensions,
    length,
    across_flats,
    outer_chamfer=1.0,
    entry_chamfer=0.0,
    radial_samples=96,
    axial_samples_per_pitch=48,
    z_min=0.0,
    hand="right",
    origin=(0.0, 0.0, 0.0),
    name=None,
):
    length = float(length)
    across_flats = float(across_flats)
    outer_chamfer = float(outer_chamfer)
    entry_chamfer = float(entry_chamfer)
    radial_samples = int(radial_samples)
    axial_samples_per_pitch = int(axial_samples_per_pitch)
    if dimensions.gender != "internal":
        raise ValueError("create_nurbs_threaded_hex_nut_brep requires internal thread dimensions")
    if length <= 0:
        raise ValueError("length must be positive")
    if across_flats <= dimensions.major_diameter:
        raise ValueError("across_flats must be larger than the thread major diameter")
    if outer_chamfer < 0 or entry_chamfer < 0:
        raise ValueError("chamfers must be zero or positive")
    if radial_samples < 12:
        raise ValueError("radial_samples must be at least 12")
    if axial_samples_per_pitch < 8:
        raise ValueError("axial_samples_per_pitch must be at least 8")

    z0 = float(z_min)
    if outer_chamfer * 2.0 >= length:
        outer_chamfer = 0.0
    end_across_flats = across_flats - 2.0 * outer_chamfer
    if outer_chamfer <= 0 or end_across_flats <= dimensions.major_diameter:
        outer_ring_specs = [(across_flats, z0), (across_flats, z0 + length)]
    else:
        outer_ring_specs = [
            (end_across_flats, z0),
            (across_flats, z0 + outer_chamfer),
            (across_flats, z0 + length - outer_chamfer),
            (end_across_flats, z0 + length),
        ]

    max_inner_diameter_at_ends = dimensions.major_diameter + 2.0 * entry_chamfer
    minimum_outer_across_flats = min(ring_across_flats for ring_across_flats, z in outer_ring_specs)
    if max_inner_diameter_at_ends >= minimum_outer_across_flats:
        raise ValueError("entry_chamfer leaves no wall thickness at the nut ends")

    turns = length / dimensions.pitch
    z_segments = max(1, int(math.ceil(turns * axial_samples_per_pitch)))
    brep_name = name or "%s_%s_threaded_hex_nut_nurbs" % (dimensions.designation, dimensions.thread_class)

    outer_rings = [_hex_ring_points(ring_across_flats, z, origin) for ring_across_flats, z in outer_ring_specs]
    pieces = []
    tolerance = sc.doc.ModelAbsoluteTolerance
    for ring_index in range(len(outer_rings) - 1):
        lower = outer_rings[ring_index]
        upper = outer_rings[ring_index + 1]
        for i in range(6):
            ni = (i + 1) % 6
            face = Rhino.Geometry.Brep.CreateFromCornerPoints(lower[i], lower[ni], upper[ni], upper[i], tolerance)
            if face is None:
                raise RuntimeError("Could not build outer side face for %s." % brep_name)
            pieces.append(face)

    inner_curves = []
    for j in range(z_segments + 1):
        local_z = length * float(j) / float(z_segments)
        actual_z = z0 + local_z
        distance_to_end = min(local_z, length - local_z)
        radial_offset = 0.0
        if entry_chamfer > 0 and distance_to_end < entry_chamfer:
            radial_offset = entry_chamfer * (entry_chamfer - distance_to_end) / entry_chamfer
        inner_curves.append(
            _thread_ring_curve(dimensions, actual_z, radial_samples, hand, origin, radial_offset=radial_offset)
        )
    inner_thread = _loft_open_brep_from_closed_curves(inner_curves, "%s_inner_thread" % brep_name)
    inner_thread.Flip()
    pieces.append(inner_thread)

    bottom_outer_curve = _closed_nurbs_curve_from_points(outer_rings[0])
    top_outer_curve = _closed_nurbs_curve_from_points(outer_rings[-1])
    pieces.append(_planar_annular_brep(bottom_outer_curve, inner_curves[0], "%s_bottom" % brep_name, -1.0))
    pieces.append(_planar_annular_brep(top_outer_curve, inner_curves[-1], "%s_top" % brep_name, 1.0))

    return _outward_oriented_solid_brep(pieces, brep_name), brep_name


def create_nurbs_threaded_hex_nut_breps(
    nominal,
    pitch,
    offset,
    nut_length,
    across_flats,
    radial_samples,
    axial_samples_per_pitch,
    hand,
    outer_chamfer=1.0,
    entry_chamfer=0.0,
):
    internal = thread_dimensions(nominal, pitch, offset, "internal")
    z_min = -float(nut_length) / 2.0
    brep, brep_name = create_nurbs_threaded_hex_nut_brep(
        internal,
        nut_length,
        across_flats,
        outer_chamfer=outer_chamfer,
        entry_chamfer=entry_chamfer,
        radial_samples=radial_samples,
        axial_samples_per_pitch=axial_samples_per_pitch,
        z_min=z_min,
        hand=hand,
        name="%s_%s_threaded_hex_nut_nurbs" % (internal.designation, internal.thread_class),
    )
    return [(brep, brep_name)], brep_name


def create_nurbs_threaded_hex_bolt_brep(
    dimensions,
    thread_length,
    head_length,
    head_across_flats,
    head_chamfer=1.0,
    radial_samples=96,
    axial_samples_per_pitch=48,
    z_min=0.0,
    hand="right",
    origin=(0.0, 0.0, 0.0),
    name=None,
):
    thread_length = float(thread_length)
    head_length = float(head_length)
    head_across_flats = float(head_across_flats)
    head_chamfer = float(head_chamfer)
    radial_samples = int(radial_samples)
    axial_samples_per_pitch = int(axial_samples_per_pitch)
    if dimensions.gender != "external":
        raise ValueError("create_nurbs_threaded_hex_bolt_brep requires external thread dimensions")
    if thread_length <= 0:
        raise ValueError("thread_length must be positive")
    if head_length <= 0:
        raise ValueError("head_length must be positive")
    if head_across_flats <= dimensions.major_diameter:
        raise ValueError("head_across_flats must be larger than the thread major diameter")
    if head_chamfer < 0:
        raise ValueError("head_chamfer must be zero or positive")
    if radial_samples < 12:
        raise ValueError("radial_samples must be at least 12")
    if axial_samples_per_pitch < 8:
        raise ValueError("axial_samples_per_pitch must be at least 8")

    z0 = float(z_min)
    if head_chamfer * 2.0 >= head_length:
        head_chamfer = 0.0
    end_across_flats = head_across_flats - 2.0 * head_chamfer
    head_z0 = z0 - head_length
    head_z1 = z0
    if head_chamfer <= 0 or end_across_flats <= dimensions.major_diameter:
        head_ring_specs = [(head_across_flats, head_z0), (head_across_flats, head_z1)]
    else:
        head_ring_specs = [
            (end_across_flats, head_z0),
            (head_across_flats, head_z0 + head_chamfer),
            (head_across_flats, head_z1 - head_chamfer),
            (end_across_flats, head_z1),
        ]

    turns = thread_length / dimensions.pitch
    z_segments = max(1, int(math.ceil(turns * axial_samples_per_pitch)))
    brep_name = name or "%s_%s_threaded_hex_bolt_nurbs" % (dimensions.designation, dimensions.thread_class)

    head_rings = [_hex_ring_points(ring_across_flats, z, origin) for ring_across_flats, z in head_ring_specs]
    pieces = []
    tolerance = sc.doc.ModelAbsoluteTolerance
    for ring_index in range(len(head_rings) - 1):
        lower = head_rings[ring_index]
        upper = head_rings[ring_index + 1]
        for i in range(6):
            ni = (i + 1) % 6
            face = Rhino.Geometry.Brep.CreateFromCornerPoints(lower[i], lower[ni], upper[ni], upper[i], tolerance)
            if face is None:
                raise RuntimeError("Could not build head side face for %s." % brep_name)
            pieces.append(face)

    shaft_curves = []
    for j in range(z_segments + 1):
        local_z = thread_length * float(j) / float(z_segments)
        actual_z = z0 + local_z
        shaft_curves.append(_thread_ring_curve(dimensions, actual_z, radial_samples, hand, origin))
    pieces.append(_loft_open_brep_from_closed_curves(shaft_curves, "%s_thread" % brep_name))

    bottom_head_curve = _closed_nurbs_curve_from_points(head_rings[0])
    top_head_curve = _closed_nurbs_curve_from_points(head_rings[-1])
    for cap in _planar_breps_from_curve(bottom_head_curve, "%s_head_base" % brep_name, -1.0):
        pieces.append(cap)

    for cap in _planar_breps_from_curve(shaft_curves[-1].DuplicateCurve(), "%s_thread_end" % brep_name, 1.0):
        pieces.append(cap)

    pieces.append(_planar_annular_brep(top_head_curve, shaft_curves[0], "%s_shoulder" % brep_name, 1.0))
    return _outward_oriented_solid_brep(pieces, brep_name), brep_name


def create_nurbs_threaded_hex_bolt_breps(
    nominal,
    pitch,
    offset,
    thread_length,
    head_length,
    head_across_flats,
    radial_samples,
    axial_samples_per_pitch,
    hand,
    head_chamfer=1.0,
):
    external = thread_dimensions(nominal, pitch, offset, "external")
    brep, brep_name = create_nurbs_threaded_hex_bolt_brep(
        external,
        thread_length,
        head_length,
        head_across_flats,
        head_chamfer=head_chamfer,
        radial_samples=radial_samples,
        axial_samples_per_pitch=axial_samples_per_pitch,
        z_min=0.0,
        hand=hand,
        name="%s_%s_threaded_hex_bolt_nurbs" % (external.designation, external.thread_class),
    )
    return [(brep, brep_name)], brep_name


def create_nurbs_bolt_thread_breps(
    nominal,
    pitch,
    offset,
    thread_length,
    radial_samples,
    axial_samples_per_pitch,
    hand,
):
    external = thread_dimensions(nominal, pitch, offset, "external")
    brep, brep_name = create_nurbs_external_thread_brep(
        external,
        thread_length,
        radial_samples=radial_samples,
        axial_samples_per_pitch=axial_samples_per_pitch,
        z_min=0.0,
        hand=hand,
        name="%s_%s_nurbs_bolt_thread" % (external.designation, external.thread_class),
    )
    return [(brep, brep_name)], brep_name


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


def create_threaded_hex_bolt_meshes(
    nominal,
    pitch,
    offset,
    thread_length,
    head_length,
    head_across_flats,
    radial_segments,
    axial_segments_per_pitch,
    hand,
    head_chamfer=1.0,
):
    external = thread_dimensions(nominal, pitch, offset, "external")
    bolt = threaded_hex_bolt_mesh(
        external,
        thread_length,
        head_length,
        head_across_flats,
        head_chamfer=head_chamfer,
        radial_segments=radial_segments,
        axial_segments_per_pitch=axial_segments_per_pitch,
        z_min=0.0,
        hand=hand,
        name="%s_%s_threaded_hex_bolt" % (external.designation, external.thread_class),
    )
    return [mesh_data_to_rhino_mesh(bolt)], bolt, bolt.name


def create_hex_bolt_recess_cutter_meshes(
    nominal,
    pitch,
    offset,
    thread_length,
    head_length,
    head_across_flats,
    radial_segments,
    axial_segments_per_pitch,
    hand,
    head_chamfer=1.0,
    head_clearance=0.2,
    cutter_overrun=2.0,
):
    internal = thread_dimensions(nominal, pitch, offset, "internal")
    cutters = hex_bolt_recess_cutter_meshes(
        internal,
        thread_length,
        head_length,
        head_across_flats,
        head_chamfer=head_chamfer,
        head_clearance=head_clearance,
        cutter_overrun=cutter_overrun,
        radial_segments=radial_segments,
        axial_segments_per_pitch=axial_segments_per_pitch,
        z_min=0.0,
        hand=hand,
        name="%s_%s_hex_bolt_recess" % (internal.designation, internal.thread_class),
    )
    return [
        (mesh_data_to_rhino_mesh(cutters["head_cutter"]), cutters["head_cutter"]),
        (mesh_data_to_rhino_mesh(cutters["thread_cutter"]), cutters["thread_cutter"]),
    ]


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


def get_common_options(segment_label="mesh"):
    ensure_model_units_mm()
    nominal = get_real("Nominal diameter in mm", 20.0, 1.0)
    pitch = get_real("Pitch in mm", 3.5, 0.1)
    max_offset = max_external_thread_offset_for_prompt(nominal, pitch)
    offset = get_real(
        "Tolerance offset in mm: %s, max %.3f"
        % (", ".join(str(v) for v in DEFAULT_OFFSETS), max_offset),
        0.2,
        0.0,
    )
    if offset > max_offset:
        raise ValueError("Tolerance offset %.3f is too large for M%sx%s." % (offset, nominal, pitch))
    thread_dimensions(nominal, pitch, offset, "external")
    thread_dimensions(nominal, pitch, offset, "internal")
    hand = rs.GetString("Thread hand", "Right", ["Right", "Left"])
    if hand is None:
        raise KeyboardInterrupt()
    radial_segments = get_integer("Radial %s segments" % segment_label, 96, 12)
    axial_segments_per_pitch = get_integer("Axial %s segments per pitch" % segment_label, 48, 8)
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
    end_style = rs.GetString("External thread end style", "ThreadOnly", ["ThreadOnly", "HexBolt"])
    if end_style is None:
        raise KeyboardInterrupt()
    if end_style == "HexBolt":
        return create_bolt_from_options(
            nominal,
            pitch,
            offset,
            hand,
            radial_segments,
            axial_segments_per_pitch,
            length,
        )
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


def get_hex_nut_options(nominal, pitch):
    nut_length = get_real("Finished hex nut length in mm", max(nominal, pitch * 6.0), pitch)
    across_flats = get_real("Hex nut across-flats size in mm", max(nominal * 1.8, nominal + 8.0), nominal)
    default_outer_chamfer = round(min(pitch * 0.45, across_flats * 0.06, nut_length * 0.12), 3)
    outer_chamfer = get_real("Outer face chamfer in mm, 0 for none", default_outer_chamfer, 0.0)
    entry_chamfer = get_real("Thread opening lead-in in mm, 0 recommended", 0.0, 0.0)
    return nut_length, across_flats, outer_chamfer, entry_chamfer


def create_nurbs_hex_nut():
    nominal, pitch, offset, hand, radial_samples, axial_samples_per_pitch = get_common_options("NURBS sample")
    nut_length, across_flats, outer_chamfer, entry_chamfer = get_hex_nut_options(nominal, pitch)
    nut_breps, name = create_nurbs_threaded_hex_nut_breps(
        nominal,
        pitch,
        offset,
        nut_length,
        across_flats,
        radial_samples,
        axial_samples_per_pitch,
        hand,
        outer_chamfer=outer_chamfer,
        entry_chamfer=entry_chamfer,
    )
    ids = []
    for index, item in enumerate(nut_breps):
        brep, brep_name = item
        suffix = "" if len(nut_breps) == 1 else "_%d" % (index + 1)
        ids.append(
            add_rhino_brep_object(
                brep,
                brep_name + suffix,
                "%s::NURBS finished hex nuts" % LAYER_ROOT,
                _color(95, 170, 120),
            )
        )
    group_name = rs.AddGroup("PrintableThreads_hex_nut_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated finished NURBS hex nut Brep %s." % name)
    return ids


def create_mesh_hex_nut():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    nut_length, across_flats, outer_chamfer, entry_chamfer = get_hex_nut_options(nominal, pitch)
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
    group_name = rs.AddGroup("PrintableThreads_mesh_hex_nut_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated finished mesh hex nut %s." % nut.name)
    return ids


def create_hex_nut():
    return create_nurbs_hex_nut()


def get_bolt_head_options(nominal, pitch):
    default_head_length = round(max(float(nominal) * 0.6, float(pitch) * 2.5), 3)
    head_length = get_real("Hex bolt head length in mm", default_head_length, 0.1)
    head_across_flats = get_real(
        "Hex bolt head across-flats size in mm",
        max(float(nominal) * 1.8, float(nominal) + 8.0),
        float(nominal) + 0.01,
    )
    default_head_chamfer = round(min(float(pitch) * 0.45, head_across_flats * 0.06, head_length * 0.12), 3)
    head_chamfer = get_real("Hex bolt head chamfer in mm, 0 for none", default_head_chamfer, 0.0)
    return head_length, head_across_flats, head_chamfer


def create_bolt_from_options(
    nominal,
    pitch,
    offset,
    hand,
    radial_segments,
    axial_segments_per_pitch,
    thread_length,
):
    head_length, head_across_flats, head_chamfer = get_bolt_head_options(nominal, pitch)
    bolt_meshes, bolt, name = create_threaded_hex_bolt_meshes(
        nominal,
        pitch,
        offset,
        thread_length,
        head_length,
        head_across_flats,
        radial_segments,
        axial_segments_per_pitch,
        hand,
        head_chamfer=head_chamfer,
    )
    ids = []
    for index, bolt_mesh in enumerate(bolt_meshes):
        suffix = "" if len(bolt_meshes) == 1 else "_%d" % (index + 1)
        ids.append(
            add_rhino_mesh_object(
                bolt_mesh,
                name + suffix,
                "%s::finished hex bolts" % LAYER_ROOT,
                _color(80, 140, 210),
            )
        )
    group_name = rs.AddGroup("PrintableThreads_hex_bolt_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated finished hex bolt mesh %s." % bolt.name)
    return ids


def create_nurbs_bolt_from_options(
    nominal,
    pitch,
    offset,
    hand,
    radial_samples,
    axial_samples_per_pitch,
    thread_length,
):
    head_length, head_across_flats, head_chamfer = get_bolt_head_options(nominal, pitch)
    bolt_breps, name = create_nurbs_threaded_hex_bolt_breps(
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
    ids = []
    for index, item in enumerate(bolt_breps):
        brep, brep_name = item
        suffix = "" if len(bolt_breps) == 1 else "_%d" % (index + 1)
        ids.append(
            add_rhino_brep_object(
                brep,
                brep_name + suffix,
                "%s::NURBS finished hex bolts" % LAYER_ROOT,
                _color(80, 140, 210),
            )
        )
    group_name = rs.AddGroup("PrintableThreads_nurbs_hex_bolt_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated finished NURBS hex bolt Brep %s." % name)
    return ids


def create_nurbs_bolt_thread_from_options(
    nominal,
    pitch,
    offset,
    hand,
    radial_samples,
    axial_samples_per_pitch,
    thread_length,
):
    thread_breps, name = create_nurbs_bolt_thread_breps(
        nominal,
        pitch,
        offset,
        thread_length,
        radial_samples,
        axial_samples_per_pitch,
        hand,
    )
    ids = []
    for index, item in enumerate(thread_breps):
        brep, brep_name = item
        suffix = "" if len(thread_breps) == 1 else "_%d" % (index + 1)
        ids.append(
            add_rhino_brep_object(
                brep,
                brep_name + suffix,
                "%s::NURBS bolt threads" % LAYER_ROOT,
                _color(80, 140, 210),
            )
        )
    group_name = rs.AddGroup("PrintableThreads_nurbs_bolt_thread_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated NURBS bolt thread Brep %s." % name)
    return ids


def create_bolt():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    thread_length = get_real("Thread length in mm", 18.0, pitch)
    return create_bolt_from_options(
        nominal,
        pitch,
        offset,
        hand,
        radial_segments,
        axial_segments_per_pitch,
        thread_length,
    )


def create_nurbs_bolt():
    nominal, pitch, offset, hand, radial_samples, axial_samples_per_pitch = get_common_options("NURBS sample")
    thread_length = get_real("Thread length in mm", 18.0, pitch)
    return create_nurbs_bolt_from_options(
        nominal,
        pitch,
        offset,
        hand,
        radial_samples,
        axial_samples_per_pitch,
        thread_length,
    )


def create_nurbs_bolt_thread():
    nominal, pitch, offset, hand, radial_samples, axial_samples_per_pitch = get_common_options("NURBS sample")
    thread_length = get_real("Thread length in mm", 18.0, pitch)
    return create_nurbs_bolt_thread_from_options(
        nominal,
        pitch,
        offset,
        hand,
        radial_samples,
        axial_samples_per_pitch,
        thread_length,
    )


def create_bolt_cutter():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    thread_length = get_real("Threaded hole depth in mm", 18.0, pitch)
    head_length, head_across_flats, head_chamfer = get_bolt_head_options(nominal, pitch)
    head_clearance = get_real("Hex head pocket clearance in mm", max(offset, 0.2), 0.0)
    cutter_overrun = get_real("Cutter overrun beyond open faces in mm", max(pitch, 1.0), 0.0)
    cutters = create_hex_bolt_recess_cutter_meshes(
        nominal,
        pitch,
        offset,
        thread_length,
        head_length,
        head_across_flats,
        radial_segments,
        axial_segments_per_pitch,
        hand,
        head_chamfer=head_chamfer,
        head_clearance=head_clearance,
        cutter_overrun=cutter_overrun,
    )
    ids = []
    for rhino_mesh, mesh_data in cutters:
        ids.append(
            add_rhino_mesh_object(
                rhino_mesh,
                mesh_data.name,
                "%s::boolean cutters" % LAYER_ROOT,
                _color(220, 80, 70),
            )
        )
    group_name = rs.AddGroup("PrintableThreads_hex_bolt_cutter_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated %d hex bolt recess cutter meshes." % len(ids))
    return ids


def create_nurbs_bolt_cutter():
    nominal, pitch, offset, hand, radial_samples, axial_samples_per_pitch = get_common_options("NURBS sample")
    thread_length = get_real("Threaded hole depth in mm", 18.0, pitch)
    head_length, head_across_flats, head_chamfer = get_bolt_head_options(nominal, pitch)
    head_clearance = get_real("Hex head pocket clearance in mm", max(offset, 0.2), 0.0)
    cutter_overrun = get_real("Cutter overrun beyond open faces in mm", max(pitch, 1.0), 0.0)
    cutters = create_nurbs_hex_bolt_recess_cutter_breps(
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
    ids = []
    for brep, name in cutters:
        ids.append(
            add_rhino_brep_object(
                brep,
                name,
                "%s::NURBS boolean cutters" % LAYER_ROOT,
                _color(210, 65, 95),
            )
        )
    group_name = rs.AddGroup("PrintableThreads_nurbs_hex_bolt_cutter_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated %d NURBS hex bolt recess cutter Brep(s)." % len(ids))
    return ids


def create_nurbs_bolt_thread_cutter():
    nominal, pitch, offset, hand, radial_samples, axial_samples_per_pitch = get_common_options("NURBS sample")
    thread_length = get_real("Threaded hole depth in mm", 18.0, pitch)
    cutter_overrun = get_real("Cutter overrun beyond open faces in mm", max(pitch, 1.0), 0.0)
    cutters, name = create_nurbs_bolt_thread_cutter_breps(
        nominal,
        pitch,
        offset,
        thread_length,
        radial_samples,
        axial_samples_per_pitch,
        hand,
        cutter_overrun=cutter_overrun,
    )
    ids = []
    for brep, brep_name in cutters:
        ids.append(
            add_rhino_brep_object(
                brep,
                brep_name,
                "%s::NURBS boolean cutters" % LAYER_ROOT,
                _color(210, 65, 95),
            )
        )
    group_name = rs.AddGroup("PrintableThreads_nurbs_bolt_thread_cutter_%s_x_%s_O_%s" % (nominal, pitch, offset))
    rs.AddObjectsToGroup(ids, group_name)
    print("Generated NURBS bolt thread cutter Brep %s." % name)
    return ids


def create_profiles_only():
    nominal, pitch, offset, hand, radial_segments, axial_segments_per_pitch = get_common_options()
    return add_profiles(nominal, pitch, offset, 0.0)


def create_selected_tool(geometry_type, tool_mode):
    if geometry_type == "NURBS":
        if tool_mode == "HexNut":
            return create_nurbs_hex_nut()
        if tool_mode == "Bolt":
            return create_nurbs_bolt()
        if tool_mode == "BoltThread":
            return create_nurbs_bolt_thread()
        if tool_mode == "MetricScrew":
            import metric_screw_common

            return metric_screw_common.create_nurbs_metric_screw(rhino_module=sys.modules[__name__])
        if tool_mode == "BoltCutter":
            return create_nurbs_bolt_cutter()
        if tool_mode == "BoltThreadCutter":
            return create_nurbs_bolt_thread_cutter()
        return create_profiles_only()

    if geometry_type == "Mesh":
        if tool_mode == "Pair":
            return create_pair()
        if tool_mode == "HexNut":
            return create_mesh_hex_nut()
        if tool_mode == "Bolt":
            return create_bolt()
        if tool_mode == "BoltCutter":
            return create_bolt_cutter()
        if tool_mode == "ExternalThread":
            return create_external()
        if tool_mode == "InternalCutter":
            return create_internal_cutter()
        return create_profiles_only()

    raise ValueError("geometry_type must be 'NURBS' or 'Mesh'")


def post_generation_hints(geometry_type, tool_mode):
    if geometry_type == "NURBS" and tool_mode == "BoltCutter":
        return [
            "Use BooleanDifference against a closed polysurface.",
            "If Rhino struggles with both cutters at once, subtract the hex-head pocket first, then the thread cutter.",
        ]
    if geometry_type == "NURBS" and tool_mode == "BoltThreadCutter":
        return ["Use BooleanDifference against a closed polysurface with the generated thread cutter."]
    if geometry_type == "Mesh" and tool_mode == "BoltCutter":
        return [
            "Use MeshBooleanDifference against a closed mesh body.",
            "If Rhino leaves plates, subtract the head cutter first, then the thread cutter.",
        ]
    if geometry_type == "Mesh" and tool_mode == "InternalCutter":
        return ["Use MeshBooleanDifference to subtract the red internal cutter from a closed mesh body."]
    if geometry_type == "Mesh" and tool_mode == "Pair":
        return ["Use MeshBooleanDifference to subtract the red internal cutter from the gray nut blank/body."]
    return []


def main():
    if Rhino is None:
        print("This script must be run inside Rhino with RunPythonScript.")
        return

    try:
        ensure_model_units_mm()
    except RuntimeError as exc:
        print(exc)
        return

    geometry_type = rs.GetString("Geometry type", "NURBS", GEOMETRY_OPTIONS)
    if geometry_type is None:
        return
    tool_options = NURBS_TOOL_OPTIONS if geometry_type == "NURBS" else MESH_TOOL_OPTIONS
    default_tool = "HexNut" if geometry_type == "NURBS" else "Bolt"
    mode = rs.GetString("%s printable thread tool" % geometry_type, default_tool, tool_options)
    if mode is None:
        return

    try:
        created = create_selected_tool(geometry_type, mode)
    except KeyboardInterrupt:
        print("Printable thread creation cancelled.")
        return
    except ValueError as exc:
        print("Printable thread creation failed: %s" % exc)
        return
    except RuntimeError as exc:
        print("Printable thread creation failed: %s" % exc)
        return

    sc.doc.Views.Redraw()
    print("Created %d PrintableThreads object(s)." % len(created))
    for hint in post_generation_hints(geometry_type, mode):
        print(hint)


if __name__ == "__main__":
    main()
