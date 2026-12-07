"""Install the pinned OpenSees 3.8.0 Tcl binary from conda-forge.

Adapted from Strut's scripts/setup_opensees.py. opensees-linux-64.lock pins
every conda package by URL and sha256, and a pinned, checksum-verified
micromamba installs it. The install lives in ~/.cache/strut/opensees/<hash>/
(override with STRUT_CACHE_DIR) and is shared with Strut checkouts.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from tools.common import ROOT, download_verified

LOCK_FILE = ROOT / "opensees-linux-64.lock"
MICROMAMBA_VERSION = "2.10.0-0"
MICROMAMBA_URL = (
    "https://github.com/mamba-org/micromamba-releases/releases/download/"
    f"{MICROMAMBA_VERSION}/micromamba-linux-64"
)
MICROMAMBA_SHA256 = "701f39c06f8e6a670a0e186c8479b9e5c0502a2f0cda6cef65d83bdd2875e8bd"
READY_MARKER = ".strut-ready"

SMOKE_TCL = """\
model basic -ndm 2 -ndf 3
node 1 0.0 0.0
node 2 0.0 10.0
fix 1 1 1 1
geomTransf Linear 1
element elasticBeamColumn 1 1 2 10.0 3000.0 100.0 1
timeSeries Linear 1
pattern Plain 1 1 { load 2 1.0 0.0 0.0 }
system BandGeneral
numberer Plain
constraints Plain
integrator LoadControl 1.0
algorithm Linear
analysis Static
analyze 1
puts "SMOKE [nodeDisp 2 1]"
"""


def cache_root() -> Path:
    if explicit := os.environ.get("STRUT_CACHE_DIR"):
        return Path(explicit).expanduser()
    xdg = os.environ.get("XDG_CACHE_HOME")
    return (Path(xdg).expanduser() if xdg else Path.home() / ".cache") / "strut"


def prefix() -> Path:
    digest = hashlib.sha256(LOCK_FILE.read_bytes()).hexdigest()[:16]
    return cache_root() / "opensees" / digest


def binary() -> Path | None:
    """Path to the installed OpenSees, or None when setup has not run."""
    exe = prefix() / "bin" / "OpenSees"
    return exe if (prefix() / READY_MARKER).is_file() and exe.is_file() else None


def clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in ("CONDA_PREFIX", "TCL_LIBRARY", "TK_LIBRARY", "LD_LIBRARY_PATH"):
        env.pop(key, None)
    return env


def smoke_test(exe: Path) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "smoke.tcl").write_text(SMOKE_TCL)
        result = subprocess.run(
            [str(exe), "smoke.tcl"],
            check=False,
            cwd=tmp,
            env=clean_env(),
            capture_output=True,
            text=True,
        )
    out = result.stdout + result.stderr
    values = [line.split()[1] for line in out.splitlines() if line.startswith("SMOKE ")]
    if (
        result.returncode != 0
        or not values
        or abs(float(values[0]) - 1000 / 900000) > 1e-12
    ):
        sys.exit(f"OpenSees smoke test failed:\n{out}")


def install() -> Path:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        sys.exit("OpenSees install needs Linux x86_64 (use WSL2 on Windows).")
    target = prefix()
    target.parent.mkdir(parents=True, exist_ok=True)
    with open(target.parent / ".install.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if exe := binary():
            return exe
        if target.exists():
            shutil.rmtree(target)
        mamba = (
            cache_root() / "tools" / f"micromamba-{MICROMAMBA_VERSION}" / "micromamba"
        )
        download_verified(mamba, MICROMAMBA_SHA256, [MICROMAMBA_URL])
        mamba.chmod(0o755)
        root = cache_root() / "conda-root"
        env = clean_env() | {"MAMBA_ROOT_PREFIX": str(root), "CONDARC": os.devnull}
        print("     downloading OpenSees 3.8.0 from conda-forge (about a minute)...")
        cmd = [str(mamba), "create", "--yes", "--quiet", "--prefix", str(target)]
        cmd += ["--file", str(LOCK_FILE), "--root-prefix", str(root)]
        subprocess.run(cmd, env=env, check=True)
        smoke_test(target / "bin" / "OpenSees")
        (target / READY_MARKER).write_text(json.dumps({"lock": LOCK_FILE.name}) + "\n")
    return target / "bin" / "OpenSees"
