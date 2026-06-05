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

try:
    import scriptcontext as sc
except ImportError:
    sc = None

import printable_threads
import rhino_printable_threads

try:
    reload_module = importlib.reload
except AttributeError:
    try:
        reload_module = reload
    except NameError:
        from imp import reload as reload_module

printable_threads = reload_module(printable_threads)
rhino_printable_threads = reload_module(rhino_printable_threads)

from rhino_printable_threads import Rhino, create_nurbs_bolt_thread_cutter


def main():
    if Rhino is None:
        print("This script must be run inside Rhino with RunPythonScript.")
        return
    created = create_nurbs_bolt_thread_cutter()
    sc.doc.Views.Redraw()
    print("Created %d PrintableThreads NURBS bolt thread cutter object(s)." % len(created))


if __name__ == "__main__":
    main()
