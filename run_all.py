"""Run every example on OpenSees and Strut and print one summary table.

    uv run run_all.py                       # everything under examples/
    uv run run_all.py --repeat 3            # median of 3 runs each
    uv run run_all.py --only tcl            # just the Tcl examples
    uv run run_all.py examples/tcl/my-frame ~/work/models   # just these folders

Examples are found automatically: every folder under examples/ is one example,
and its entry scripts are the .tcl/.py files no other script in the folder
sources, imports or names. To add one, drop its folder into examples/tcl/ or
examples/py/. See "Adding your own examples" in the README.

The table is also written to runs/summary.md, and every example's report is
combined into runs/report.pdf: a summary page, then one bookmarked section per
example with its comparison table and overlay plots.
"""

from __future__ import annotations

import argparse
import math
import os
from pathlib import Path

from compare import compare
from tools.common import EXAMPLES, RUNS, discover_examples
from tools.report import PdfPages, combine, page_count, table_page

SECTIONS = {".tcl": "Tcl examples (OpenSees vs strut)", ".py": "OpenSeesPy examples"}


def find_scripts(paths: list[Path]) -> list[Path]:
    """Entry scripts under the given folders (default: examples/), Tcl first."""
    found = []
    for path in paths or [EXAMPLES]:
        path = path.expanduser().resolve()
        found += [path] if path.is_file() else discover_examples(path)
    return sorted(set(found), key=lambda p: (p.suffix != ".tcl", str(p)))


def label(script: Path) -> str:
    try:
        return script.relative_to(EXAMPLES).as_posix()
    except ValueError:
        rel = os.path.relpath(script)
        return (
            rel
            if not rel.startswith("..")
            else str(script).replace(str(Path.home()), "~")
        )


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    p.add_argument("--repeat", type=int, default=1)
    p.add_argument("--tol", type=float, default=1e-4)
    p.add_argument("--only", choices=["tcl", "py"])
    p.add_argument(
        "paths", nargs="*", type=Path, help="folders or scripts (default: examples/)"
    )
    args = p.parse_args()

    scripts = find_scripts(args.paths)
    if args.only:
        scripts = [s for s in scripts if s.suffix == "." + args.only]
    if not scripts:
        raise SystemExit("No .tcl or .py scripts found.")
    print(f"Running {len(scripts)} script(s) on OpenSees and Strut\n")

    rows, reports = [], []
    for script in scripts:
        rel = label(script)
        s = compare(script, repeat=args.repeat, tol=args.tol, quiet=True)
        os_run, st_run = s["runs"]["opensees"], s["runs"]["strut"]
        diffs = s["diffs"]
        errs = [d.error for d in diffs if not math.isnan(d.error)]
        if not os_run.ok or not st_run.ok:
            status = "OpenSees failed" if not os_run.ok else "Strut failed"
        elif not diffs:
            status = "ran (no recorders)"
        else:
            n_ok = sum(d.passed(args.tol) for d in diffs)
            status = f"{n_ok}/{len(diffs)} files match"
        row = [
            rel,
            status,
            f"{os_run.seconds:.3f}",
            f"{st_run.seconds:.3f}" if st_run.ok else "-",
            f"{s['speedup']:.1f}x" if not math.isnan(s["speedup"]) else "-",
            f"{max(errs):.1e}" if errs else "-",
        ]
        rows.append(row)
        reports.append((script, rel, s["report"]))
        print("  ".join(row), flush=True)

    head = ["example", "result", "OpenSees s", "Strut s", "speedup", "worst rel err"]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    table = "\n".join(lines)
    RUNS.mkdir(exist_ok=True)
    (RUNS / "summary.md").write_text(table + "\n")
    print("\n" + table)
    print(
        f"\nTolerance {args.tol:g} relative. Details: uv run compare.py examples/<example>"
    )
    print(f"Wrote {os.path.relpath(RUNS / 'summary.md')}")
    write_combined_report(head, rows, reports, args)
    print(f"Wrote {os.path.relpath(RUNS / 'report.pdf')}")


def write_combined_report(head, rows, reports, args) -> None:
    # Page numbers for the summary table: the cover is page 1.
    page, starts = 2, []
    for *_, path in reports:
        starts.append(page)
        page += page_count(path)
    cover = RUNS / ".cover.pdf"
    notes = [
        f"Tolerance {args.tol:g} relative to the largest value in each OpenSees recorder file.",
        f"Times are wall clock including startup, median of {args.repeat} run(s).",
        "Each example's section has its comparison table, then OpenSees (solid) vs Strut",
        "(dashed) for every recorder file. Use the PDF bookmarks to jump between examples.",
    ]
    with PdfPages(cover) as pdf:
        table_page(
            pdf,
            "Strut vs OpenSees",
            ["page", *head],
            [[str(p), *r] for p, r in zip(starts, rows)],
            notes,
        )
    sections = {}
    for script, rel, path in reports:
        name = rel.split("/", 1)[1] if rel.startswith(("tcl/", "py/")) else rel
        sections.setdefault(SECTIONS[script.suffix], []).append((name, path))
    combine(RUNS / "report.pdf", cover, list(sections.items()))
    cover.unlink()


if __name__ == "__main__":
    main()
