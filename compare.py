"""Run one OpenSees model on OpenSees and on Strut, then compare results and timing.

    uv run compare.py examples/tcl/rc-pushover/RCFramePushover.tcl
    uv run compare.py examples/py/rc-earthquake/RCFrameEarthquake.py --repeat 3
    uv run compare.py path/to/your_model.tcl --engine strut
    uv run compare.py examples/tcl/nonlinear-cantilever   # every script in a folder

Works with Tcl scripts (OpenSees vs `strut`) and OpenSeesPy scripts
(openseespy vs strut.opensees). Your script is not modified: each engine runs
in its own copy of the script's folder under runs/.

Writes runs/<example>/report.pdf: this summary, then one overlay plot per
recorder file (also saved as PNGs in runs/<example>/plots/).
"""

from __future__ import annotations

import argparse
import math
import os
from pathlib import Path

from tools.common import (
    ENGINES,
    RUNS,
    compare_outputs,
    discover_examples,
    plot_all,
    run_dir_for,
    run_engine,
)
from tools.report import PdfPages, text_pages

LOG_TAIL = 25  # lines of a failed run's output to put in the report


def fmt_err(x: float) -> str:
    return "-" if math.isnan(x) else f"{x:.1e}"


def compare(script: Path, engines=ENGINES, repeat=1, tol=1e-4, plots=True, quiet=False):
    """Run the script, print the comparison, write report.pdf, and return a summary dict."""
    lines: list[str] = []

    def say(text: str = "") -> None:
        lines.append(text)
        if not quiet:
            print(text, flush=True)

    out_root = run_dir_for(script)
    out_root.mkdir(parents=True, exist_ok=True)
    rel_out = os.path.relpath(out_root)
    if not quiet:
        print(f"\n{script}  ->  {rel_out}/")

    runs = {}
    for engine in engines:
        run = run_engine(engine, script, out_root, repeat)
        runs[engine] = run
        status = (
            "ok"
            if run.ok
            else f"FAILED (exit {run.returncode}, see {rel_out}/{engine}.log)"
        )
        times = ", ".join(f"{t:.3f}" for t in run.times)
        say(
            f"  {engine:<9} {run.seconds:8.3f} s   {status}"
            + (f"   [{times}]" if repeat > 1 else "")
        )

    summary = {
        "script": str(script),
        "out_root": out_root,
        "runs": runs,
        "diffs": [],
        "speedup": float("nan"),
        "report": None,
    }
    diffs = []
    if set(engines) == set(ENGINES):
        os_run, st_run = runs["opensees"], runs["strut"]
        if os_run.ok and st_run.ok:
            summary["speedup"] = os_run.seconds / st_run.seconds
            say(f"  speedup   {summary['speedup']:8.1f}x  (wall clock incl. startup)")
        if os_run.ok:
            diffs = compare_outputs(
                script.resolve().parent, os_run.workdir, st_run.workdir
            )
            summary["diffs"] = diffs
            print_diffs(diffs, tol, say)

    for run in runs.values():
        if not run.ok:
            say(f"\n  Last lines of the {run.engine} output:")
            for line in run.log.rstrip().splitlines()[-LOG_TAIL:]:
                say(f"    {line}")

    report = out_root / "report.pdf"
    with PdfPages(report) as pdf:
        text_pages(
            pdf, Path(os.path.relpath(out_root, RUNS)).as_posix(), lines, str(script)
        )
        made = plot_all(out_root, diffs, pdf) if plots else []
    summary["report"] = report
    if not quiet:
        if made:
            print(f"  plots:  {os.path.relpath(made[0].parent)}/  ({len(made)} png)")
        print(f"  report: {os.path.relpath(report)}")
    return summary


def print_diffs(diffs, tol, say) -> None:
    if not diffs:
        say("\n  No recorder files to compare (the script writes none).")
        return
    width = max(len(d.name) for d in diffs)
    say(
        f"\n  {'recorder file':<{width}}  {'rows':>11}  {'max abs err':>11}  {'max rel err':>11}"
    )
    for d in diffs:
        mark = "ok  " if d.passed(tol) else ("MISSING" if d.missing else "DIFF")
        rows = f"{d.rows[0]}/{d.rows[1]}"
        say(
            f"  {d.name:<{width}}  {rows:>11}  {fmt_err(d.max_abs):>11}  "
            f"{fmt_err(d.error):>11}  {mark} {d.note}"
        )
        if d.both_zero:
            say(f"  {'':<{width}}  note: all values are below 1e-6 in both engines")
        if d.warning:
            say(f"  {'':<{width}}  note: {d.warning}")
    passed = sum(d.passed(tol) for d in diffs)
    say(
        f"\n  {passed}/{len(diffs)} files match to {tol:g} relative (rows = OpenSees/Strut)"
    )
    if any(d.missing for d in diffs):
        say(
            "  MISSING: OpenSees wrote the file and Strut did not (see README, known differences)"
        )


def main() -> None:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    p.add_argument(
        "script", type=Path, help="a .tcl or .py OpenSees script, or an example folder"
    )
    p.add_argument("--engine", choices=[*ENGINES, "both"], default="both")
    p.add_argument(
        "--repeat", type=int, default=1, help="run N times, report the median"
    )
    p.add_argument(
        "--tol", type=float, default=1e-4, help="relative tolerance for 'ok'"
    )
    p.add_argument("--threads", type=int, help="Strut threads (sets STRUT_THREADS)")
    p.add_argument("--no-plots", action="store_true")
    args = p.parse_args()
    if args.threads:
        os.environ["STRUT_THREADS"] = str(args.threads)
    engines = ENGINES if args.engine == "both" else (args.engine,)
    scripts = (
        discover_examples(args.script.resolve())
        if args.script.is_dir()
        else [args.script]
    )
    if not scripts:
        raise SystemExit(f"No .tcl or .py scripts found in {args.script}")
    for script in scripts:
        compare(script, engines, args.repeat, args.tol, not args.no_plots)


if __name__ == "__main__":
    main()
