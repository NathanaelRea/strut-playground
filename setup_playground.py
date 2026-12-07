"""One-time setup: install OpenSees 3.8.0 (Tcl) and download the ground motions.

    uv run setup_playground.py

Strut and OpenSeesPy come from PyPI through `uv sync`. The OpenSees Tcl
interpreter is not on PyPI, so this installs the conda-forge `opensees` package
with a checksum-verified micromamba. It needs no sudo and no system Tcl, and it
installs once per machine into ~/.cache/strut/opensees/, and puts an `OpenSees`
command in ~/.local/bin so you can run it from any folder. Set OPENSEES_BIN to
use an OpenSees you already have instead.
"""

from __future__ import annotations

import os
import shlex
import sys
from pathlib import Path

from tools import opensees_install
from tools.common import ROOT, download_verified

# Ground motion records the examples read. They are not committed, since
# PEER records have their own terms of use. Each is pinned by sha256.
MOTIONS = [
    (
        "examples/tcl/rc-earthquake/ARL360.at2",
        "79ca86a7bb2a1f30151f1f222a38d08842e81ca52c401a55dc5915b83dbbc847",
        [
            "https://raw.githubusercontent.com/OpenSees/OpenSees/fe578a5b51333e5489097f327f89d16de0797f56/EXAMPLES/ExampleScripts/ARL360.at2"
        ],
    ),
    (
        "examples/tcl/cantilever-earthquake/A10000.tcl",
        "daaf55f17f95faa22d671a76bbf99accbf3fa662c3dc30b06f2457382e0611c3",
        [
            "https://raw.githubusercontent.com/NathanaelRea/Strut/da3893db1cae1f76583c6fc639bc418b527e4751/sha256/daaf55f17f95faa22d671a76bbf99accbf3fa662c3dc30b06f2457382e0611c3",
            "https://opensees.berkeley.edu/wiki/images/d/d3/A10000.tcl",
        ],
    ),
    (
        "examples/tcl/nonlinear-cantilever/BM68elc.acc",
        "79383b35289570b2ca3bdcb7aff039d7526697be2d2a525fd6eab9f68defc7ee",
        [
            "https://raw.githubusercontent.com/NathanaelRea/Strut/da3893db1cae1f76583c6fc639bc418b527e4751/sha256/ccd1952912c095d755a56232468c9ffe575cce3659b9a2b79e7cdeab5011ace6",
            "https://opensees.berkeley.edu/wiki/images/6/63/BM68elc.zip",
        ],
        "BM68elc.acc",  # file inside the zip
    ),
    (
        "examples/py/rc-earthquake/elCentro.at2",
        "e096f0458ae7565ac8e9fac80eda018e4715a357ea4c14504ce1cfa6556c53a6",
        [
            "https://raw.githubusercontent.com/OpenSees/OpenSees/v3.7.1/EXAMPLES/ExampleScripts/elCentro.AT2"
        ],
    ),
]


LAUNCHER = Path.home() / ".local" / "bin" / "OpenSees"
LAUNCHER_MARK = "# strut-playground OpenSees launcher"


def write_launcher(exe: Path) -> None:
    """Put an `OpenSees` command in ~/.local/bin that runs the installed binary.

    A wrapper rather than a symlink, so it runs with the same clean environment
    as compare.py: no conda variables, and one OpenBLAS thread (OpenBLAS would
    otherwise start a thread per core and slow small models down a lot).
    """
    if LAUNCHER.exists() and LAUNCHER_MARK not in LAUNCHER.read_text(errors="ignore"):
        print(f"     left {LAUNCHER} alone (it isn't ours)")
        return
    LAUNCHER.parent.mkdir(parents=True, exist_ok=True)
    LAUNCHER.write_text(
        "#!/bin/sh\n"
        f"{LAUNCHER_MARK}, written by setup_playground.py\n"
        "unset CONDA_PREFIX TCL_LIBRARY TK_LIBRARY LD_LIBRARY_PATH\n"
        'export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"\n'
        f'exec {shlex.quote(str(exe))} "$@"\n'
    )
    LAUNCHER.chmod(0o755)
    print(f"     command: {LAUNCHER}")
    if str(LAUNCHER.parent) not in os.environ.get("PATH", "").split(os.pathsep):
        print(
            f"     note: {LAUNCHER.parent} is not on your PATH yet; open a new terminal"
        )


def main() -> None:
    print("1/2  OpenSees (Tcl)")
    if os.environ.get("OPENSEES_BIN"):
        print(f"     using OPENSEES_BIN={os.environ['OPENSEES_BIN']}")
    else:
        exe = opensees_install.install()
        print(f"     {exe}")
        write_launcher(Path(exe))

    print("2/2  Ground motion records")
    for rel, sha, urls, *member in MOTIONS:
        download_verified(ROOT / rel, sha, urls, *member)
        print(f"     {rel}")

    print(
        "\nReady. Try:  uv run compare.py examples/tcl/rc-pushover/RCFramePushover.tcl"
    )


if __name__ == "__main__":
    sys.exit(main())
