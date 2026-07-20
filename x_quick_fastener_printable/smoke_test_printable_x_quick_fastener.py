from __future__ import print_function

import os
import sys
import tempfile


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(THIS_DIR, os.pardir))
for path in (THIS_DIR, REPO_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

import Rhino
import scriptcontext as sc

from printable_x_quick_fastener_nurbs import (
    create_printable_x_fastener_cutter,
    create_printable_x_fastener_plug,
    create_printable_x_fastener_receiver,
    create_printable_x_fastener_set,
    default_spec,
    derived_dimensions,
    part_names,
    sixty_degree_spec,
)
import generate_printable_x_quick_fastener


STATUS_PATH = os.path.join(tempfile.gettempdir(), "printable_x_quick_fastener_smoke_status.txt")


def _write_status(message):
    with open(STATUS_PATH, "w") as handle:
        handle.write(message)
        handle.write("\n")


def _new_headless_doc():
    doc = Rhino.RhinoDoc.CreateHeadless(None)
    if doc is None:
        raise RuntimeError("Could not create headless Rhino document.")
    sc.doc = doc
    if doc.ModelUnitSystem != Rhino.UnitSystem.Millimeters:
        doc.ModelUnitSystem = Rhino.UnitSystem.Millimeters
    return doc


def _assert_solid_brep(brep, name):
    if brep is None:
        raise RuntimeError("%s is None" % name)
    if not brep.IsValid:
        raise RuntimeError("%s is not valid" % name)
    if not brep.IsSolid:
        raise RuntimeError("%s is not a closed Brep" % name)
    volume = abs(brep.GetVolume())
    if volume <= 0.0:
        raise RuntimeError("%s has zero volume" % name)
    return volume


def _doc_object_names(doc):
    names = []
    for rhino_object in doc.Objects:
        name = rhino_object.Attributes.Name
        if name:
            names.append(name)
    return names


def smoke_geometry_generation():
    _new_headless_doc()
    spec = default_spec()
    expected_names = part_names()

    cutter, cutter_name = create_printable_x_fastener_cutter(spec)
    if cutter_name != expected_names["cutter"]:
        raise RuntimeError("Unexpected cutter name: %s" % cutter_name)
    _assert_solid_brep(cutter, cutter_name)

    receiver, receiver_name = create_printable_x_fastener_receiver(spec, cutter)
    if receiver_name != expected_names["receiver"]:
        raise RuntimeError("Unexpected receiver name: %s" % receiver_name)
    _assert_solid_brep(receiver, receiver_name)

    plug, plug_name = create_printable_x_fastener_plug(spec)
    if plug_name != expected_names["plug"]:
        raise RuntimeError("Unexpected plug name: %s" % plug_name)
    _assert_solid_brep(plug, plug_name)

    parts = create_printable_x_fastener_set(spec)
    if len(parts) != 3:
        raise RuntimeError("Expected 3 generated parts, got %d" % len(parts))
    for key, name, brep in parts:
        if name != expected_names[key]:
            raise RuntimeError("Unexpected set name for %s: %s" % (key, name))
        _assert_solid_brep(brep, name)


def smoke_entrypoint_objects():
    doc = _new_headless_doc()
    generate_printable_x_quick_fastener.main()
    names = sorted(_doc_object_names(doc))
    expected = sorted(part_names().values())
    if names != expected:
        raise RuntimeError("Expected entrypoint objects %s, got %s" % (expected, names))


def smoke_sixty_degree_generation():
    _new_headless_doc()
    spec = sixty_degree_spec()
    derived = derived_dimensions(spec)
    if abs(derived["support_angle_from_vertical_degrees"] - 60.0) > 0.001:
        raise RuntimeError("60-degree spec produced %.3f degrees from vertical" % derived["support_angle_from_vertical_degrees"])
    parts = create_printable_x_fastener_set(spec)
    if len(parts) != 3:
        raise RuntimeError("Expected 3 generated 60-degree parts, got %d" % len(parts))
    for key, name, brep in parts:
        _assert_solid_brep(brep, name)


def smoke_sixty_degree_entrypoint_objects():
    import generate_printable_x_quick_fastener_60deg

    doc = _new_headless_doc()
    generate_printable_x_quick_fastener_60deg.main()
    names = sorted(_doc_object_names(doc))
    expected = sorted(generate_printable_x_quick_fastener_60deg.PART_NAMES.values())
    if names != expected:
        raise RuntimeError("Expected 60-degree entrypoint objects %s, got %s" % (expected, names))


def main():
    try:
        _write_status("SMOKE_START printable_x_quick_fastener")
        smoke_geometry_generation()
        smoke_entrypoint_objects()
        smoke_sixty_degree_generation()
        smoke_sixty_degree_entrypoint_objects()
    except Exception as exc:
        _write_status("SMOKE_FAIL %s" % exc)
        raise
    message = "SMOKE_OK printable_x_quick_fastener parts=3 variants=45deg,60deg"
    _write_status(message)
    print(message)


if __name__ == "__main__":
    main()
