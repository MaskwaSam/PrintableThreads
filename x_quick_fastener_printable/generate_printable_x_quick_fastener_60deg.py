from __future__ import print_function

import os
import sys


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

try:
    import Rhino
    import rhinoscriptsyntax as rs
    import scriptcontext as sc
    import System
except ImportError:
    Rhino = None
    rs = None
    sc = None
    System = None

from printable_x_quick_fastener_nurbs import (
    create_printable_x_fastener_set,
    sixty_degree_spec,
)


LAYER_ROOT = "PrintableXQuickFastener60Deg"
PART_LAYERS = {
    "plug": "%s::plug" % LAYER_ROOT,
    "receiver": "%s::receiver" % LAYER_ROOT,
    "cutter": "%s::cutters" % LAYER_ROOT,
}
PART_NAMES = {
    "plug": "printable_x_quick_fastener_60deg_plug",
    "receiver": "printable_x_quick_fastener_60deg_receiver",
    "cutter": "printable_x_quick_fastener_60deg_receiver_cutter",
}


def _color(r, g, b):
    return System.Drawing.Color.FromArgb(int(r), int(g), int(b))


PART_COLORS = {
    "plug": (45, 115, 205),
    "receiver": (80, 160, 105),
    "cutter": (205, 70, 60),
}


def _active_doc():
    if Rhino is None or sc is None:
        return None
    doc = getattr(sc, "doc", None)
    if doc is None:
        doc = Rhino.RhinoDoc.ActiveDoc
        if doc is not None:
            sc.doc = doc
    return doc


def ensure_model_units_mm():
    doc = _active_doc()
    if doc is None:
        raise RuntimeError("Printable X quick fastener 60deg needs an active Rhino document.")
    if doc.ModelUnitSystem != Rhino.UnitSystem.Millimeters:
        raise RuntimeError("Printable X quick fastener 60deg expects millimeter model units. Current Rhino units are %s." % doc.ModelUnitSystem)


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


def add_brep_object(brep, name, layer_name, color=None):
    layer_index = ensure_layer(layer_name, color)
    object_id = sc.doc.Objects.AddBrep(brep)
    rhino_object = sc.doc.Objects.FindId(object_id)
    attributes = rhino_object.Attributes
    attributes.Name = name
    attributes.LayerIndex = layer_index
    if color is not None:
        attributes.ColorSource = Rhino.DocObjects.ObjectColorSource.ColorFromObject
        attributes.ObjectColor = color
    sc.doc.Objects.ModifyAttributes(object_id, attributes, True)
    return object_id


def _translated_copy(brep, dx):
    copy = brep.DuplicateBrep()
    transform = Rhino.Geometry.Transform.Translation(float(dx), 0.0, 0.0)
    copy.Transform(transform)
    return copy


def main():
    if Rhino is None:
        print("This script must be run inside Rhino with RunPythonScript.")
        return
    ensure_model_units_mm()
    spec = sixty_degree_spec()
    offsets = {
        "plug": -spec.layout_spacing,
        "receiver": 0.0,
        "cutter": spec.layout_spacing,
    }
    object_ids = []
    for key, base_name, brep in create_printable_x_fastener_set(spec):
        color = _color(*PART_COLORS[key])
        object_ids.append(
            add_brep_object(
                _translated_copy(brep, offsets[key]),
                PART_NAMES[key],
                PART_LAYERS[key],
                color,
            )
        )

    group_name = rs.AddGroup("PrintableXQuickFastener_60deg_overhang_quarter_turn")
    rs.AddObjectsToGroup(object_ids, group_name)
    sc.doc.Views.Redraw()
    print("Created printable X quick fastener 60-degree-overhang plug, receiver, and cutter NURBS Breps.")
    print("Plug is left, receiver is centered, cutter is right.")


if __name__ == "__main__":
    main()
