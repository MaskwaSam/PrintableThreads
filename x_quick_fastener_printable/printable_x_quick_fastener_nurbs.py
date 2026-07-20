from __future__ import print_function

import math


try:
    import Rhino
    import scriptcontext as sc
    import System
except ImportError:
    Rhino = None
    sc = None
    System = None


PART_NAMES = {
    "plug": "printable_x_quick_fastener_plug",
    "receiver": "printable_x_quick_fastener_receiver",
    "cutter": "printable_x_quick_fastener_receiver_cutter",
}

MAX_SELF_SUPPORT_ANGLE_FROM_VERTICAL_DEGREES = 60.0


class PrintableXFastenerSpec(object):
    """Dimension set for a printable 4-prong quarter-turn X fastener."""

    def __init__(
        self,
        receiver_outer_diameter=54.0,
        receiver_height=14.0,
        plug_collar_diameter=46.0,
        plug_collar_thickness=5.0,
        stem_diameter=20.0,
        prong_width=7.5,
        prong_radial_extension=11.0,
        prong_thickness=1.6,
        clearance=0.45,
        lock_angle_degrees=45.0,
        insert_angle_degrees=45.0,
        prong_count=4,
        prong_overlap=0.6,
        cutter_overrun=0.6,
        layout_spacing=72.0,
        max_self_support_angle_degrees=45.0,
    ):
        self.receiver_outer_diameter = float(receiver_outer_diameter)
        self.receiver_height = float(receiver_height)
        self.plug_collar_diameter = float(plug_collar_diameter)
        self.plug_collar_thickness = float(plug_collar_thickness)
        self.stem_diameter = float(stem_diameter)
        self.prong_width = float(prong_width)
        self.prong_radial_extension = float(prong_radial_extension)
        self.prong_thickness = float(prong_thickness)
        self.clearance = float(clearance)
        self.lock_angle_degrees = float(lock_angle_degrees)
        self.insert_angle_degrees = float(insert_angle_degrees)
        self.prong_count = int(prong_count)
        self.prong_overlap = float(prong_overlap)
        self.cutter_overrun = float(cutter_overrun)
        self.layout_spacing = float(layout_spacing)
        self.max_self_support_angle_degrees = float(max_self_support_angle_degrees)

    def validate(self):
        positive_fields = (
            "receiver_outer_diameter",
            "receiver_height",
            "plug_collar_diameter",
            "plug_collar_thickness",
            "stem_diameter",
            "prong_width",
            "prong_radial_extension",
            "prong_thickness",
            "lock_angle_degrees",
            "layout_spacing",
            "max_self_support_angle_degrees",
        )
        for field in positive_fields:
            if getattr(self, field) <= 0.0:
                raise ValueError("%s must be positive" % field)
        if self.prong_count != 4:
            raise ValueError("printable X quick fastener requires exactly 4 prongs")
        if abs(self.lock_angle_degrees - 45.0) > 0.0001:
            raise ValueError("printable X quick fastener uses a 45-degree lock travel")
        if self.clearance <= 0.0:
            raise ValueError("clearance must be positive for printable fit")
        if self.prong_overlap < 0.0:
            raise ValueError("prong_overlap must be zero or positive")
        if self.cutter_overrun < 0.0:
            raise ValueError("cutter_overrun must be zero or positive")
        if self.max_self_support_angle_degrees > MAX_SELF_SUPPORT_ANGLE_FROM_VERTICAL_DEGREES:
            raise ValueError(
                "max_self_support_angle_degrees is measured from vertical and must be %.1f or less"
                % MAX_SELF_SUPPORT_ANGLE_FROM_VERTICAL_DEGREES
            )

        derived = derived_dimensions(self)
        if derived["receiver_wall_thickness"] <= max(1.2, self.clearance * 2.0):
            raise ValueError("receiver_outer_diameter leaves too little outer wall")
        if derived["collar_radius"] < derived["prong_outer_radius"] + self.clearance:
            raise ValueError("plug_collar_diameter must cover the prong outer radius")
        if derived["slot_width"] <= self.prong_width:
            raise ValueError("slot width must include clearance")
        if derived["slot_half_angle_degrees"] <= 0.0:
            raise ValueError("slot dimensions are invalid")
        if derived["plug_prong_bottom_outer_z"] <= 0.0:
            raise ValueError("sloped plug prong would fall below the receiver bottom plane")
        if derived["track_roof_outer_z"] <= derived["plug_prong_top_outer_z"] + self.clearance:
            raise ValueError("lock track roof does not clear the sloped plug prong")
        if derived["max_support_overhang_degrees"] > self.max_self_support_angle_degrees + 0.0001:
            raise ValueError("derived support face exceeds printability angle limit")
        return self


def default_spec():
    return PrintableXFastenerSpec().validate()


def sixty_degree_spec():
    return PrintableXFastenerSpec(max_self_support_angle_degrees=60.0).validate()


def validate_spec(spec):
    if spec is None:
        spec = default_spec()
    return spec.validate()


def derived_dimensions(spec=None):
    spec = spec or PrintableXFastenerSpec()
    stem_radius = spec.stem_diameter / 2.0
    bore_radius = stem_radius + spec.clearance
    receiver_radius = spec.receiver_outer_diameter / 2.0
    collar_radius = spec.plug_collar_diameter / 2.0
    prong_inner_radius = max(0.0, stem_radius - spec.prong_overlap)
    prong_outer_radius = stem_radius + spec.prong_radial_extension
    slot_inner_radius = max(0.0, prong_inner_radius - spec.clearance)
    slot_outer_radius = prong_outer_radius + spec.clearance
    slot_width = spec.prong_width + 2.0 * spec.clearance
    slot_half_angle_degrees = math.degrees(
        math.asin(min(0.95, (slot_width / 2.0) / max(slot_outer_radius, 0.001)))
    )

    max_angle = math.radians(spec.max_self_support_angle_degrees)
    roof_vertical_per_horizontal = 1.0 / max(math.tan(max_angle), 0.001)
    track_inner_radius = bore_radius
    track_outer_radius = slot_outer_radius
    track_radial_run = track_outer_radius - track_inner_radius
    track_roof_inner_z = spec.receiver_height + 0.05
    track_roof_outer_z = track_roof_inner_z - track_radial_run * roof_vertical_per_horizontal

    plug_prong_top_inner_z = spec.receiver_height - spec.clearance
    plug_prong_top_outer_z = plug_prong_top_inner_z - (
        prong_outer_radius - stem_radius
    ) * roof_vertical_per_horizontal
    plug_prong_bottom_outer_z = plug_prong_top_outer_z - spec.prong_thickness

    support_overhang_degrees = math.degrees(
        math.atan(track_radial_run / max(track_roof_inner_z - track_roof_outer_z, 0.001))
    )
    support_angle_from_bed_degrees = 90.0 - support_overhang_degrees

    return {
        "receiver_radius": receiver_radius,
        "receiver_wall_thickness": receiver_radius - slot_outer_radius,
        "collar_radius": collar_radius,
        "stem_radius": stem_radius,
        "bore_radius": bore_radius,
        "prong_inner_radius": prong_inner_radius,
        "prong_outer_radius": prong_outer_radius,
        "slot_inner_radius": slot_inner_radius,
        "slot_outer_radius": slot_outer_radius,
        "slot_width": slot_width,
        "slot_half_angle_degrees": slot_half_angle_degrees,
        "track_inner_radius": track_inner_radius,
        "track_outer_radius": track_outer_radius,
        "track_radial_run": track_radial_run,
        "track_roof_inner_z": track_roof_inner_z,
        "track_roof_outer_z": track_roof_outer_z,
        "plug_prong_top_inner_z": plug_prong_top_inner_z,
        "plug_prong_top_outer_z": plug_prong_top_outer_z,
        "plug_prong_bottom_inner_z": plug_prong_top_inner_z - spec.prong_thickness,
        "plug_prong_bottom_outer_z": plug_prong_bottom_outer_z,
        "roof_vertical_per_horizontal": roof_vertical_per_horizontal,
        "max_support_overhang_degrees": support_overhang_degrees,
        "support_angle_from_vertical_degrees": support_overhang_degrees,
        "support_angle_from_bed_degrees": support_angle_from_bed_degrees,
        "cutter_z_min": -spec.cutter_overrun,
        "cutter_z_max": spec.receiver_height + spec.cutter_overrun,
        "plug_top_z": spec.receiver_height + spec.plug_collar_thickness,
    }


def part_names():
    return dict(PART_NAMES)


def _require_rhino():
    if Rhino is None or sc is None or System is None:
        raise RuntimeError("Printable X quick fastener generation must be run inside Rhino.")
    doc = getattr(sc, "doc", None)
    if doc is None:
        doc = Rhino.RhinoDoc.ActiveDoc
        if doc is not None:
            sc.doc = doc
    if doc is None:
        raise RuntimeError("Printable X quick fastener needs an active Rhino document.")
    return doc


def _dotnet_list(item_type, values):
    result = System.Collections.Generic.List[item_type]()
    for value in values:
        result.Add(value)
    return result


def _translate_brep(brep, dx=0.0, dy=0.0, dz=0.0):
    transform = Rhino.Geometry.Transform.Translation(float(dx), float(dy), float(dz))
    brep.Transform(transform)
    return brep


def _validate_outward_solid_brep(brep, name):
    if brep is None:
        raise RuntimeError("%s was not created." % name)
    if not brep.IsValid:
        raise RuntimeError("%s is not a valid Brep." % name)
    if not brep.IsSolid:
        raise RuntimeError("%s is not a closed solid Brep." % name)
    if brep.SolidOrientation == Rhino.Geometry.BrepSolidOrientation.Inward:
        brep.Flip()
    if brep.SolidOrientation != Rhino.Geometry.BrepSolidOrientation.Outward:
        raise RuntimeError("%s solid orientation is unknown." % name)
    return brep


def _best_solid_brep(candidates, name):
    best = None
    best_volume = -1.0
    diagnostics = []
    for index, candidate in enumerate(candidates or []):
        if candidate is None:
            diagnostics.append("%d:none" % index)
            continue
        volume = 0.0
        try:
            volume = abs(candidate.GetVolume())
        except Exception:
            pass
        diagnostics.append(
            "%d:valid=%s,solid=%s,volume=%.6g"
            % (index, candidate.IsValid, candidate.IsSolid, volume)
        )
        if candidate.IsValid and candidate.IsSolid and volume > best_volume:
            best = candidate
            best_volume = volume
    if best is not None:
        return _validate_outward_solid_brep(best, name)
    raise RuntimeError("Could not find a valid closed solid for %s. Candidates: %s" % (name, "; ".join(diagnostics)))


def _extrude_curve(curve, height, z_min, name):
    _require_rhino()
    extrusion = Rhino.Geometry.Extrusion.Create(curve, float(height), True)
    if extrusion is None:
        raise RuntimeError("Could not extrude %s." % name)
    brep = extrusion.ToBrep()
    _translate_brep(brep, dz=z_min)
    return _validate_outward_solid_brep(brep, name)


def _circle_brep(radius, height, z_min, name):
    curve = Rhino.Geometry.Circle(Rhino.Geometry.Plane.WorldXY, float(radius)).ToNurbsCurve()
    return _extrude_curve(curve, height, z_min, name)


def _closed_polyline_curve(points):
    polyline = Rhino.Geometry.Polyline()
    for x, y in points:
        polyline.Add(Rhino.Geometry.Point3d(float(x), float(y), 0.0))
    if points:
        polyline.Add(Rhino.Geometry.Point3d(float(points[0][0]), float(points[0][1]), 0.0))
    return polyline.ToNurbsCurve()


def _radial_bar_curve(angle_degrees, inner_radius, outer_radius, width):
    theta = math.radians(float(angle_degrees))
    ux, uy = math.cos(theta), math.sin(theta)
    vx, vy = -math.sin(theta), math.cos(theta)
    half_width = float(width) / 2.0
    inner_radius = float(inner_radius)
    outer_radius = float(outer_radius)
    points = [
        (inner_radius * ux - half_width * vx, inner_radius * uy - half_width * vy),
        (outer_radius * ux - half_width * vx, outer_radius * uy - half_width * vy),
        (outer_radius * ux + half_width * vx, outer_radius * uy + half_width * vy),
        (inner_radius * ux + half_width * vx, inner_radius * uy + half_width * vy),
    ]
    return _closed_polyline_curve(points)


def _boolean_union(breps, name):
    doc = _require_rhino()
    tolerance = doc.ModelAbsoluteTolerance
    active = [brep for brep in breps if brep is not None]
    if not active:
        raise RuntimeError("No Breps were supplied for %s." % name)
    if len(active) == 1:
        return _validate_outward_solid_brep(active[0], name)

    union = Rhino.Geometry.Brep.CreateBooleanUnion(
        _dotnet_list(Rhino.Geometry.Brep, active),
        tolerance,
    )
    if union is not None and len(union) == 1:
        return _validate_outward_solid_brep(union[0], name)
    if union is not None and len(union) > 1:
        joined = Rhino.Geometry.Brep.JoinBreps(_dotnet_list(Rhino.Geometry.Brep, union), tolerance)
        if joined is not None and len(joined) == 1:
            return _validate_outward_solid_brep(joined[0], name)

    current = active[0]
    for brep in active[1:]:
        pair_union = Rhino.Geometry.Brep.CreateBooleanUnion(
            _dotnet_list(Rhino.Geometry.Brep, [current, brep]),
            tolerance,
        )
        if pair_union is None or len(pair_union) == 0:
            raise RuntimeError("Could not boolean-union %s." % name)
        current = _best_solid_brep(pair_union, name)
    return _validate_outward_solid_brep(current, name)


def _boolean_difference(base, cutters, name):
    doc = _require_rhino()
    difference = Rhino.Geometry.Brep.CreateBooleanDifference(
        _dotnet_list(Rhino.Geometry.Brep, [base]),
        _dotnet_list(Rhino.Geometry.Brep, cutters),
        doc.ModelAbsoluteTolerance,
    )
    if difference is None or len(difference) == 0:
        raise RuntimeError("Could not boolean-difference %s." % name)
    return _best_solid_brep(difference, name)


def _mesh_brep(vertices, faces, name):
    _require_rhino()
    mesh = Rhino.Geometry.Mesh()
    for x, y, z in vertices:
        mesh.Vertices.Add(float(x), float(y), float(z))
    for face in faces:
        if len(face) == 3:
            mesh.Faces.AddFace(int(face[0]), int(face[1]), int(face[2]))
        elif len(face) == 4:
            mesh.Faces.AddFace(int(face[0]), int(face[1]), int(face[2]), int(face[3]))
        else:
            raise RuntimeError("Mesh face for %s must have 3 or 4 vertices." % name)
    mesh.Normals.ComputeNormals()
    mesh.Compact()
    brep = Rhino.Geometry.Brep.CreateFromMesh(mesh, True)
    return _validate_outward_solid_brep(brep, name)


def _prong_angles(spec):
    return [spec.insert_angle_degrees + 360.0 * float(index) / float(spec.prong_count) for index in range(spec.prong_count)]


def _polar_point(radius, angle_degrees, z):
    theta = math.radians(float(angle_degrees))
    return (
        float(radius) * math.cos(theta),
        float(radius) * math.sin(theta),
        float(z),
    )


def _sloped_track_brep(inner_radius, outer_radius, start_angle, end_angle, z_min, z_inner_top, z_outer_top, name):
    angle_span = float(end_angle) - float(start_angle)
    segment_count = max(8, int(math.ceil(abs(angle_span) / 4.0)))
    vertices = []
    for index in range(segment_count + 1):
        angle = float(start_angle) + angle_span * float(index) / float(segment_count)
        vertices.append(_polar_point(inner_radius, angle, z_min))
        vertices.append(_polar_point(outer_radius, angle, z_min))
        vertices.append(_polar_point(inner_radius, angle, z_inner_top))
        vertices.append(_polar_point(outer_radius, angle, z_outer_top))

    faces = []
    for index in range(segment_count):
        a = index * 4
        b = (index + 1) * 4
        faces.append((a, b, b + 1, a + 1))
        faces.append((a + 2, a + 3, b + 3, b + 2))
        faces.append((a, a + 2, b + 2, b))
        faces.append((a + 1, b + 1, b + 3, a + 3))
    last = segment_count * 4
    faces.append((0, 1, 3, 2))
    faces.append((last, last + 2, last + 3, last + 1))
    return _mesh_brep(vertices, faces, name)


def _sloped_radial_bar_brep(angle_degrees, inner_radius, outer_radius, width, top_inner_z, top_outer_z, thickness, name):
    theta = math.radians(float(angle_degrees))
    ux, uy = math.cos(theta), math.sin(theta)
    vx, vy = -math.sin(theta), math.cos(theta)
    half_width = float(width) / 2.0

    def point(radius, side, z):
        side_offset = half_width * float(side)
        return (
            float(radius) * ux + side_offset * vx,
            float(radius) * uy + side_offset * vy,
            float(z),
        )

    bottom_inner_z = float(top_inner_z) - float(thickness)
    bottom_outer_z = float(top_outer_z) - float(thickness)
    vertices = [
        point(inner_radius, -1.0, bottom_inner_z),
        point(outer_radius, -1.0, bottom_outer_z),
        point(outer_radius, 1.0, bottom_outer_z),
        point(inner_radius, 1.0, bottom_inner_z),
        point(inner_radius, -1.0, top_inner_z),
        point(outer_radius, -1.0, top_outer_z),
        point(outer_radius, 1.0, top_outer_z),
        point(inner_radius, 1.0, top_inner_z),
    ]
    faces = [
        (0, 1, 2, 3),
        (4, 7, 6, 5),
        (0, 4, 5, 1),
        (1, 5, 6, 2),
        (2, 6, 7, 3),
        (3, 7, 4, 0),
    ]
    return _mesh_brep(vertices, faces, name)


def _create_cutter_pieces(spec, derived):
    pieces = [
        _circle_brep(
            derived["bore_radius"],
            derived["cutter_z_max"] - derived["cutter_z_min"],
            derived["cutter_z_min"],
            "printable_x_quick_fastener_central_bore_cutter",
        )
    ]

    for index, angle in enumerate(_prong_angles(spec)):
        pieces.append(
            _extrude_curve(
                _radial_bar_curve(
                    angle,
                    derived["slot_inner_radius"],
                    derived["slot_outer_radius"],
                    derived["slot_width"],
                ),
                derived["cutter_z_max"] - derived["cutter_z_min"],
                derived["cutter_z_min"],
                "printable_x_quick_fastener_insert_slot_cutter_%d" % (index + 1),
            )
        )

    for index, angle in enumerate(_prong_angles(spec)):
        start_angle = angle - derived["slot_half_angle_degrees"]
        end_angle = angle + spec.lock_angle_degrees + derived["slot_half_angle_degrees"]
        pieces.append(
            _sloped_track_brep(
                derived["track_inner_radius"],
                derived["track_outer_radius"],
                start_angle,
                end_angle,
                derived["cutter_z_min"],
                derived["track_roof_inner_z"],
                derived["track_roof_outer_z"],
                "printable_x_quick_fastener_sloped_lock_track_cutter_%d" % (index + 1),
            )
        )
    return pieces


def create_printable_x_fastener_cutter(spec=None):
    spec = validate_spec(spec)
    derived = derived_dimensions(spec)
    cutter = _boolean_union(_create_cutter_pieces(spec, derived), PART_NAMES["cutter"])
    return cutter, PART_NAMES["cutter"]


def create_printable_x_fastener_receiver(spec=None, cutter=None):
    spec = validate_spec(spec)
    derived = derived_dimensions(spec)
    blank = _circle_brep(
        derived["receiver_radius"],
        spec.receiver_height,
        0.0,
        "printable_x_quick_fastener_receiver_blank",
    )
    if cutter is None:
        cutter, cutter_name = create_printable_x_fastener_cutter(spec)
    else:
        cutter = cutter.DuplicateBrep()
    receiver = _boolean_difference(blank, [cutter], PART_NAMES["receiver"])
    return receiver, PART_NAMES["receiver"]


def create_printable_x_fastener_plug(spec=None):
    spec = validate_spec(spec)
    derived = derived_dimensions(spec)
    pieces = [
        _circle_brep(
            derived["stem_radius"],
            spec.receiver_height + 0.08,
            0.0,
            "printable_x_quick_fastener_plug_stem",
        ),
        _circle_brep(
            derived["collar_radius"],
            spec.plug_collar_thickness,
            spec.receiver_height - 0.04,
            "printable_x_quick_fastener_plug_collar",
        ),
    ]
    for index, angle in enumerate(_prong_angles(spec)):
        pieces.append(
            _sloped_radial_bar_brep(
                angle,
                derived["prong_inner_radius"],
                derived["prong_outer_radius"],
                spec.prong_width,
                derived["plug_prong_top_inner_z"],
                derived["plug_prong_top_outer_z"],
                spec.prong_thickness,
                "printable_x_quick_fastener_sloped_plug_prong_%d" % (index + 1),
            )
        )
    plug = _boolean_union(pieces, PART_NAMES["plug"])
    return plug, PART_NAMES["plug"]


def create_printable_x_fastener_set(spec=None):
    spec = validate_spec(spec)
    cutter, cutter_name = create_printable_x_fastener_cutter(spec)
    receiver, receiver_name = create_printable_x_fastener_receiver(spec, cutter)
    plug, plug_name = create_printable_x_fastener_plug(spec)
    return [
        ("plug", plug_name, plug),
        ("receiver", receiver_name, receiver),
        ("cutter", cutter_name, cutter),
    ]
