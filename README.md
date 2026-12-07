# Strut playground

[Strut](https://github.com/NathanaelRea/Strut) is a new finite element engine that runs OpenSees Tcl scripts unchanged and works as a drop-in replacement for OpenSeesPy. This folder lets you run OpenSees wiki examples on both engines, side by side, and see how the results and run times compare.

- Every example runs on OpenSees 3.8.0 and on the latest Strut (0.1.2 or newer).
- Each recorder file is compared number by number.
- OpenSees and Strut results are plotted on top of each other.

## Getting started on Windows

Strut runs on Linux. On Windows you run it inside **WSL** (Windows Subsystem for Linux), which is a Linux system that runs inside Windows. You only do the setup once.

*Already on Linux? Skip to step 2. macOS is not supported.*

### 1. Install WSL and Ubuntu

Right-click the Start button, choose **Terminal (Admin)** or **PowerShell (Admin)**, and run:

```powershell
wsl --install
```

Restart the computer when it asks. Then open **Ubuntu** from the Start menu. The first time, it asks for a Linux user name and password. These are separate from your Windows login. Pick anything you'll remember; you need the password for `sudo` below.

Check that you got WSL version 2. In PowerShell:

```powershell
wsl -l -v
```

The `VERSION` column should say `2`. If it says `1`, run `wsl --set-version Ubuntu 2`.

Strut needs a CPU with AVX2, which almost every CPU from 2015 or later has. To check, run this in the Ubuntu window. It should print `avx2`:

```bash
grep -o avx2 /proc/cpuinfo | head -1
```

### 2. Install git and curl

Run every command from here on in the **Ubuntu** window, not PowerShell:

```bash
sudo apt update && sudo apt install -y git curl
```

### 3. Install uv

[uv](https://docs.astral.sh/uv/) installs Python and this project's packages for you. You don't need to install Python yourself, and it won't touch any Python you already have.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
source $HOME/.local/bin/env
```

### 4. Get the playground

Clone it into your Linux home folder (`~`), not into `/mnt/c/...`. Linux reads files on the Windows drive very slowly.

```bash
cd ~
git clone https://github.com/NathanaelRea/strut-playground.git
cd strut-playground
```

### 5. Install Strut and run it

```bash
uv tool install strut-fea
strut mvp.tcl
```

The first command installs the `strut` command, along with a Python for it to use, in about a minute. You can then run `strut` from any folder, the way you'd run `OpenSees`. If the shell says `strut: command not found`, close the Ubuntu window and open a new one so it picks up `~/.local/bin`. Later, `uv tool upgrade strut-fea` moves you to the newest Strut.

[`mvp.tcl`](mvp.tcl) is about the smallest OpenSees model there is: a cantilever column pushed sideways at the top. Strut prints `tip displacement: 1.98620689655... in (expected 1.98621)` and writes the recorder file to `mvp/mvp.out`. Without `--output DIR`, Strut puts output in a folder named after the script. That's Strut working. `strut your_model.tcl` runs any OpenSees Tcl script the same way.

### 6. Compare with OpenSees

Set up the rest of the playground once, then compare:

```bash
uv run setup_playground.py
OpenSees mvp.tcl
uv run compare.py mvp.tcl
uv run compare.py examples/tcl/rc-pushover/RCFramePushover.tcl
```

`setup_playground.py` takes a minute or two. It downloads OpenSees 3.8.0 and the ground motion records the examples use. Nothing is installed system-wide and no admin rights are needed. OpenSees goes into `~/.cache/strut/`, and an `OpenSees` command goes into `~/.local/bin` next to `strut`, so `OpenSees mvp.tcl` prints the same tip displacement. If you already have an `OpenSees` there, setup leaves it alone; to have the playground use yours, set `OPENSEES_BIN=/path/to/OpenSees`.

The playground has its own copy of Strut for these comparisons, separate from the `strut` command above. To move it to a newer Strut: `uv lock --upgrade-package strut-fea`.

### Seeing the files from Windows

Inside the Ubuntu window, from the `strut-playground` folder:

- `explorer.exe .` opens the folder in Windows Explorer. The plots are PNG files under `runs/`.
- `code .` opens it in VS Code, if you have VS Code and its **WSL** extension.

In Explorer you'll also find it under **Linux → Ubuntu → home → *your name* → strut-playground**.

## What a comparison looks like

```
$ uv run compare.py examples/tcl/rc-pushover/RCFramePushover.tcl

examples/tcl/rc-pushover/RCFramePushover.tcl  ->  runs/tcl/rc-pushover/
  opensees     0.043 s   ok
  strut        0.047 s   ok
  speedup        0.9x  (wall clock incl. startup)

  recorder file         rows  max abs err  max rel err
  ele32.out           3/3      4.4e-03      6.6e-07  ok
  node32.out      151/151      5.0e-05      3.3e-06  ok

  2/2 files match to 0.0001 relative (rows = OpenSees/Strut)
  plots:  runs/tcl/rc-pushover/plots/  (2 png)
  report: runs/tcl/rc-pushover/report.pdf
```

Here is what `compare.py` does:

1. It copies the script's folder to `runs/<example>/opensees/` and to `runs/<example>/strut/`.
2. It runs the script in each copy: `OpenSees script.tcl` in one, and `strut script.tcl` in the other. Recorder files land next to the script, as they do when you run it by hand. Each engine's screen output goes to `runs/<example>/opensees.log` and `strut.log`.
3. It finds every file that OpenSees wrote and compares it with Strut's copy.
4. It saves one overlay plot per file in `runs/<example>/plots/`. OpenSees is the solid blue line and Strut is the dashed orange line.
5. It puts everything in one PDF, `runs/<example>/report.pdf`: the comparison table first, then every plot. If an engine failed, the last lines of its output are included.

How to read the columns:

| Column | Meaning |
| --- | --- |
| rows | Number of lines in the OpenSees file and in the Strut file. If they differ, one engine stopped early. |
| max abs err | The largest difference between any two matching numbers, in the model's units. |
| max rel err | That difference divided by the largest value in the OpenSees file. `1e-6` means the curves agree to one part in a million of the peak response. |
| ok / DIFF / MISSING | `ok` means `max rel err` is at most `--tol` (default `1e-4`). `MISSING` means OpenSees wrote the file and Strut didn't. |

OpenSees writes recorders with 6 significant digits by default, so errors around `1e-6` are just the rounding in its files.

## The examples

All of them come from the [OpenSees wiki](https://opensees.berkeley.edu/wiki/index.php/Examples) or the [OpenSeesPy documentation](https://openseespydoc.readthedocs.io/en/latest/src/examples.html).

| Folder | What it is |
| --- | --- |
| `tcl/truss` | Basic truss example: 3 elastic trusses, static load |
| `tcl/elastic-frame` | Elastic portal frame: gravity, lateral load and eigen |
| `tcl/two-story-eigen` | Eigen analysis of a two-storey, one-bay frame |
| `tcl/moment-curvature` | Moment-curvature analysis of an RC fiber section |
| `tcl/cantilever-earthquake` | Example 1a: 2D elastic cantilever column under ground motion |
| `tcl/rc-gravity` | RC portal frame, force-based fiber elements, gravity |
| `tcl/rc-pushover` | The same frame, gravity and then a pushover |
| `tcl/rc-earthquake` | The same frame, gravity and then the Northridge ARL360 record |
| `tcl/nonlinear-cantilever` | Example 2b: cantilever with an inelastic (Steel01 moment) section. Two scripts in one folder: a pushover and an earthquake |
| `tcl/3d-frame-pushover` | Example 8: generic 3D RC frame (2 stories, 2x2 bays), fiber sections, rigid diaphragms, 3,370-step pushover |
| `py/truss` | OpenSeesPy elastic truss |
| `py/rc-gravity` | OpenSeesPy RC frame gravity |
| `py/rc-pushover` | OpenSeesPy RC frame pushover |
| `py/rc-earthquake` | OpenSeesPy RC frame earthquake (El Centro) |

Run one:

```bash
uv run compare.py examples/tcl/3d-frame-pushover/run_pushover.tcl
uv run compare.py examples/py/rc-earthquake/RCFrameEarthquake.py
```

Run them all and get a summary table (also saved to `runs/summary.md`):

```bash
uv run run_all.py
```

This also combines every example's report into a single **`runs/report.pdf`**:

- **Page 1** is the summary table, with the page where each example starts.
- **Then come two sections:** the Tcl examples and the OpenSeesPy examples. Each example has its comparison table followed by its plots.
- **The PDF opens with bookmarks showing,** so you can jump to any section or example. All the examples together come to about 65 pages.

To open it in your Windows PDF viewer: `explorer.exe "$(wslpath -w runs/report.pdf)"`.

Here is what `run_all.py --repeat 3` printed on a 16-core desktop (AMD Ryzen 7 9800X3D):

| example | result | OpenSees s | Strut s | speedup | worst rel err |
|---|---|---|---|---|---|
| tcl/3d-frame-pushover/run_pushover.tcl | 10/11 files match | 7.871 | 2.071 | 3.8x | 5.3e-03 |
| tcl/cantilever-earthquake/Ex1a.Canti2D.EQ.modif.tcl | 4/4 files match | 0.024 | 0.045 | 0.5x | 3.9e-06 |
| tcl/elastic-frame/ElasticFrame.tcl | 2/2 files match | 0.006 | 0.035 | 0.2x | 3.1e-06 |
| tcl/moment-curvature/MomentCurvature.tcl | 1/1 files match | 0.007 | 0.034 | 0.2x | 1.0e-06 |
| tcl/nonlinear-cantilever/Ex2b.Canti2D.InelasticSection.EQ.tcl | 9/9 files match | 0.014 | 0.041 | 0.3x | 2.5e-08 |
| tcl/nonlinear-cantilever/Ex2b.Canti2D.InelasticSection.Push.tcl | 9/9 files match | 0.007 | 0.032 | 0.2x | 3.1e-06 |
| tcl/rc-earthquake/RCFrameEarthquake.tcl | 4/4 files match | 0.136 | 0.157 | 0.9x | 9.9e-07 |
| tcl/rc-gravity/RCFrameGravity.tcl | ran (no recorders) | 0.006 | 0.031 | 0.2x | - |
| tcl/rc-pushover/RCFramePushover.tcl | 2/2 files match | 0.042 | 0.046 | 0.9x | 3.3e-06 |
| tcl/truss/Truss.tcl | 3/3 files match | 0.006 | 0.032 | 0.2x | 1.1e-06 |
| tcl/two-story-eigen/EigenAnal_twoStoreyFrame1.tcl | 3/3 files match | 0.006 | 0.032 | 0.2x | 1.5e-14 |
| py/rc-earthquake/RCFrameEarthquake.py | 3/3 files match | 0.527 | 0.334 | 1.6x | 0.0e+00 |
| py/rc-gravity/RCFrameGravity.py | 1/1 files match | 0.152 | 0.033 | 4.6x | 6.0e-18 |
| py/rc-pushover/RCFramePushOver.py | 1/1 files match | 0.778 | 0.132 | 5.9x | 0.0e+00 |
| py/truss/ElasticTruss.py | 2/2 files match | 0.322 | 0.213 | 1.5x | 0.0e+00 |

How to read this table:

- **The Tcl wiki examples are tiny.** OpenSees finishes them in about 10 ms, and Strut spends about 30 ms just starting up, so Strut is "slower" on them. The 3D frame pushover is the first example big enough for the solver time to matter. Strut's gains grow with model size; see the benchmarks in the [Strut README](https://github.com/NathanaelRea/Strut#readme).
- **The OpenSeesPy times include starting Python and importing the module,** which takes a few tenths of a second for either engine.
- **Eigen examples:** some mode shapes come out with the opposite sign in Strut. A mode shape is only defined up to its sign, so `compare.py` compares eigen recorder files one mode (row) at a time, flipping Strut's mode when it points the other way, and notes how many it flipped. The signs between nodes within a mode are still compared, so a wrong shape still fails.
- **3D frame, 10/11:** the file that differs is `ForceEle1sec1.out`, the section forces at the pinned base of the first column. The base bending moment there is 0.006 kip-in in OpenSees and 0.4 in Strut, against a peak of 12,000 kip-in in the same element. Both engines put it near zero, and the exact number depends on the convergence test tolerance, not on the model. Every other response, including roof displacement, drift, base reactions and fiber stress-strain, agrees to 1e-4 of the peak or better.

Timing tips:

- Use `--repeat 3` to report the median of three runs. A busy computer skews single runs.
- Times are wall clock for the whole process, including startup and file writing, which is what you wait for.
- OpenSees runs with `OPENBLAS_NUM_THREADS=1`. Without it, OpenBLAS starts a thread per core and the 3D frame took 131 s instead of 8 s.
- `--threads N` sets how many threads Strut uses (`STRUT_THREADS`).

## Adding your own examples

Make a folder under `examples/tcl/` (or `examples/py/` for OpenSeesPy) and put the model in it, with everything it reads: sourced files, ground motions and so on. That's all. `run_all.py` finds it the next time it runs, and it shows up in the summary table and as its own section in `runs/report.pdf`.

```
examples/tcl/my-frame/
    MyFrame.tcl          <- run by run_all.py
    LibUnits.tcl         <- sourced by MyFrame.tcl, so not run on its own
    ElCentro.at2         <- data, copied along with the scripts
```

You can also run just that example:

```bash
uv run compare.py examples/tcl/my-frame/MyFrame.tcl
```

How `run_all.py` decides what to run:

- **Each folder is an example.** For every run, the whole folder is copied to `runs/tcl/my-frame/opensees/` and `.../strut/`, so the script finds its files just as it would on your machine.
- **Entry scripts.** A `.tcl` or `.py` file is a helper if another script in the same folder mentions it, through `source LibUnits.tcl`, `import ReadRecord`, or a data file like `-filePath A10000.tcl`. Every other script runs. When a folder has several entry scripts, each one runs separately and gets its own `runs/.../<script name>/` folder, as with `nonlinear-cantilever`.
- **Leaving things out.** Start a file name with `_` (`_scratch.tcl`) to keep it from running. Start a folder name with `_` or `.` to skip the whole folder.
- **Loose scripts** dropped straight into `examples/tcl/` or `examples/py/` also run. Each one gets its own run folder, and only the files next to it are copied, not the other examples' folders. A folder is still tidier.

Your models don't have to live in the playground. Give `run_all.py` any folders, and it finds the entry scripts in them and their subfolders the same way:

```bash
uv run run_all.py ~/work/models
uv run run_all.py ~/work/models/frame-a ~/work/models/frame-b
```

Results go to `runs/<script name>/` and the combined report to `runs/report.pdf`, as usual. Running `run_all.py` with folders reports only those folders.

Most wiki scripts from before OpenSees 3.8.0 need small fixes to run on it. See [Changes made to the examples](#changes-made-to-the-examples) for the ones we hit. If OpenSees fails, the summary says `OpenSees failed` and the end of its output is in the report.

## Your own models

### Tcl

Run Strut directly, the same way you run OpenSees:

```bash
strut MyModel.tcl
```

Recorder output goes to a `MyModel/` folder next to the script. Use `--output <folder>` to choose a different one.

To compare against OpenSees, point `compare.py` at your script. It copies the script's whole folder, so sourced files and ground motions are found:

```bash
uv run compare.py ~/work/my-frame/MyModel.tcl
uv run compare.py ~/work/my-frame/MyModel.tcl --engine strut   # just Strut
```

Results go to `runs/MyModel/`.

### OpenSeesPy

Change one line in your script:

```diff
- import openseespy.opensees as ops
+ import strut.opensees as ops
```

Then run it with `uv run python MyModel.py`.

`compare.py` does this for you without editing the file. It runs your script once with OpenSeesPy, then again with `openseespy.opensees` pointed at `strut.opensees`. See `tools/run_py.py`.

```bash
uv run compare.py ~/work/my-frame/MyModel.py
```

When a script uses a command Strut doesn't support, Strut stops with an error that names the command. It never skips the command silently. The error is in `runs/<example>/strut.log`.

## Plotting

`compare.py` already saves an overlay plot for every recorder file. For a specific plot, use `plot.py`:

```bash
# list the recorder files of a run
uv run plot.py runs/tcl/rc-pushover

# pushover curve: load factor (col 1) against roof displacement (col 2)
uv run plot.py runs/tcl/rc-pushover node32.out --x 2 --y 1

# any recorder file on its own
uv run plot.py runs/tcl/rc-earthquake/strut/disp.out --y 1 4
```

Columns are counted from 1, in the order they appear in the recorder file. The PNG is saved next to the run and its path is printed.

To work with the data yourself, `tools.common.load_recorder(path)` returns a recorder file as a NumPy array:

```python
from pathlib import Path
from tools.common import load_recorder

os_disp = load_recorder(Path("runs/tcl/rc-earthquake/opensees/disp.out"))
st_disp = load_recorder(Path("runs/tcl/rc-earthquake/strut/disp.out"))
print(
    "peak roof displacement, OpenSees:",
    abs(os_disp[:, 1]).max(),
    " Strut:",
    abs(st_disp[:, 1]).max(),
)
```

Run it with `uv run python your_script.py`. Column 0 is the `-time` column, so column 1 is the roof displacement in both files.

## Known differences in Strut 0.1.2

Strut 0.1.2 fixed every bug the playground found in 0.1.1. These differences are left:

- **Eigenvector signs.** Some mode shapes come out with the opposite sign: mode 1 in `two-story-eigen`, modes 2 to 5 in `elastic-frame`. Either sign is a valid mode shape, and `compare.py` compares them up to sign (see above), but a plain diff of the files or your own plots will show them flipped.
- **3D frame base moment.** See the 3D frame note above.
- **Strut accepts some syntax that OpenSees 3.8.0 rejects,** such as the inline `-accel "Series -dt ..."`. A script can run in Strut and fail in OpenSees, which is why the comparison is worth running.
- **Strut writes recorders at full precision** (`0.16666666666666666`), where OpenSees writes 6 significant digits (`0.166667`). That rounding is why errors around `1e-6` are normal.
- **Strut adds three files about its own run** to the output folder: `analysis_time_us.txt`, `phase_times_us.json` and `run_progress.json`. `compare.py` ignores them. `phase_times_us.json` breaks Strut's time down into parsing, assembly, solving and output.

[`strut-bugs/`](strut-bugs/README.md) has the details, written as a handoff for fixing them in Strut. The playground still handles the 0.1.1 differences (no `-time` column, renamed files), so it also works if you pin an older Strut.

## Changes made to the examples

The examples are unchanged from the wiki and the OpenSeesPy docs except for these edits. Each one is marked with a `playground:` comment in the file.

- `tcl/rc-earthquake/RCFrameEarthquake.tcl` had a non-breaking space in `if {$ok != 0}`. Tcl 8.6 rejects it, so both engines failed.
- `tcl/cantilever-earthquake`: the script creates `data/` but the recorders write to `Data/`. That works on Windows but not on Linux, where file names are case-sensitive.
- `tcl/3d-frame-pushover`:
  - OpenSees 3.8.0 needs `-GJ` on a 3D `section fiberSec`. `-GJ 1.0e-10` matches what older versions used, and the build script adds the real torsional stiffness with `section Aggregator`.
  - The two `recorder plot` windows are commented out.
  - `run_pushover.tcl` sources the build file and then the analysis file, which is how the wiki says to run them.
- `tcl/nonlinear-cantilever`:
  - The pushover applied 6 load values to a 3-DOF node, so OpenSees stopped at the first pushover step. It now applies 3.
  - The earthquake defined its record inline as `-accel "Series -dt ..."`, which OpenSees 3.8.0 rejects. It's now a tagged `timeSeries Path`.
  - The record `BM68elc.acc` is downloaded by `setup_playground.py`.
- `py/*`: added a few `recorder(...)` calls, matching the Tcl versions, so there's output to compare. Plot windows are turned off with `MPLBACKEND=Agg`.

## Files

```
mvp.tcl               the smallest model: `strut mvp.tcl`
setup_playground.py   one-time setup: OpenSees 3.8.0 and the ground motions
compare.py            run one model on both engines, compare, write report.pdf
run_all.py            run every example, print a summary, write runs/report.pdf
plot.py               plot recorder files, OpenSees vs Strut
tools/common.py       running, comparing and plotting helpers
tools/report.py       PDF pages and the combined, bookmarked report
tools/run_py.py       runs an OpenSeesPy script on openseespy or strut.opensees
tools/opensees_install.py  installs OpenSees from conda-forge (pinned, checksummed)
examples/tcl, examples/py  the example models
strut-bugs/           open differences from OpenSees (handoff for Strut fixes)
runs/                 everything the scripts write (safe to delete)
```

To use an OpenSees you already have, set `OPENSEES_BIN=/path/to/OpenSees`.

## Caveats

Strut is new and has not yet been used on a real design or research project. Check it against OpenSees on your own models before you rely on it. That's what `compare.py` is for. Found a difference? Open an issue on the [Strut repo](https://github.com/NathanaelRea/Strut/issues) and include the script.

## Credits and licenses

The OpenSees examples are by the OpenSees developers, Silvia Mazzoni and Frank McKenna, and are covered by the OpenSees license in [COPYRIGHT.md](COPYRIGHT.md). The OpenSeesPy examples are by Minjie Zhu and are covered by [examples/py/LICENSE.OpenSeesPyDoc](examples/py/LICENSE.OpenSeesPyDoc). The ground motion records are downloaded from their original sources by `setup_playground.py` rather than stored here: ARL360 and El Centro come from the OpenSees repository, and A10000 from the OpenSees wiki.
