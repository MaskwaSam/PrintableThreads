# Printable X Quick Fastener

This folder contains a separate support-free Rhino NURBS generator for a medium 4-pronged X quick fastener. It does not replace the original `x_quick_fastener/` version.

Run from Rhino with millimeter units:

```text
-_RunPythonScript <repo>/x_quick_fastener_printable/generate_printable_x_quick_fastener.py
```

The script creates:

- `printable_x_quick_fastener_plug`: blue 4-pronged X plug.
- `printable_x_quick_fastener_receiver`: green printable receiver.
- `printable_x_quick_fastener_receiver_cutter`: red cutter for subtracting the same printable receiver cavity from another body.

For printers/materials that can handle 60-degree overhangs from vertical, run:

```text
-_RunPythonScript <repo>/x_quick_fastener_printable/generate_printable_x_quick_fastener_60deg.py
```

That script creates separately named 60-degree parts on `PrintableXQuickFastener60Deg::*` layers.

## Default Geometry

- Receiver: 54 mm outer diameter, 14 mm height.
- Plug collar: 46 mm diameter, 5 mm thick.
- Stem: 20 mm diameter.
- Four X prongs: 7.5 mm wide, 11 mm radial extension.
- Clearance: 0.45 mm.
- Lock travel: 45 degrees.
- Track and prong retaining faces: 45-degree self-supporting radial ramps.

The receiver uses open insertion slots and bottom-open sloped dovetail lock tracks instead of flat horizontal under-lip pockets. The plug prongs are matching sloped wedges so the plug can be printed collar-down with no 90-degree prong overhangs.

## Angle Convention

The generator uses slicer-style overhang angles measured from vertical: 0 degrees is vertical and 90 degrees is horizontal. The default ramp is 45 degrees from vertical, which is also 45 degrees up from the print bed.

A 60-degree value from vertical is a shallower 30-degree ramp from the bed. It is available through `generate_printable_x_quick_fastener_60deg.py`, but it is less conservative than the default support-free script. A true 60-degree ramp up from the bed would require more vertical height than the default 14 mm receiver has across the 11 mm radial lock track.
