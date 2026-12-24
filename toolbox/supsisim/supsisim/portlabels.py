"""
Texts of the small port labels drawn inside multiport blocks.

Qt-free: the GUI asks this module what to write next to each port and
draws it. A side of a block is labelled only if it has more than one port.
Names come from the optional "inNames"/"outNames" lists in the block's
.xblk library definition; without them (or when the port count was changed
by the block's parameters) the ports are numbered 1, 2, 3, ...
"""

import glob
import json
import os

from supsisim import dgmformat

_cache = None


def _names(value):
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return value
    return None


def library_names() -> dict:
    """Map (function, icon) -> (inNames, outNames) from the .xblk library."""
    global _cache
    if _cache is not None:
        return _cache
    found = {}
    for d in dgmformat.library_dirs():
        for fn in glob.glob(os.path.join(d, '**', '*.xblk'), recursive=True):
            try:
                with open(fn, 'r', encoding='utf-8') as f:
                    blk = json.load(f)
                key = (blk['params'].split('|')[0].strip(), blk['icon'])
            except (OSError, ValueError, KeyError, AttributeError, TypeError):
                continue
            if not isinstance(key[1], str):
                continue
            ins, outs = _names(blk.get('inNames')), _names(blk.get('outNames'))
            if ins is not None or outs is not None:
                found[key] = (ins, outs)
    _cache = found
    return found


def labels(n: int, names) -> list | None:
    """Labels of one side with n ports, or None if the side is not labelled."""
    if n <= 1:
        return None
    if names is not None and len(names) == n:
        return list(names)
    return [str(k + 1) for k in range(n)]


def block_labels(params: str, icon: str, inp: int, outp: int) -> tuple:
    """(input labels, output labels) of a library block."""
    key = (str(params).split('|')[0].strip(), icon)
    ins, outs = library_names().get(key, (None, None))
    return labels(inp, ins), labels(outp, outs)


def subsystem_labels(io_names: list, prefix: str, n: int) -> list | None:
    """Labels of a subsystem side: port k shows the IO block named prefix+k."""
    if n <= 1:
        return None
    present = set(io_names)
    return [prefix + str(k + 1) if prefix + str(k + 1) in present else str(k + 1)
            for k in range(n)]
