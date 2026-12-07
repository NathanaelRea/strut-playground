"""Shared helpers: run a script on each engine, compare recorder files, plot."""

from __future__ import annotations

import fnmatch
import hashlib
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"
ENGINES = ("opensees", "strut")
ATOL = 1e-6  # differences and values below this count as zero


# ---------------------------------------------------------------- downloads


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def download_verified(
    dest: Path, digest: str, urls: list[str], member: str | None = None
) -> None:
    """Download dest from the first working URL unless it already matches digest.

    With member, each URL is a zip archive and dest is that file inside it.
    """
    if dest.is_file() and sha256(dest) == digest:
        return
    dest.parent.mkdir(parents=True, exist_ok=True)
    errors = []
    for url in urls:
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                data = response.read()
        except OSError as exc:
            errors.append(f"{url}: {exc}")
            continue
        if member:
            import io
            import zipfile

            try:
                data = zipfile.ZipFile(io.BytesIO(data)).read(member)
            except (zipfile.BadZipFile, KeyError) as exc:
                errors.append(f"{url}: {exc}")
                continue
        if hashlib.sha256(data).hexdigest() != digest:
            errors.append(f"{url}: checksum mismatch")
            continue
        dest.write_bytes(data)
        return
    sys.exit(f"Could not download {dest.name}:\n  " + "\n  ".join(errors))


# ---------------------------------------------------------------- running


@dataclass
class Run:
    engine: str
    workdir: Path
    times: list[float] = field(default_factory=list)
    returncode: int = 0
    log: str = ""

    @property
    def seconds(self) -> float:
        return statistics.median(self.times) if self.times else float("nan")

    @property
    def ok(self) -> bool:
        return self.returncode == 0


def opensees_binary() -> str:
    if explicit := os.environ.get("OPENSEES_BIN"):
        return explicit
    from tools import opensees_install

    exe = opensees_install.binary()
    if exe is None:
        sys.exit("OpenSees is not installed yet. Run:  uv run setup_playground.py")
    return str(exe)


EXAMPLES = ROOT / "examples"
SCRIPT_SUFFIXES = (".tcl", ".py")


def entry_scripts(folder: Path) -> list[Path]:
    """The scripts in folder that you run, as opposed to the helpers they use.

    A script is a helper if another script in the folder mentions it: Tcl
    `source Lib.tcl`, a Tcl data file like `-filePath A10000.tcl`, or Python
    `import ReadRecord`. Names starting with "_" are never entry scripts.
    Everything else is an entry script.
    """
    scripts = sorted(
        p for p in folder.iterdir() if p.suffix in SCRIPT_SUFFIXES and p.is_file()
    )
    texts = {p: p.read_text(errors="replace") for p in scripts}

    def used_by_another(p: Path) -> bool:
        if p.suffix == ".py":
            pattern = rf"^\s*(import|from)\s+{re.escape(p.stem)}\b"
        else:
            pattern = rf"(^|[\s/\"{{$]){re.escape(p.name)}\b"
        return any(
            re.search(pattern, t, re.MULTILINE) for q, t in texts.items() if q != p
        )

    return [p for p in scripts if not p.name.startswith("_") and not used_by_another(p)]


# Folders that hold many examples (or, for the playground root, mvp.tcl next to
# everything else), so a script left directly in one runs on its own: only the
# folder's top-level files are copied.
SHARED_FOLDERS = {ROOT, EXAMPLES, EXAMPLES / "tcl", EXAMPLES / "py"}


def discover_examples(root: Path = EXAMPLES) -> list[Path]:
    """Every entry script in every folder under root (folders named .x or _x are skipped)."""
    entries = []
    folders = {p.parent for p in root.rglob("*") if p.suffix in SCRIPT_SUFFIXES}
    for folder in sorted(folders):
        if not any(
            part.startswith((".", "_")) for part in folder.relative_to(root).parts
        ):
            entries += entry_scripts(folder)
    return entries


def run_dir_for(script: Path) -> Path:
    """runs/<tcl|py>/<example folder>/ for a script inside examples/, else runs/<stem>/.

    When one folder has several entry scripts, or the script sits directly in
    examples/tcl or examples/py, each script gets its own runs/.../<stem>/.
    """
    script = script.resolve()
    try:
        rel = script.parent.relative_to(EXAMPLES)
    except ValueError:
        return RUNS / script.stem
    if script.parent in SHARED_FOLDERS or entry_scripts(script.parent) != [script]:
        return RUNS / rel / script.stem
    return RUNS / rel


def command_for(engine: str, script: Path) -> list[str]:
    if script.suffix == ".tcl":
        if engine == "opensees":
            return [opensees_binary(), script.name]
        strut = Path(sys.executable).parent / "strut"
        return [str(strut), script.name, "--output", "."]
    if script.suffix == ".py":
        return [sys.executable, str(ROOT / "tools" / "run_py.py"), engine, script.name]
    sys.exit(f"Expected a .tcl or .py script, got {script}")


def copy_filter(folder: Path):
    """What not to copy: caches, runs/ itself, and the subfolders of a shared
    folder such as examples/tcl or the playground root."""
    shared = folder in SHARED_FOLDERS

    def ignore(directory: str, names: list[str]) -> list[str]:
        skip = [
            n
            for n in names
            if n == "__pycache__" or (Path(directory) / n).resolve() == RUNS
        ]
        if shared and Path(directory) == folder:
            skip += [n for n in names if (folder / n).is_dir()]
        return skip

    return ignore


def run_engine(engine: str, script: Path, out_root: Path, repeat: int = 1) -> Run:
    """Copy the script's folder to out_root/<engine>/ and run it there.

    Each engine gets a fresh copy of the whole folder, so sourced files and
    ground motions are found and recorder files land next to the script, exactly
    as when you run it by hand.
    """
    script = script.resolve()
    work = out_root / engine
    run = Run(engine, work)
    env = os.environ.copy() | {"MPLBACKEND": "Agg", "PYTHONUNBUFFERED": "1"}
    if engine == "opensees":
        # OpenSees is single threaded, but OpenBLAS would spawn a thread per
        # core and slow small solves down a lot. Strut's benchmarks do the same.
        env |= {"OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1"}
    for key in ("CONDA_PREFIX", "TCL_LIBRARY", "TK_LIBRARY"):
        env.pop(key, None)
    for _ in range(repeat):
        if work.exists():
            shutil.rmtree(work)
        shutil.copytree(script.parent, work, ignore=copy_filter(script.parent))
        start = time.perf_counter()
        result = subprocess.run(
            command_for(engine, script),
            check=False,
            cwd=work,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        run.times.append(time.perf_counter() - start)
        run.returncode, run.log = result.returncode, result.stdout
        # OpenSees can exit 0 after a Tcl error; its traceback gives it away.
        if run.returncode == 0 and re.search(
            r"^\s*(while executing|invoked from within)$", result.stdout, re.MULTILINE
        ):
            run.returncode = 1
        (out_root / f"{engine}.log").write_text(result.stdout)
        if result.returncode != 0:
            break
    return run


# ---------------------------------------------------------------- comparing


@dataclass
class FileDiff:
    name: str
    rows: tuple[int, int]
    max_abs: float = float("nan")
    max_rel: float = float("nan")
    peak: float = 0.0  # largest |value| in the OpenSees file
    note: str = ""  # a real mismatch
    warning: str = ""  # a format difference that was worked around

    missing: bool = False  # OpenSees wrote it, Strut did not
    mode_shapes: bool = False  # an eigen recorder: rows compared up to sign

    @property
    def both_zero(self) -> bool:
        """Every value is round-off noise in both engines (e.g. a fixed support)."""
        return self.max_abs <= ATOL and self.peak <= ATOL

    @property
    def error(self) -> float:
        return 0.0 if self.both_zero else self.max_rel

    def passed(self, tol: float) -> bool:
        return not self.note and not self.missing and self.error <= tol


def load_recorder(path: Path) -> np.ndarray | None:
    """Read a whitespace-separated recorder file as a 2-D array (None if not numeric)."""
    try:
        rows = [line.split() for line in path.read_text().splitlines() if line.strip()]
        if not rows:
            return np.zeros((0, 0))
        width = max(len(r) for r in rows)
        data = np.full((len(rows), width), np.nan)
        for i, r in enumerate(rows):
            data[i, : len(r)] = [float(v) for v in r]
        return data
    except (ValueError, UnicodeDecodeError):
        return None


def output_files(example_dir: Path, work: Path) -> list[str]:
    """Files the run created (anything in work/ that is not in the example folder)."""
    inputs = {p.relative_to(example_dir) for p in example_dir.rglob("*") if p.is_file()}
    found = []
    for p in sorted(work.rglob("*")):
        rel = p.relative_to(work)
        if p.is_file() and rel not in inputs and "__pycache__" not in rel.parts:
            found.append(str(rel))
    return found


# Files Strut writes about its own run, not recorder output.
STRUT_META = {"analysis_time_us.txt", "phase_times_us.json", "run_progress.json"}


def find_strut_file(name: str, test_files: set[str]) -> tuple[str | None, str]:
    """Strut's copy of an OpenSees recorder file, and a note if it is named differently.

    Strut 0.1.1 sometimes wrote `Data/DFree.out` as `DFree_node2.out`, in the
    top folder. Such a file is matched when it is the only candidate.
    """
    if name in test_files:
        return name, ""
    base = os.path.basename(name)
    stem, ext = os.path.splitext(base)

    def is_match(f: str) -> bool:
        b = os.path.basename(f)
        return b == base or (b.startswith(stem + "_") and b.endswith(ext))

    renamed = sorted(f for f in test_files if is_match(f))
    if len(renamed) == 1:
        return renamed[0], f"Strut wrote it as {renamed[0]}"
    return None, ""


def align(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray, str]:
    """Line up OpenSees (a) and Strut (b) columns.

    Strut sometimes leaves out the -time column OpenSees writes first. Then the
    time column is dropped from a so the response columns line up.
    """
    if a.shape[1] == b.shape[1] + 1:
        return a[:, 1:], b, "Strut left out the -time column"
    if b.shape[1] and a.shape[1] == 2 * b.shape[1]:
        # Envelope recorders with -time write (time, value) pairs.
        return a[:, 1::2], b, "Strut left out the envelope -time columns"
    return a, b, ""


# `recorder Node -file NAME ... eigen K` in Tcl, or recorder('Node', '-file', 'NAME',
# ..., 'eigen', k) in Python. NAME may be [format "modes/mode%i.out" $k] or hold
# $variables; those parts become wildcards.
_RECORDER_FILE = re.compile(
    r"""-file['"]?\s*,?\s*(\[format\s+"[^"]*"[^\]]*\]|['"][^'"]*['"]|\S+)"""
)


def eigen_recorder_files(example_dir: Path) -> list[str]:
    """Glob patterns for the files the example's eigen recorders write."""
    patterns = []
    for script in example_dir.rglob("*"):
        if script.suffix not in SCRIPT_SUFFIXES:
            continue
        for line in script.read_text(errors="ignore").splitlines():
            line = line.split("#", 1)[0]
            if "recorder" not in line or "eigen" not in line:
                continue
            m = _RECORDER_FILE.search(line)
            if not m:
                continue
            name = m.group(1)
            if name.startswith("[format"):
                name = name.split('"')[1]
            name = re.sub(r"%[-+ #0-9.]*[a-zA-Z]", "*", name.strip("'\""))
            name = re.sub(r"\$\{?\w+\}?|\[[^\]]*\]|\{[^}]*\}", "*", name)
            patterns.append(name)
    return patterns


def match_mode_signs(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, int]:
    """Flip each Strut row that points opposite to OpenSees's row.

    Each row of an eigen recorder file is one mode shape, and a mode shape is
    only defined up to its sign: v and -v are the same mode. Signs between the
    values in a row are kept, so a wrong shape still shows up.
    """
    n = min(len(a), len(b))
    flip = np.einsum("ij,ij->i", np.nan_to_num(a[:n]), np.nan_to_num(b[:n])) < 0
    b = b.copy()
    b[:n][flip] *= -1
    return b, int(flip.sum())


def compare_outputs(example_dir: Path, ref: Path, test: Path) -> list[FileDiff]:
    """Compare every recorder file OpenSees wrote with Strut's copy.

    max_rel is the largest difference anywhere in the file divided by the
    largest magnitude in the OpenSees file (the same "normalized error" Strut's
    own parity tests use). Values that are round-off noise in one engine, like
    1e-14 vs 1e-9 for a fixed support, then do not count as big errors.
    OpenSees writes 6 significant digits by default, so expect about 1e-6.
    """
    diffs = []
    eigen_files = eigen_recorder_files(example_dir)
    ref_files = output_files(example_dir, ref)
    test_files = set(output_files(example_dir, test)) - STRUT_META
    matched = set()
    for name in ref_files:
        a = load_recorder(ref / name)
        if a is None:
            continue
        other, note = find_strut_file(name, test_files)
        if other is None:
            diffs.append(FileDiff(name, (len(a), 0), missing=True))
            continue
        matched.add(other)
        b = load_recorder(test / other)
        if b is None:
            diffs.append(FileDiff(name, (len(a), 0), note="Strut file is not numeric"))
            continue
        d = FileDiff(name, (len(a), len(b)))
        if a.size and b.size:
            a, b, col_note = align(a, b)
            note = "; ".join(n for n in (note, col_note) if n)
        if any(fnmatch.fnmatch(name, pat) for pat in eigen_files):
            d.mode_shapes = True
            if a.shape[1:] == b.shape[1:] and a.size:
                b, flipped = match_mode_signs(a, b)
                if flipped:
                    sign_note = f"{flipped} mode shape(s) have the opposite sign in Strut; compared up to sign"
                    note = "; ".join(n for n in (note, sign_note) if n)
        if a.shape[1:] != b.shape[1:]:
            d.note = f"different column count ({a.shape[1]} vs {b.shape[1]})"
        elif a.size == 0:
            d.max_abs = d.max_rel = 0.0
        else:
            n = min(len(a), len(b))
            delta = np.abs(a[:n] - b[:n])
            d.peak = peak = float(np.nanmax(np.abs(a[:n])))
            d.max_abs = float(np.nanmax(delta))
            d.max_rel = d.max_abs / peak if peak > 0 else d.max_abs
            if len(a) != len(b):
                d.note = f"different row count ({len(a)} vs {len(b)})"
        d.warning = note
        diffs.append(d)
    for name in sorted(test_files - matched):
        if load_recorder(test / name) is not None:
            diffs.append(FileDiff(name, (0, 0), note="only written by Strut"))
    return diffs


# ---------------------------------------------------------------- plotting


def looks_like_time(col: np.ndarray) -> bool:
    col = col[np.isfinite(col)]
    return len(col) > 2 and bool(np.all(np.diff(col) >= 0)) and col[-1] > col[0]


def overlay_figure(name: str, a: np.ndarray, b: np.ndarray | None, max_cols=6):
    """One panel per column: OpenSees solid, Strut dashed. Column 1 is x if it looks like time."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    if a.ndim != 2 or a.shape[0] < 2:
        return None
    has_x = a.shape[1] > 1 and looks_like_time(a[:, 0])
    cols = list(range(1 if has_x else 0, a.shape[1]))[:max_cols]
    fig, axes = plt.subplots(
        len(cols), 1, figsize=(8, 2.2 * len(cols) + 0.6), sharex=True
    )
    axes = np.atleast_1d(axes)
    for ax, c in zip(axes, cols):
        xa = a[:, 0] if has_x else np.arange(len(a))
        ax.plot(xa, a[:, c], lw=2.2, color="#4a7ab8", label="OpenSees")
        if b is not None and b.ndim == 2 and b.shape[1] > c:
            xb = b[:, 0] if has_x else np.arange(len(b))
            ax.plot(xb, b[:, c], lw=1.2, ls="--", color="#d1603d", label="Strut")
        ax.set_ylabel(f"col {c + 1}")
        ax.grid(alpha=0.3)
    axes[0].legend(loc="best", fontsize=8)
    title = name
    if a.shape[1] - (1 if has_x else 0) > max_cols:
        title += f"  (first {max_cols} of {a.shape[1]} columns)"
    axes[0].set_title(title)
    axes[-1].set_xlabel("col 1 (time / pseudo-time)" if has_x else "row")
    fig.tight_layout()
    return fig


def plot_all(out_root: Path, diffs: list[FileDiff], pdf=None) -> list[Path]:
    """Save an overlay PNG per recorder file in plots/, and add each to pdf if given."""
    import matplotlib.pyplot as plt

    made = []
    strut_dir = out_root / "strut"
    strut_files = {str(p.relative_to(strut_dir)) for p in strut_dir.rglob("*")}
    for d in diffs:
        sa = out_root / "opensees" / d.name
        if not sa.exists():
            continue
        a = load_recorder(sa)
        if a is None:
            continue
        other, _ = find_strut_file(d.name, strut_files)
        b = load_recorder(strut_dir / other) if other else None
        if b is not None and b.size and a.shape[1] == b.shape[1] + 1:
            n = min(len(a), len(b))
            b = np.column_stack([a[:n, 0], b[:n]])  # borrow OpenSees time for x
        if d.mode_shapes and b is not None and a.shape[1:] == b.shape[1:]:
            b, _ = match_mode_signs(a, b)
        fig = overlay_figure(d.name, a, b)
        if fig is None:
            continue
        dest = out_root / "plots" / (d.name.replace("/", "__") + ".png")
        dest.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(dest, dpi=110)
        if pdf is not None:
            pdf.savefig(fig)
        plt.close(fig)
        made.append(dest)
    return made
