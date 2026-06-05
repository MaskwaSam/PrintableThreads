from __future__ import print_function

import os
import sys
import importlib


THIS_DIR = os.path.dirname(os.path.abspath(__file__))
if THIS_DIR not in sys.path:
    sys.path.insert(0, THIS_DIR)

import generate_mesh_bolt_cutter

try:
    reload_module = importlib.reload
except AttributeError:
    try:
        reload_module = reload
    except NameError:
        from imp import reload as reload_module

generate_mesh_bolt_cutter = reload_module(generate_mesh_bolt_cutter)


def main():
    print("generate_bolt_cutter.py is a compatibility alias for generate_mesh_bolt_cutter.py.")
    return generate_mesh_bolt_cutter.main()


if __name__ == "__main__":
    main()
