# Printable Metric Threads for Rhino3D

This folder ports the printable metric thread profiles from `cuban2/3DPrintable_Metric_CustomThreads` into Rhino-ready tooling, and also vendors the original `BalzGuenat/CustomThreads` source for comparison.

The upstream Fusion 360 files are preserved under `vendor/3DPrintable_Metric_CustomThreads/` and `vendor/CustomThreads/`. Their V3 profile XML and core generator are identical; the cuban2 fork adds `Expanded_3DPrintable_CustomThreads.py`, which broadens pitch-generation defaults but uses the same geometry math. The Rhino port accepts arbitrary pitch input directly, so it does not need a separate expanded generator.

The Rhino port uses the same 60-degree metric thread formulas, the same default sizes, and the same tolerance offsets:

- Nominal diameters: 8-50 mm
- Default pitches: 3.5 mm and 5.0 mm
- Tolerance offsets/classes: O.0, O.1, O.2, O.4, O.8
- Units: millimeters

## Files

- `rhino/rhino_printable_threads.py`: Rhino script to create external threaded halves, a finished threaded hex nut, an internal nut/body Boolean cutter, a hex nut blank, and profile curves.
- `rhino/generate_hex_nut.py`: direct hex-nut script suitable for a Rhino toolbar button.
- `rhino/smoke_test_rhino.py`: non-interactive Rhino smoke test helper.
- `src/printable_threads.py`: portable geometry and export code.
- `vendor/CustomThreads/`: original BalzGuenat Fusion 360 thread profile source.
- `vendor/3DPrintable_Metric_CustomThreads/`: cuban2 fork with the expanded generator file.
- `examples/M20x3_5_O2_pair_and_cutter.obj`: importable example assembly mesh.
- `examples/M20x3_5_O2_pair_and_cutter.stl`: ASCII STL of the example.
- `examples/M20x3_5_O2_profiles.dxf`: importable 2D profile curves.
- `examples/M20x3_5_O2_profiles.csv`: profile point data.
- `tests/test_printable_threads.py`: validation against the upstream Fusion XML and mesh-closure checks.

## Use in Rhino

1. Open Rhino and use millimeter units.
2. Run `rhino/rhino_printable_threads.py` with `RunPythonScript`.
3. Choose a mode:
   - `Pair`: creates two external threaded halves, a hex nut blank, an internal thread cutter, and 2D profiles.
   - `HexNut`: creates a finished internally threaded hex nut shell directly, with chamfered outside faces.
   - `External`: creates one external threaded mesh.
   - `InternalCutter`: creates one solid internal-thread cutter for subtracting from a nut or custom body.
   - `Profiles`: creates only the 2D axial/radius profile curves.
4. For a nut or receiving body, subtract the red internal cutter from the gray blank/body with Rhino's `MeshBooleanDifference`.

The generated cutter is intentionally a solid through-cutter. Its outer surface is the internal thread shape, and the filled center cuts the through-hole at the same time.

## Hex Nut Button

For a direct Rhino toolbar button, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_hex_nut.py
```

That button runs the same `HexNut` workflow and creates a finished internally threaded hex nut on the `PrintableThreads::finished hex nuts` layer. The nut generator prompts for outer face chamfer and an optional thread-opening lead-in; keep the lead-in at `0` for the cleanest top and bottom faces.

## Making Two Halves Joined by a Nut

Use `Pair` mode. It creates:

- `left_external_half`
- `right_external_half`
- `internal_nut_cutter`
- `hex_nut_blank`

The two blue external halves are the male threaded ends. Use `HexNut` mode to generate a finished green threaded nut directly. The red cutter from `Pair` mode can still be subtracted from the gray nut blank, or from your own modeled body, if you want to control the Boolean manually.

## Test and Regenerate Examples

From this folder:

```bash
python3 -B -m unittest discover -s tests
python3 -B scripts/make_example.py
```

The tests compare selected generated dimensions against `vendor/3DPrintable_Metric_CustomThreads/3DPrintedMetricV3.xml` and check that generated meshes are closed.

The Rhino smoke helper can be run from an open Rhino model with:

```text
-_RunPythonScript <repo>/rhino/smoke_test_rhino.py
```

It creates a small pair/cutter set, verifies a finished direct-shell hex nut result, writes `/private/tmp/printable_threads_rhino_smoke.txt`, then deletes only its own test objects and leaves Rhino open.

## Notes

The Rhino objects are meshes. Use Rhino mesh booleans for subtracting cutters, or use the DXF/profile curves if you prefer to build a NURBS sweep manually. For 3D printing, start with a looser class such as O.2 or O.4 and adjust for your printer/material fit.
