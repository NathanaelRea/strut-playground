# Strut vs OpenSees: open differences

These are the differences between Strut and OpenSees 3.8.0 still left after running the OpenSees wiki examples in [strut-playground](../README.md) on `strut-fea` 0.1.2. Hand this file to an agent working in the Strut repo. Follow the Strut repo's `AGENTS.md`: match OpenSees exactly, even where its behaviour looks like a bug, and inspect `docs/agent-reference/OpenSees/` before implementing anything.

Strut 0.1.2 fixed everything the playground found in 0.1.1: the Aggregator that never yielded, two crashes, the eigen recorder, the missing `-time` columns, renamed recorder files, Tcl file output in live mode, `nodeReaction` after a reaction recorder, recorders for missing elements, and scripts with no analysis.

What's left is one difference in mode shapes and four policy questions. Ask the maintainer before changing behaviour for any of the questions.

## 1. Eigenvector signs differ from OpenSees

An eigenvector is only defined up to its sign, so both answers are valid mode shapes. But the Strut repo's goal is exact parity, and a flipped sign shows up in a plain diff and in any plot of the mode shapes.

- `examples/tcl/two-story-eigen/EigenAnal_twoStoreyFrame1.tcl`: `modes/mode1.out` has every value negated in Strut. `mode2.out` matches.
- `examples/tcl/elastic-frame/ElasticFrame.tcl`: `eigenvector.out` has one row per mode. Modes 2 to 5 are negated in Strut and mode 1 matches.

Magnitudes agree to all 6 printed digits, and so do the periods. The playground's `compare.py` now compares eigen recorder files up to sign per mode, so these show as `ok` with a note like `1 mode shape(s) have the opposite sign in Strut`. To reproduce, run either example from the playground and look for that note, or diff the two `eigenvector.out` files directly:

```bash
uv run compare.py examples/tcl/two-story-eigen
uv run compare.py examples/tcl/elastic-frame
```

OpenSees takes whatever sign its eigen solver returns (ARPACK through `SRC/system_of_eqn/eigenSOE/`, for the default `-genBandArpack`), with no normalization of sign. To match it, Strut would have to follow the same solver path, or apply whatever sign convention that path produces in practice. Decide with the maintainer whether exact sign parity is worth it, or whether the parity tests should compare mode shapes up to sign.

## Questions for the maintainer

### Q1. Input that OpenSees 3.8.0 rejects

`09-legacy-syntax-accepted.tcl` in this folder uses `pattern UniformExcitation 2 1 -accel "Series -dt 0.01 -filePath accel.txt -factor 1.0"`.

- **OpenSees 3.8.0:** rejects it with `expected integer but got "-dt"`.
- **Strut 0.1.2:** accepts it and runs, in both staged and live mode.

Strut also accepts a 3D `section fiberSec` without `-GJ`, which OpenSees 3.8.0 rejects. The parity harness rewrites both forms before either engine sees them (`scripts/direct_tcl_dialects.py`), so the tests don't notice. A user, though, can have a script that runs in Strut and fails in OpenSees. Should Strut reject these too?

Run the repro with `check.sh`, which runs a script on OpenSees, Strut staged and Strut `--interactive-tcl`, and prints each one's exit code, output and files:

```bash
P=~/repos/strut-playground/strut-bugs
OPENSEES=$(uv run scripts/setup_opensees.py path) STRUT=$PWD/build/strut/strut $P/check.sh $P/09-legacy-syntax-accepted.tcl
```

### Q2. Recorder precision

OpenSees writes recorder values with 6 significant digits by default (`int precision = 6` in `SRC/recorder/TclRecorderCommands.cpp`), and honours `-precision N`. Strut writes full precision, for example `0.16666666666666666` against `0.166667`. Matching OpenSees exactly would mean honouring the same default.

### Q3. Files Strut adds to the output folder

Staged runs write `analysis_time_us.txt`, `phase_times_us.json` and `run_progress.json` into the user's output folder. Live runs don't, and OpenSees writes nothing extra. Should these move behind a flag or into a subfolder?

### Q4. Base section moment under Lagrange constraints

`examples/tcl/3d-frame-pushover/run_pushover.tcl` (wiki Example 8: rigid diaphragms, `constraints Lagrange`, base pinned with `fixY 0.0 1 1 1 0 1 0`) matches in 10 of 11 files. The exception is `Data/ForceEle1sec1.out`, the section forces at the pinned base of column 1. The base moment there is 0.0055 in OpenSees and 0.43 in Strut, against a peak element moment of 12,194. Both are near zero, and the value depends on the convergence test tolerance. Strut's parity notes for this case say the torque is sensitive to the DOF numberer (`tests/validation/opensees_example_ex8_genericframe3d_analyze_static_push/direct_tcl_case.json`). Probably low priority.

## What matches

On 0.1.2, every other recorder file in every playground example agrees with OpenSees to within 1e-4 of the file's peak value, most to the 6 digits OpenSees prints. That covers the four OpenSeesPy examples, and the Tcl truss, moment-curvature, elastic cantilever under ground motion, RC frame gravity, pushover and earthquake, Example 2b (pushover and earthquake), and the 3D frame pushover.

Run `uv run run_all.py` in the playground to see the full picture after a change. It writes `runs/report.pdf`, with OpenSees and Strut overlay plots for every recorder file.
