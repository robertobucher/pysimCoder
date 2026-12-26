"""
Export a subsystem to its own diagram file and insert a diagram file as a
copy (Qt-free).

An exported file is a normal .dgm (current format, default simulation
settings) holding only the subsystem block, so it can also be opened as a
diagram. Inserting takes the blocks, subsystems and connections of a
(format-upgraded) diagram and never its settings.
"""

import copy
import time

from supsisim.const import DGM_FORMAT_VERSION, VERSION
from supsisim.dgmformat import SIMULATE_DEFAULTS

# the parts of a diagram dict that are inserted; everything else (simulate,
# SHV, updimg, init) belongs to the target diagram
CONTENT_KEYS = ('blocks', 'connections', 'subsystems')


def export_dict(subs: dict) -> dict:
    """Diagram dict containing only the saved subsystem `subs`."""
    return {
        'init': {'code': 'pysimCoder', 'ver': VERSION, 'format': DGM_FORMAT_VERSION,
                 'date': time.strftime("%d.%m.%Y - %H:%M:%S")},
        'simulate': dict(SIMULATE_DEFAULTS),
        'blocks': [],
        'connections': [],
        'subsystems': [copy.deepcopy(subs)],
    }


def insert_dict(d: dict) -> dict:
    """The content of a diagram dict to insert into another diagram."""
    return {k: copy.deepcopy(d.get(k) or []) for k in CONTENT_KEYS}
