"""Plot recorder output. OpenSees is drawn solid and Strut dashed.

Overlay one recorder file from a compare.py run:
    uv run plot.py runs/tcl/rc-pushover node32.out

Pick the columns (1-based, as in the recorder file). Pushover curve, load
factor (col 1, the -time column) against roof displacement (col 2):
    uv run plot.py runs/tcl/rc-pushover node32.out --x 2 --y 1

Plot any recorder file by itself (no comparison):
    uv run plot.py runs/tcl/rc-earthquake/strut/disp.out --y 2 5

compare.py already saves one overlay per recorder file in runs/<example>/plots/.
Strut before 0.1.2 left out the -time column; for such files the OpenSees time
column is borrowed so the columns line up.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from tools.common import find_strut_file, load_recorder


def load_pair(run_dir: Path, name: str):
    a = load_recorder(run_dir / "opensees" / name)
    strut_files = {
        str(p.relative_to(run_dir / "strut"))
        for p in (run_dir / "strut").rglob("*")
        if p.is_file()
    }
    other, _ = find_strut_file(name, strut_files)
    b = load_recorder(run_dir / "strut" / other) if other else None
    if a is not None and b is not None and a.shape[1] == b.shape[1] + 1:
        n = min(len(a), len(b))
        b = np.column_stack([a[:n, 0], b[:n]])  # add OpenSees's time column
    return a, b


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    p.add_argument(
        "path", type=Path, help="a runs/<...>/<example> folder, or one recorder file"
    )
    p.add_argument("file", nargs="?", help="recorder file name inside the run folder")
    p.add_argument("--x", type=int, help="x column (1-based); default: row number")
    p.add_argument(
        "--y", type=int, nargs="+", help="y column(s) (1-based); default: all"
    )
    p.add_argument("--out", type=Path, help="where to save the PNG")
    args = p.parse_args()

    if args.path.is_file():
        series = {"": load_recorder(args.path)}
        title, default_out = args.path.name, args.path.with_suffix(".png")
    else:
        if not args.file:
            names = sorted(
                str(f.relative_to(args.path / "opensees"))
                for f in (args.path / "opensees").rglob("*.out")
            )
            raise SystemExit("Pick a recorder file:\n  " + "\n  ".join(names))
        a, b = load_pair(args.path, args.file)
        series = {"OpenSees": a, "Strut": b}
        title = f"{args.path.name}: {args.file}"
        default_out = args.path / "plots" / (Path(args.file).stem + "_custom.png")

    ref = next(v for v in series.values() if v is not None)
    ys = (
        [c - 1 for c in args.y]
        if args.y
        else [c for c in range(ref.shape[1]) if c + 1 != args.x]
    )
    fig, ax = plt.subplots(figsize=(8, 5))
    styles = {
        "OpenSees": {"lw": 2.2, "color": "#4a7ab8"} if len(ys) == 1 else {"lw": 2.2},
        "Strut": {"lw": 1.2, "ls": "--", "color": "#d1603d"}
        if len(ys) == 1
        else {"lw": 1.2, "ls": "--"},
        "": {"lw": 1.5},
    }
    for label, data in series.items():
        if data is None:
            continue
        x = data[:, args.x - 1] if args.x else np.arange(len(data))
        for c in ys:
            if c < data.shape[1]:
                ax.plot(
                    x, data[:, c], label=f"{label} col {c + 1}".strip(), **styles[label]
                )
    ax.set_xlabel(f"col {args.x}" if args.x else "row")
    ax.set_title(title)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    out = args.out or default_out
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out, dpi=120)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
