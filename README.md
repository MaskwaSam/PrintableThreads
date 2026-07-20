# Printable Metric Threads for Rhino3D

This folder ports the printable metric thread profiles from `cuban2/3DPrintable_Metric_CustomThreads` into Rhino-ready tooling, and also vendors the original `BalzGuenat/CustomThreads` source for comparison.

The upstream Fusion 360 files are preserved under `vendor/3DPrintable_Metric_CustomThreads/` and `vendor/CustomThreads/`. Their V3 profile XML and core generator are identical; the cuban2 fork adds `Expanded_3DPrintable_CustomThreads.py`, which broadens pitch-generation defaults but uses the same geometry math. The Rhino port accepts arbitrary pitch input directly, so it does not need a separate expanded generator.

The Rhino port uses the same 60-degree metric thread formulas, the same default sizes, and the same tolerance offsets:

- Nominal diameters: 8-50 mm
- Default pitches: 3.5 mm and 5.0 mm
- Tolerance offsets/classes: O.0, O.1, O.2, O.4, O.8
- Units: millimeters

## Files

- `rhino/00_RUN_PRINTABLE_THREADS.py`: main Rhino launcher. Run this file first; it prompts for `NURBS` or `Mesh`, then shows only the matching tools.
- `rhino/01_NURBS_METRIC_SCREW.py`: direct NURBS standard metric screw generator. It starts at `M3`, uses coarse metric pitch defaults, and offers `HexHead` or `ThreadOnly`.
- `rhino/script_manifest.json`: source-of-truth inventory for launcher, direct-button, and combo scripts.
- `rhino/rhino_printable_threads.py`: Rhino script to create external threaded halves, finished mesh and NURBS threaded hex nuts and bolts, mesh and NURBS bolt recess cutters, an internal nut/body Boolean cutter, a hex nut blank, and profile curves.
- `rhino/generate_hex_nut.py`: compatibility alias for the canonical NURBS hex-nut button script.
- `rhino/generate_nurbs_hex_nut.py`: explicitly named direct NURBS hex-nut script suitable for a Rhino toolbar button.
- `rhino/generate_mesh_hex_nut.py`: direct mesh hex-nut script suitable for a Rhino toolbar button.
- `rhino/generate_bolt.py`: compatibility alias for the canonical mesh hex-bolt button script.
- `rhino/generate_mesh_bolt.py`: explicitly named direct mesh hex-bolt script suitable for a Rhino toolbar button.
- `rhino/generate_nurbs_bolt.py`: direct NURBS hex-bolt script suitable for a Rhino toolbar button.
- `rhino/generate_nurbs_bolt_thread.py`: direct NURBS bolt-thread-only script suitable for a Rhino toolbar button.
- `rhino/generate_bolt_cutter.py`: compatibility alias for the canonical mesh bolt-recess cutter button script.
- `rhino/generate_mesh_bolt_cutter.py`: explicitly named direct mesh bolt-recess cutter script suitable for a Rhino toolbar button.
- `rhino/generate_nurbs_bolt_cutter.py`: direct NURBS bolt-recess cutter script suitable for regular Rhino `BooleanDifference`.
- `rhino/generate_nurbs_bolt_thread_cutter.py`: direct NURBS threaded-hole cutter script without a hex-head pocket.
- `rhino/nurbs_bolt_combos/`: direct scripts for NURBS bolt-only, NURBS bolt plus nuts, NURBS bolt plus cutters, and a full matching set.
- `rhino/smoke_test_rhino.py`: non-interactive Rhino smoke test helper.
- `src/printable_threads.py`: portable geometry and export code.
- `scripts/run_tests.py`: small wrapper for fast local tests and Rhino smoke-test command guidance.
- `vendor/CustomThreads/`: original BalzGuenat Fusion 360 thread profile source.
- `vendor/3DPrintable_Metric_CustomThreads/`: cuban2 fork with the expanded generator file.
- `examples/M20x3_5_O2_pair_and_cutter.obj`: importable example assembly mesh.
- `examples/M20x3_5_O2_pair_and_cutter.stl`: ASCII STL of the example.
- `examples/M20x3_5_O2_profiles.dxf`: importable 2D profile curves.
- `examples/M20x3_5_O2_profiles.csv`: profile point data.
- `tests/README.md`: test split guidance for local CPython tests versus in-Rhino smoke tests.
- `tests/test_printable_threads.py`: validation against the upstream Fusion XML and mesh-closure checks.
- `x_quick_fastener/`: NURBS plug, receiver, and cutter for a four-pronged quarter-turn fastener.
- `x_quick_fastener_printable/`: support-conscious NURBS fastener variants plus viewable `.3dm` and slicer-ready STL test artifacts.
- `tests/test_x_quick_fastener.py` and `tests/test_printable_x_quick_fastener.py`: portable validation for both quick-fastener designs.

## Quick Fastener Tools

The two quick-fastener folders are independent of the metric-thread generator:

- `x_quick_fastener/` provides the original four-pronged, 45-degree quarter-turn design.
- `x_quick_fastener_printable/` provides the support-conscious default design and a separate 60-degree-from-vertical variant.

Open `x_quick_fastener_printable/test_files/printable_x_quick_fastener_test_layout.3dm`
to inspect the default plug, receiver, and cutter. Matching binary STL files
are included for slicing. The 60-degree variant has portable Python validation;
regenerate and inspect it in Rhino before relying on it for a mechanical fit.

## Script Organization

Use `rhino/00_RUN_PRINTABLE_THREADS.py` as the default entry point. It prompts for `NURBS` or `Mesh` first, then shows only the tools that match that geometry type, so you do not have to remember which direct button script is safe to run.

`rhino/script_manifest.json` is the source-of-truth inventory for Rhino scripts. It groups scripts into launcher, NURBS nut, mesh nut, NURBS bolt, mesh bolt, NURBS cutter, mesh cutter, and NURBS bolt combo categories. The direct `generate_*.py` scripts are kept for toolbar buttons and compatibility with existing Rhino commands.

`rhino/Output/` is a workspace-only scratch/export folder. It is ignored by git so generated `.3dm`, `.stl`, or temporary Rhino output files do not get mixed into code commits.

## Use in Rhino

1. Open Rhino and use millimeter units.
2. Run `rhino/00_RUN_PRINTABLE_THREADS.py` with `RunPythonScript`.
3. Choose `NURBS` or `Mesh`.
4. Choose one of the matching tools:

NURBS tools:

- `HexNut`: creates a finished internally threaded NURBS hex nut Brep directly, with chamfered outside faces.
- `Bolt`: creates a finished externally threaded hex bolt Brep.
- `BoltThread`: creates only the externally threaded bolt shaft as a closed Brep, without a hex head.
- `MetricScrew`: creates a standard M-size NURBS screw, defaulting to `M3`.
- `BoltCutter`: creates separate closed Brep cutters for a threaded hole plus chamfered hex-head recess.
- `BoltThreadCutter`: creates only the threaded-hole cutter Brep, without a hex-head pocket.
- `Profiles`: creates only the 2D axial/radius profile curves.

Mesh tools:

- `Pair`: creates two external threaded halves, a hex nut blank, an internal thread cutter, and 2D profiles.
- `HexNut`: creates a finished internally threaded hex nut mesh.
- `Bolt`: creates a finished externally threaded mesh bolt with a chamfered hex head.
- `BoltCutter`: creates separate red mesh cutters for a threaded hole plus chamfered hex-head recess.
- `ExternalThread`: creates one external threaded mesh, with an optional `HexBolt` end-style toggle.
- `InternalCutter`: creates one solid internal-thread cutter for subtracting from a nut or custom body.
- `Profiles`: creates only the 2D axial/radius profile curves.

5. For a nut or receiving body, subtract the red internal cutter from the gray blank/body with Rhino's `MeshBooleanDifference`.

The generated cutter is intentionally a solid through-cutter. Its outer surface is the internal thread shape, and the filled center cuts the through-hole at the same time.

## NURBS Hex Nut Button

For a direct Rhino toolbar button, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_nurbs_hex_nut.py
```

That button runs the same `NurbsHexNut` workflow and creates a finished internally threaded hex nut Brep on the `PrintableThreads::NURBS finished hex nuts` layer. The nut generator prompts for outer face chamfer and an optional thread-opening lead-in; keep the lead-in at `0` for the cleanest top and bottom faces.

`rhino/generate_hex_nut.py` is kept as a compatibility alias for the earlier toolbar command.

## Mesh Hex Nut Button

For a direct Rhino toolbar button, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_mesh_hex_nut.py
```

That button runs the `MeshHexNut` workflow and creates a finished internally threaded hex nut mesh on the `PrintableThreads::finished hex nuts` layer.

## Mesh Hex Bolt Button

For a direct Rhino toolbar button, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_mesh_bolt.py
```

That button runs the same `Bolt` workflow and creates a finished externally threaded mesh bolt on the `PrintableThreads::finished hex bolts` layer. The bolt generator prompts for thread length, hex head length, hex head across-flats size, and a head chamfer that matches the hex nut style.

`rhino/generate_bolt.py` is kept as a compatibility alias for the earlier toolbar command.

## NURBS Hex Bolt Button

For a direct Rhino toolbar button, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_nurbs_bolt.py
```

That button runs the `NurbsBolt` workflow and creates a finished externally threaded hex bolt Brep on the `PrintableThreads::NURBS finished hex bolts` layer.

## NURBS Bolt Thread-Only Button

For a direct Rhino toolbar button that creates only the threaded bolt shaft, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_nurbs_bolt_thread.py
```

That button runs the `NurbsBoltThread` workflow and creates one closed externally threaded Brep on the `PrintableThreads::NURBS bolt threads` layer, without a hex head.

## NURBS Metric Screw Button

For standard M-size NURBS screws, use this command:

```text
-_RunPythonScript <repo>/rhino/01_NURBS_METRIC_SCREW.py
```

That button defaults to `M3`, uses the coarse metric pitch table (`M3` uses `0.5 mm` pitch), and prompts for either `HexHead` or `ThreadOnly`. Set tolerance offset to `0` for nominal M-size geometry, or add a small positive offset for looser printed fit.

## NURBS Bolt Combo Folder

The `rhino/nurbs_bolt_combos/` folder contains direct scripts for common matching sets:

```text
-_RunPythonScript <repo>/rhino/nurbs_bolt_combos/nurbs_bolt_only.py
-_RunPythonScript <repo>/rhino/nurbs_bolt_combos/nurbs_bolt_with_nurbs_nut.py
-_RunPythonScript <repo>/rhino/nurbs_bolt_combos/nurbs_bolt_with_mesh_nut.py
-_RunPythonScript <repo>/rhino/nurbs_bolt_combos/nurbs_bolt_with_nurbs_cutters.py
-_RunPythonScript <repo>/rhino/nurbs_bolt_combos/nurbs_bolt_with_both_nuts.py
-_RunPythonScript <repo>/rhino/nurbs_bolt_combos/nurbs_bolt_with_nurbs_nut_and_nurbs_cutters.py
-_RunPythonScript <repo>/rhino/nurbs_bolt_combos/nurbs_bolt_with_mesh_nut_and_nurbs_cutters.py
-_RunPythonScript <repo>/rhino/nurbs_bolt_combos/nurbs_bolt_full_set.py
```

These scripts prompt once for the bolt/thread dimensions and lay the matching parts out side by side on `PrintableThreads::NURBS bolt combos` layers.

## Hex Bolt Recess Cutter Button

For a direct Rhino toolbar button, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_mesh_bolt_cutter.py
```

That button creates two red cutter meshes on `PrintableThreads::boolean cutters`: a through-overrun internal-thread cutter and a simple chamfered hex-head pocket cutter. Use these for `MeshBooleanDifference` instead of subtracting the finished bolt mesh. The overrun should extend past the target faces; if Rhino leaves an annular plate, subtract the head cutter first and then the thread cutter.

`rhino/generate_bolt_cutter.py` is kept as a compatibility alias for the earlier toolbar command.

## NURBS Hex Bolt Recess Cutter Button

For regular Rhino `BooleanDifference` against closed polysurfaces, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_nurbs_bolt_cutter.py
```

That button creates two closed Brep cutters on `PrintableThreads::NURBS boolean cutters`: a lofted NURBS internal-thread cutter with open-face overrun and a chamfered hex-head pocket cutter. Use Rhino's regular `BooleanDifference`, subtracting the head cutter first and then the thread cutter if Rhino has trouble with both at once.

## NURBS Bolt Thread Cutter Button

For a thread-only NURBS cutter without the hex-head pocket, use this command:

```text
-_RunPythonScript <repo>/rhino/generate_nurbs_bolt_thread_cutter.py
```

That button creates one closed Brep cutter on `PrintableThreads::NURBS boolean cutters`: a lofted NURBS internal-thread cutter with open-face overrun. Use it with Rhino's regular `BooleanDifference`.

## Making Two Halves Joined by a Nut

Use `Pair` mode. It creates:

- `left_external_half`
- `right_external_half`
- `internal_nut_cutter`
- `hex_nut_blank`

The two blue external halves are the male threaded ends. Use `NurbsHexNut` for a finished green NURBS threaded nut, or `MeshHexNut` for the closed mesh version. The red cutter from `Pair` mode can still be subtracted from the gray nut blank, or from your own modeled body, if you want to control the Boolean manually.

## Test and Regenerate Examples

From this folder:

```bash
python3 -B -m unittest discover -s tests
python3 -B scripts/run_tests.py
python3 -B scripts/make_example.py
```

The tests compare selected generated dimensions against `vendor/3DPrintable_Metric_CustomThreads/3DPrintedMetricV3.xml` and check that generated meshes are closed.

The Rhino smoke helper can be run from an open Rhino model with:

```text
-_RunPythonScript <repo>/rhino/smoke_test_rhino.py
```

It creates a small pair/cutter set, verifies finished mesh and NURBS hex nuts and bolts, and mesh plus NURBS bolt-recess cutters, writes `/private/tmp/printable_threads_rhino_smoke.txt`, then deletes only its own test objects and leaves Rhino open. Set `PRINTABLE_THREADS_SMOKE_STATUS` to choose a different status-file path.

## Notes

Most generated Rhino objects are meshes, but `HexNut`, `NurbsHexNut`, `NurbsBolt`, `NurbsBoltThread`, and `NurbsBoltCutter` create Breps. Use `MeshBooleanDifference` for mesh cutters and regular `BooleanDifference` for NURBS cutter Breps. For 3D printing, start with a looser class such as O.2 or O.4 and adjust for your printer/material fit.

## License

Original PrintableThreads and quick-fastener code is released under the
[MIT License](LICENSE). The vendored upstream projects retain their own MIT
license copies and attribution; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
