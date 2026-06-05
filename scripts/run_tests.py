#!/usr/bin/env python3
"""Small test runner for local checks and Rhino smoke-test guidance."""

from __future__ import print_function

import argparse
import os
import shlex
import subprocess
import sys


ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
RHINO_SMOKE_SCRIPT = os.path.join(ROOT_DIR, "rhino", "smoke_test_rhino.py")
RHINO_STATUS_PATH = os.environ.get(
    "PRINTABLE_THREADS_SMOKE_STATUS",
    "/private/tmp/printable_threads_rhino_smoke.txt",
)


def _shell_join(parts):
    return " ".join(shlex.quote(part) for part in parts)


def run_local_tests():
    """Run the default local suite without requiring Rhino."""
    command = [sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests"]
    print("$ %s" % _shell_join(command))
    sys.stdout.flush()
    return subprocess.call(command, cwd=ROOT_DIR)


def print_rhino_smoke_command():
    """Print the command that must be run from inside Rhino."""
    print("Run this from an open Rhino model:")
    print('-_RunPythonScript "%s"' % RHINO_SMOKE_SCRIPT)
    print("")
    print("Smoke status file:")
    print(RHINO_STATUS_PATH)
    print("")
    print("This command is intentionally not part of the local unittest suite.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run fast local checks or print the in-Rhino smoke-test command."
    )
    parser.add_argument(
        "target",
        nargs="?",
        default="local",
        choices=("local", "rhino-smoke-command"),
        help="Use 'local' for CPython unittest checks; use 'rhino-smoke-command' for the Rhino-only smoke command.",
    )
    args = parser.parse_args(argv)

    if args.target == "local":
        return run_local_tests()
    if args.target == "rhino-smoke-command":
        return print_rhino_smoke_command()
    parser.error("Unknown target: %s" % args.target)
    return 2


if __name__ == "__main__":
    sys.exit(main())
