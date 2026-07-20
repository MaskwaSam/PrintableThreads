Printable X Quick Fastener Test Files

Open printable_x_quick_fastener_test_layout.3dm in Rhino to inspect the generated plug, receiver, and cutter side-by-side.

STL files for slicing:
- printable_x_quick_fastener_plug.stl
- printable_x_quick_fastener_receiver.stl
- printable_x_quick_fastener_receiver_cutter.stl

Generated from:
../make_test_files.py

Regenerate from Rhino:
-_RunPythonScript <repo>/x_quick_fastener_printable/make_test_files.py

Expected Rhino objects:
- printable_x_quick_fastener_plug
- printable_x_quick_fastener_receiver
- printable_x_quick_fastener_receiver_cutter

Angle note:
The generated files in this folder use the default 45 degree ramp measured from vertical, matching the conservative support-free overhang limit. For a 60 degree angle from vertical, use ../generate_printable_x_quick_fastener_60deg.py. A true 60 degree ramp up from the bed does not fit this 14 mm receiver with an 11 mm radial lock track.
