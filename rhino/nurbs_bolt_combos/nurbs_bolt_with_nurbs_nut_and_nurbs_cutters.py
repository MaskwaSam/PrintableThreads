from __future__ import print_function

import os
import sys


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

from combo_common import Rhino, run_nurbs_bolt_combo, sc


def main():
    if Rhino is None:
        print("This script must be run inside Rhino with RunPythonScript.")
        return
    created = run_nurbs_bolt_combo(
        "nurbs_bolt_with_nurbs_nut_and_nurbs_cutters",
        include_nurbs_nut=True,
        include_nurbs_cutters=True,
    )
    sc.doc.Views.Redraw()
    print("Created %d NURBS bolt plus NURBS nut and cutter combo object(s)." % len(created))


if __name__ == "__main__":
    main()
