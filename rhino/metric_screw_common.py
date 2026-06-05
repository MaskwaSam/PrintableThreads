from __future__ import print_function

import math


METRIC_SCREW_SPECS = [
    ("M1.6", 1.6, 0.35, 3.2, 1.1),
    ("M2", 2.0, 0.4, 4.0, 1.4),
    ("M2.5", 2.5, 0.45, 5.0, 1.7),
    ("M3", 3.0, 0.5, 5.5, 2.0),
    ("M3.5", 3.5, 0.6, 6.0, 2.4),
    ("M4", 4.0, 0.7, 7.0, 2.8),
    ("M5", 5.0, 0.8, 8.0, 3.5),
    ("M6", 6.0, 1.0, 10.0, 4.0),
    ("M8", 8.0, 1.25, 13.0, 5.3),
    ("M10", 10.0, 1.5, 17.0, 6.4),
    ("M12", 12.0, 1.75, 19.0, 7.5),
    ("M14", 14.0, 2.0, 22.0, 8.8),
    ("M16", 16.0, 2.0, 24.0, 10.0),
    ("M20", 20.0, 2.5, 30.0, 12.5),
]
METRIC_SCREW_BY_NAME = dict((item[0], item) for item in METRIC_SCREW_SPECS)
METRIC_SIZE_OPTIONS = [item[0] for item in METRIC_SCREW_SPECS]
SCREW_STYLE_OPTIONS = ["HexHead", "ThreadOnly"]


def _clean_size_name(size_name):
    text = str(size_name).strip().upper().replace(" ", "")
    if not text.startswith("M"):
        text = "M%s" % text
    return text


def metric_screw_spec(size_name):
    key = _clean_size_name(size_name)
    if key not in METRIC_SCREW_BY_NAME:
        raise ValueError("Unsupported metric screw size %s." % size_name)
    name, nominal, pitch, head_across_flats, head_length = METRIC_SCREW_BY_NAME[key]
    return {
        "name": name,
        "nominal": nominal,
        "pitch": pitch,
        "head_across_flats": head_across_flats,
        "head_length": head_length,
    }


def default_thread_length(nominal):
    return round(max(float(nominal) * 4.0, float(nominal) + 4.0), 3)


def default_radial_samples(nominal):
    nominal = float(nominal)
    floor = 48 if nominal <= 3.0 else 36
    samples = max(floor, min(128, int(math.ceil(nominal * 18.0))))
    return samples + (samples % 2)


def default_axial_samples_per_pitch(nominal):
    return 12 if float(nominal) <= 3.0 else 10


def default_head_chamfer(pitch, head_across_flats, head_length):
    return round(min(float(pitch) * 0.45, float(head_across_flats) * 0.06, float(head_length) * 0.12), 3)


def max_external_thread_offset_for_prompt(nominal_diameter, pitch):
    h = (float(pitch) / 2.0) / math.tan(math.radians(30.0))
    pitch_diameter = float(nominal_diameter) - 2.0 * (3.0 * h / 8.0)
    minor_diameter = float(nominal_diameter) - 2.0 * (5.0 * h / 8.0)
    return min(float(nominal_diameter), pitch_diameter, minor_diameter) - 0.001


def normalize_style(style):
    text = str(style).strip()
    for option in SCREW_STYLE_OPTIONS:
        if text.lower() == option.lower():
            return option
    raise ValueError("Screw style must be HexHead or ThreadOnly.")


def get_nurbs_metric_screw_options(rhino_module):
    rhino_module.ensure_model_units_mm()
    size_name = rhino_module.rs.GetString("Metric screw size", "M3", METRIC_SIZE_OPTIONS)
    if size_name is None:
        raise KeyboardInterrupt()
    spec = metric_screw_spec(size_name)

    style = rhino_module.rs.GetString("NURBS metric screw style", "HexHead", SCREW_STYLE_OPTIONS)
    if style is None:
        raise KeyboardInterrupt()
    style = normalize_style(style)

    max_offset = max_external_thread_offset_for_prompt(spec["nominal"], spec["pitch"])
    offset = rhino_module.get_real(
        "Tolerance offset in mm, 0 for nominal M size, max %.3f" % max_offset,
        0.0,
        0.0,
    )
    if offset > max_offset:
        raise ValueError("Tolerance offset %.3f is too large for %s." % (offset, spec["name"]))
    hand = rhino_module.rs.GetString("Thread hand", "Right", ["Right", "Left"])
    if hand is None:
        raise KeyboardInterrupt()
    thread_length = rhino_module.get_real("Thread length in mm", default_thread_length(spec["nominal"]), spec["pitch"])
    radial_samples = rhino_module.get_integer(
        "Radial NURBS samples",
        default_radial_samples(spec["nominal"]),
        12,
    )
    axial_samples_per_pitch = rhino_module.get_integer(
        "Axial NURBS samples per pitch",
        default_axial_samples_per_pitch(spec["nominal"]),
        8,
    )

    head_length = None
    head_across_flats = None
    head_chamfer = None
    if style == "HexHead":
        head_length = rhino_module.get_real("Hex head length in mm", spec["head_length"], 0.1)
        head_across_flats = rhino_module.get_real(
            "Hex head across-flats size in mm",
            spec["head_across_flats"],
            spec["nominal"] + 0.01,
        )
        head_chamfer = rhino_module.get_real(
            "Hex head chamfer in mm, 0 for none",
            default_head_chamfer(spec["pitch"], head_across_flats, head_length),
            0.0,
        )

    return {
        "size_name": spec["name"],
        "style": style,
        "thread_length": thread_length,
        "offset": offset,
        "hand": hand.lower(),
        "radial_samples": radial_samples,
        "axial_samples_per_pitch": axial_samples_per_pitch,
        "head_length": head_length,
        "head_across_flats": head_across_flats,
        "head_chamfer": head_chamfer,
    }


def create_nurbs_metric_screw_from_values(
    rhino_module,
    size_name,
    style,
    thread_length,
    offset=0.0,
    hand="right",
    radial_samples=None,
    axial_samples_per_pitch=None,
    head_length=None,
    head_across_flats=None,
    head_chamfer=None,
):
    spec = metric_screw_spec(size_name)
    style = normalize_style(style)
    nominal = spec["nominal"]
    pitch = spec["pitch"]
    if radial_samples is None:
        radial_samples = default_radial_samples(nominal)
    if axial_samples_per_pitch is None:
        axial_samples_per_pitch = default_axial_samples_per_pitch(nominal)
    if offset > max_external_thread_offset_for_prompt(nominal, pitch):
        raise ValueError("Tolerance offset %.3f is too large for %s." % (offset, spec["name"]))

    if style == "HexHead":
        if head_length is None:
            head_length = spec["head_length"]
        if head_across_flats is None:
            head_across_flats = spec["head_across_flats"]
        if head_chamfer is None:
            head_chamfer = default_head_chamfer(pitch, head_across_flats, head_length)
        breps, name = rhino_module.create_nurbs_threaded_hex_bolt_breps(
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
        layer = "%s::NURBS metric screws" % rhino_module.LAYER_ROOT
        group_prefix = "PrintableThreads_nurbs_metric_screw"
    else:
        breps, name = rhino_module.create_nurbs_bolt_thread_breps(
            nominal,
            pitch,
            offset,
            thread_length,
            radial_samples,
            axial_samples_per_pitch,
            hand,
        )
        layer = "%s::NURBS metric screw threads" % rhino_module.LAYER_ROOT
        group_prefix = "PrintableThreads_nurbs_metric_thread"

    ids = []
    for index, item in enumerate(breps):
        brep, brep_name = item
        suffix = "" if len(breps) == 1 else "_%d" % (index + 1)
        ids.append(
            rhino_module.add_rhino_brep_object(
                brep,
                "%s_%s%s" % (spec["name"], brep_name, suffix),
                layer,
                rhino_module._color(80, 140, 210),
            )
        )
    group_name = rhino_module.rs.AddGroup("%s_%s_x_%s_O_%s" % (group_prefix, spec["name"], pitch, offset))
    rhino_module.rs.AddObjectsToGroup(ids, group_name)
    print("Generated %s NURBS metric screw %s." % (style, name))
    return ids


def create_nurbs_metric_screw(rhino_module):
    options = get_nurbs_metric_screw_options(rhino_module)
    return create_nurbs_metric_screw_from_values(rhino_module, **options)
