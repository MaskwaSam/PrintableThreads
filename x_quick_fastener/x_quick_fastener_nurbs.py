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
    "plug": "x_quick_fastener_plug",
    "receiver": "x_quick_fastener_receiver",
    "cutter": "x_quick_fastener_receiver_cutter",
}


class XFastenerSpec(object):
    """Dimension set for a medium 4-prong quarter-turn bayonet fastener."""

    def __init__(
        self,
        receiver_outer_diameter=50.0,
        receiver_height=12.0,
        plug_collar_diameter=44.0,
        plug_collar_thickness=5.0,
        stem_diameter=22.0,
        prong_width=7.0,
        prong_radial_extension=11.0,
        prong_thickness=3.0,
        clearance=0.35,
        receiver_lip_thickness=2.4,
        lock_pocket_height=3.8,
        lock_angle_degrees=45.0,
        insert_angle_degrees=45.0,
        prong_count=4,
        prong_overlap=0.6,
        cutter_overrun=0.5,
        layout_spacing=65.0,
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
        self.receiver_lip_thickness = float(receiver_lip_thickness)
        self.lock_pocket_height = float(lock_pocket_height)
        self.lock_angle_degrees = float(lock_angle_degrees)
        self.insert_angle_degrees = float(insert_angle_degrees)
        self.prong_count = int(prong_count)
        self.prong_overlap = float(prong_overlap)
        self.cutter_overrun = float(cutter_overrun)
        self.layout_spacing = float(layout_spacing)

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
            "receiver_lip_thickness",
            "lock_pocket_height",
            "layout_spacing",
        )
        for field in positive_fields:
            if getattr(self, field) <= 0.0:
                raise ValueError("%s must be positive" % field)
        if self.prong_count != 4:
            raise ValueError("x quick fastener requires exactly 4 prongs")
        if self.clearance < 0.0:
            raise ValueError("clearance must be zero or positive")
        if self.prong_overlap < 0.0:
            raise ValueError("prong_overlap must be zero or positive")
        if self.cutter_overrun < 0.0:
            raise ValueError("cutter_overrun must be zero or positive")
        if self.lock_angle_degrees <= 0.0 or self.lock_angle_degrees >= 90.0:
            raise ValueError("lock_angle_degrees must be greater than 0 and less than 90")
        if self.receiver_lip_thickness + self.lock_pocket_height >= self.receiver_height:
            raise ValueError("receiver lip and lock pocket must fit inside receiver height")
        if self.prong_thickness >= self.lock_pocket_height:
            raise ValueError("prong_thickness must be less than lock_pocket_height")

        derived = derived_dimensions(self)
        min_receiver_wall = max(1.2, self.clearance * 2.0)
        if derived["slot_outer_radius"] + min_receiver_wall >= derived["receiver_radius"]:
            raise ValueError("receiver_outer_diameter leaves too little wall outside the lock pocket")
        if derived["collar_radius"] < derived["prong_outer_radius"]:
            raise ValueError("plug_collar_diameter must cover the prong outer radius")
        return self


def default_spec():
    return XFastenerSpec().validate()


def validate_spec(spec):
    if spec is None:
        spec = default_spec()
    return spec.validate()


def derived_dimensions(spec=None):
    spec = spec or XFastenerSpec()
    stem_radius = spec.stem_diameter / 2.0
    receiver_radius = spec.receiver_outer_diameter / 2.0
    collar_radius = spec.plug_collar_diameter / 2.0
    prong_outer_radius = stem_radius + spec.prong_radial_extension
    slot_outer_radius = prong_outer_radius + spec.clearance
    slot_width = spec.prong_width + 2.0 * spec.clearance
    slot_inner_radius = max(0.0, stem_radius - spec.prong_overlap)
    pocket_inner_radius = max(0.0, stem_radius - spec.prong_overlap)
    pocket_outer_radius = slot_outer_radius
    pocket_z_max = spec.receiver_height - spec.receiver_lip_thickness + 0.08
    pocket_z_min = pocket_z_max - spec.lock_pocket_height
    prong_z_min = pocket_z_min + (spec.lock_pocket_height - spec.prong_thickness) / 2.0
    prong_z_max = prong_z_min + spec.prong_thickness
    slot_half_angle_degrees = math.degrees(
        math.asin(min(0.95, (slot_width / 2.0) / max(slot_outer_radius, 0.001)))
    )
    return {
        "receiver_radius": receiver_radius,
        "collar_radius": collar_radius,
        "stem_radius": stem_radius,
        "prong_inner_radius": max(0.0, stem_radius - spec.prong_overlap),
        "prong_outer_radius": prong_outer_radius,
        "slot_inner_radius": slot_inner_radius,
        "slot_outer_radius": slot_outer_radius,
        "slot_width": slot_width,
        "slot_half_angle_degrees": slot_half_angle_degrees,
        "pocket_inner_radius": pocket_inner_radius,
        "pocket_outer_radius": pocket_outer_radius,
        "pocket_z_min": pocket_z_min,
        "pocket_z_max": pocket_z_max,
        "prong_z_min": prong_z_min,
        "prong_z_max": prong_z_max,
        "cutter_z_min": -spec.cutter_overrun,
        "cutter_z_max": spec.receiver_height + spec.cutter_overrun,
        "plug_top_z": spec.receiver_height + spec.plug_collar_thickness,
    }


def part_names():
    return dict(PART_NAMES)


def _require_rhino():
    if Rhino is None or sc is None or System is None:
        raise RuntimeError("X quick fastener NURBS generation must be run inside Rhino.")
    doc = getattr(sc, "doc", None)
    if doc is None:
        doc = Rhino.RhinoDoc.ActiveDoc
        if doc is not None:
            sc.doc = doc
    if doc is None:
        raise RuntimeError("X quick fastener needs an active Rhino document.")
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


def _sector_curve(inner_radius, outer_radius, start_degrees, end_degrees, max_step_degrees=5.0):
    span = float(end_degrees) - float(start_degrees)
    segments = max(6, int(math.ceil(abs(span) / float(max_step_degrees))))
    points = []
    for i in range(segments + 1):
        theta = math.radians(float(start_degrees) + span * float(i) / float(segments))
        points.append((float(outer_radius) * math.cos(theta), float(outer_radius) * math.sin(theta)))
    for i in range(segments, -1, -1):
        theta = math.radians(float(start_degrees) + span * float(i) / float(segments))
        points.append((float(inner_radius) * math.cos(theta), float(inner_radius) * math.sin(theta)))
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


def _prong_angles(spec):
    return [spec.insert_angle_degrees + 360.0 * float(index) / float(spec.prong_count) for index in range(spec.prong_count)]


def _create_cutter_pieces(spec, derived):
    pieces = [
        _circle_brep(
            derived["stem_radius"] + spec.clearance,
            derived["cutter_z_max"] - derived["cutter_z_min"],
            derived["cutter_z_min"],
            "x_quick_fastener_central_bore_cutter",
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
                "x_quick_fastener_insert_slot_cutter_%d" % (index + 1),
            )
        )

    for index, angle in enumerate(_prong_angles(spec)):
        start_angle = angle - derived["slot_half_angle_degrees"]
        end_angle = angle + spec.lock_angle_degrees + derived["slot_half_angle_degrees"]
        pieces.append(
            _extrude_curve(
                _sector_curve(
                    derived["pocket_inner_radius"],
                    derived["pocket_outer_radius"],
                    start_angle,
                    end_angle,
                ),
                derived["pocket_z_max"] - derived["pocket_z_min"],
                derived["pocket_z_min"],
                "x_quick_fastener_lock_pocket_cutter_%d" % (index + 1),
            )
        )
    return pieces


def create_x_fastener_cutter(spec=None):
    spec = validate_spec(spec)
    derived = derived_dimensions(spec)
    cutter = _boolean_union(_create_cutter_pieces(spec, derived), PART_NAMES["cutter"])
    return cutter, PART_NAMES["cutter"]


def create_x_fastener_receiver(spec=None, cutter=None):
    spec = validate_spec(spec)
    derived = derived_dimensions(spec)
    blank = _circle_brep(
        derived["receiver_radius"],
        spec.receiver_height,
        0.0,
        "x_quick_fastener_receiver_blank",
    )
    if cutter is None:
        cutter, cutter_name = create_x_fastener_cutter(spec)
    else:
        cutter = cutter.DuplicateBrep()
    receiver = _boolean_difference(blank, [cutter], PART_NAMES["receiver"])
    return receiver, PART_NAMES["receiver"]


def create_x_fastener_plug(spec=None):
    spec = validate_spec(spec)
    derived = derived_dimensions(spec)
    pieces = [
        _circle_brep(
            derived["stem_radius"],
            spec.receiver_height + 0.08,
            0.0,
            "x_quick_fastener_plug_stem",
        ),
        _circle_brep(
            derived["collar_radius"],
            spec.plug_collar_thickness,
            spec.receiver_height - 0.04,
            "x_quick_fastener_plug_collar",
        ),
    ]
    for index, angle in enumerate(_prong_angles(spec)):
        pieces.append(
            _extrude_curve(
                _radial_bar_curve(
                    angle,
                    derived["prong_inner_radius"],
                    derived["prong_outer_radius"],
                    spec.prong_width,
                ),
                spec.prong_thickness,
                derived["prong_z_min"],
                "x_quick_fastener_plug_prong_%d" % (index + 1),
            )
        )
    plug = _boolean_union(pieces, PART_NAMES["plug"])
    return plug, PART_NAMES["plug"]


def create_x_fastener_set(spec=None):
    spec = validate_spec(spec)
    cutter, cutter_name = create_x_fastener_cutter(spec)
    receiver, receiver_name = create_x_fastener_receiver(spec, cutter)
    plug, plug_name = create_x_fastener_plug(spec)
    return [
        ("plug", plug_name, plug),
        ("receiver", receiver_name, receiver),
        ("cutter", cutter_name, cutter),
    ]
