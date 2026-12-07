"""Run an unchanged OpenSeesPy script on OpenSeesPy or on Strut.

    python tools/run_py.py strut MyModel.py

For Strut, `openseespy.opensees` is pointed at `strut.opensees` before the
script runs, so `import openseespy.opensees as ops` and
`from openseespy.opensees import *` both get Strut. This is the same as
changing the import line yourself.
"""

import runpy
import sys
from pathlib import Path

engine, script = sys.argv[1], Path(sys.argv[2]).resolve()
if engine == "strut":
    import strut.opensees

    sys.modules["openseespy.opensees"] = strut.opensees
sys.path.insert(0, str(script.parent))
sys.argv = [str(script)]
runpy.run_path(str(script), run_name="__main__")
