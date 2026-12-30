"""Per-run directories under the temp dir (Qt-free)."""

import os
import re
from datetime import datetime

from supsisim.const import TMPDIR

RUNS_BASE = os.path.join(TMPDIR, "pysimCoder")


def newRunDir(diagram, base=RUNS_BASE, now=None):
    """Create and return <base>/<diagram>_<YYYYmmdd-HHMMSS>[-N]."""
    now = now or datetime.now()
    name = "%s_%s" % (diagram, now.strftime("%Y%m%d-%H%M%S"))
    os.makedirs(base, exist_ok=True)
    path = os.path.join(base, name)
    n = 1
    while True:
        try:
            os.mkdir(path)
            return path
        except FileExistsError:
            n += 1
            path = os.path.join(base, "%s-%d" % (name, n))


def newestRunDir(diagram, base=RUNS_BASE):
    """Newest (by mtime) directory named <diagram>_<YYYYmmdd-HHMMSS>[-N]
    (exactly the names newRunDir creates), or None."""
    try:
        names = os.listdir(base)
    except OSError:
        return None
    pat = re.compile(re.escape(diagram) + r"_\d{8}-\d{6}(-\d+)?")
    best, bestTime = None, None
    for n in names:
        p = os.path.join(base, n)
        if pat.fullmatch(n) and os.path.isdir(p):
            t = os.path.getmtime(p)
            if bestTime is None or t > bestTime:
                best, bestTime = p, t
    return best
