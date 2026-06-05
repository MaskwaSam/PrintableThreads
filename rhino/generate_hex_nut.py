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

import generate_nurbs_hex_nut

try:
    reload_module = importlib.reload
except AttributeError:
    try:
        reload_module = reload
    except NameError:
        from imp import reload as reload_module

generate_nurbs_hex_nut = reload_module(generate_nurbs_hex_nut)


def main():
    print("generate_hex_nut.py is a compatibility alias. Using generate_nurbs_hex_nut.py.")
    return generate_nurbs_hex_nut.main()


if __name__ == "__main__":
    main()
