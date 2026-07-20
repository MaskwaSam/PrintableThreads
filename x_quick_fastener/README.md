# X Quick Fastener

This folder contains a Rhino NURBS generator for a medium 4-pronged X quick fastener.

Run from Rhino with millimeter units:

```text
-_RunPythonScript <repo>/x_quick_fastener/generate_x_quick_fastener.py
```

The script creates:

- `x_quick_fastener_plug`: blue 4-pronged X plug.
- `x_quick_fastener_receiver`: green matching receiver.
- `x_quick_fastener_receiver_cutter`: red cutter for subtracting a compatible receiver cavity from another body.

## Default Geometry

- Receiver: 50 mm outer diameter, 12 mm height.
- Plug collar: 44 mm diameter, 5 mm thick.
- Stem: 22 mm diameter.
- Four X prongs: 7 mm wide, 11 mm radial extension, 3 mm thick.
- Clearance: 0.35 mm.
- Receiver lip: 2.4 mm.
- Lock pocket: 3.8 mm tall.
- Lock travel: 45 degrees.

The X prongs insert through the receiver slots and twist 45 degrees into the under-lip locking pocket.
