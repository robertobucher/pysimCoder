"""Open the unified plotter for a block (called from onDoubleClick hooks)."""

import os
import subprocess
import sys


def plotterArgv(ctx):
    if ctx.inputNames:
        names = list(ctx.inputNames)
    else:
        names = ["u%d" % i for i in range(ctx.nin)]
    follow = []
    if ctx.diagram:
        # Runs live side by side in one base dir; the plotter switches to the
        # newest <diagram>_<timestamp> run as soon as one appears.
        follow = ["--follow", os.path.dirname(ctx.runDir), ctx.diagram,
                  ctx.name]
    return [sys.executable, "-m", "supsisim.plotter", *follow, ctx.dataFile,
            *names]


def openPlotter(ctx, popen=subprocess.Popen):
    """Start the plotter without waiting. Works before the data file exists."""
    import supsisim
    pkgParent = os.path.dirname(os.path.dirname(os.path.abspath(supsisim.__file__)))
    env = dict(os.environ)
    old = env.get("PYTHONPATH")
    env["PYTHONPATH"] = pkgParent + (os.pathsep + old if old else "")
    popen(plotterArgv(ctx), env=env)
