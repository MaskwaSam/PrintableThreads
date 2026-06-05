from __future__ import print_function

import os
import sys
import importlib


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT_DIR = os.path.abspath(os.path.join(THIS_DIR, os.pardir))
SRC_DIR = os.path.join(ROOT_DIR, "src")
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import printable_threads
import rhino_printable_threads
import metric_screw_common

try:
    reload_module = importlib.reload
except AttributeError:
    try:
        reload_module = reload
    except NameError:
        from imp import reload as reload_module

printable_threads = reload_module(printable_threads)
rhino_printable_threads = reload_module(rhino_printable_threads)
metric_screw_common = reload_module(metric_screw_common)


def main():
    if rhino_printable_threads.Rhino is None:
        print("This script must be run inside Rhino with RunPythonScript.")
        return
    try:
        created = metric_screw_common.create_nurbs_metric_screw(rhino_printable_threads)
    except KeyboardInterrupt:
        print("NURBS metric screw creation cancelled.")
        return
    except ValueError as exc:
        print("NURBS metric screw creation failed: %s" % exc)
        return
    except RuntimeError as exc:
        print("NURBS metric screw creation failed: %s" % exc)
        return
    rhino_printable_threads.sc.doc.Views.Redraw()
    print("Created %d PrintableThreads NURBS metric screw object(s)." % len(created))


if __name__ == "__main__":
    main()
