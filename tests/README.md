# Test Split

## Fast Local Tests

Run the default local suite from the repository root:

```bash
python3 -B -m unittest discover -s tests
```

or through the small wrapper:

```bash
python3 -B scripts/run_tests.py
```

These checks run under normal CPython and must not require Rhino. Some files exercise Rhino-facing entry points, manifests, and combo-script wiring, but they use fakes and patching instead of Rhino APIs.

## Rhino Smoke Test

The full Rhino smoke helper must be run from inside an open Rhino model:

```text
-_RunPythonScript <repo>/rhino/smoke_test_rhino.py
```

To print the exact local command path:

```bash
python3 -B scripts/run_tests.py rhino-smoke-command
```

The smoke helper writes its status to `/private/tmp/printable_threads_rhino_smoke.txt` by default, or to `PRINTABLE_THREADS_SMOKE_STATUS` if that environment variable is set.

Keep Rhino-only checks out of default `unittest discover` unless they are fully guarded or faked so local development remains fast and Rhino-free.
