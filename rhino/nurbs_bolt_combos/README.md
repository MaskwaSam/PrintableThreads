# NURBS Bolt Combo Scripts

Run any script here from Rhino with `RunPythonScript`. Each script prompts once for a matching thread, bolt head, and any extra nut/cutter options, then lays the generated objects out side by side on `PrintableThreads::NURBS bolt combos` layers.

## Scripts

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

## Contents

- `nurbs_bolt_only.py`: finished NURBS hex bolt Brep.
- `nurbs_bolt_with_nurbs_nut.py`: finished NURBS bolt plus matching NURBS nut.
- `nurbs_bolt_with_mesh_nut.py`: finished NURBS bolt plus matching mesh nut.
- `nurbs_bolt_with_nurbs_cutters.py`: finished NURBS bolt plus matching NURBS head/thread recess cutters.
- `nurbs_bolt_with_both_nuts.py`: finished NURBS bolt plus matching NURBS and mesh nuts.
- `nurbs_bolt_with_nurbs_nut_and_nurbs_cutters.py`: finished NURBS bolt plus matching NURBS nut and NURBS recess cutters.
- `nurbs_bolt_with_mesh_nut_and_nurbs_cutters.py`: finished NURBS bolt plus matching mesh nut and NURBS recess cutters.
- `nurbs_bolt_full_set.py`: finished NURBS bolt, matching NURBS nut, matching mesh nut, and matching NURBS recess cutters.
