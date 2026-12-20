"""Per-block context resolved by the code generator and read by block hooks.

Qt-free. genCode writes ``context.json`` into the run directory; hooks load
the entry of their block as a BlockContext.
"""

import json
import os
import tempfile
from dataclasses import dataclass, field

import numpy

CTX_PLACEHOLDER = "$pysimctx$"
CONTEXT_FILE = "context.json"


@dataclass
class BlockContext:
    name: str
    nin: int
    nout: int
    inputNames: list
    Ts: float
    params: list = field(default_factory=list)
    runDir: str = ""
    diagram: str = ""   # set by the editor so viewers can follow new runs

    @property
    def dataFile(self):
        return os.path.join(self.runDir, self.name + ".txt")

    def param(self, name):
        """Value of the parameter called ``name`` (whitespace ignored)."""
        wanted = name.strip()
        for p in self.params:
            if p["name"].strip() == wanted:
                return p["value"]
        raise KeyError(name)


def inputNames(blocks):
    """Map block name -> names of the signals feeding its inputs."""
    sources = {}
    for b in blocks:
        outs = [int(n) for n in b.pout]
        for k, node in enumerate(outs, 1):
            sources[node] = b.name if len(outs) <= 1 else "%s:%d" % (b.name, k)
    result = {}
    for b in blocks:
        result[b.name] = [sources.get(int(n), "u%d" % i)
                          for i, n in enumerate(b.pin)]
    return result


def ctxString(name, names):
    return " ".join([name, *names])


def resolveCtxPlaceholders(blocks):
    names = inputNames(blocks)
    for b in blocks:
        for p in b.params_list:
            if p.type == p.Type.STR and p.value == CTX_PLACEHOLDER:
                p.value = ctxString(b.name, names[b.name])


def _jsonable(value):
    if isinstance(value, numpy.ndarray):
        return value.tolist()
    if isinstance(value, numpy.generic):
        return value.item()
    if isinstance(value, (list, tuple)):
        return [_jsonable(v) for v in value]
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    return str(value)


def writeContextFile(runDir, blocks, Ts):
    names = inputNames(blocks)
    data = {"Ts": Ts, "blocks": {}}
    for b in blocks:
        data["blocks"][b.name] = {
            "nin": len(b.pin),
            "nout": len(b.pout),
            "inputNames": names[b.name],
            "params": [{"name": p.name, "value": _jsonable(p.value),
                        "type": int(p.type)} for p in b.params_list],
        }
    path = os.path.join(runDir, CONTEXT_FILE)
    # Written to a temp file and renamed so a reader (a double-click during a
    # build) never sees a half-written file.
    fd, tmp = tempfile.mkstemp(prefix=".context-", suffix=".tmp", dir=runDir)
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return path


def loadContexts(runDir):
    path = os.path.join(runDir, CONTEXT_FILE)
    try:
        with open(path) as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    Ts = data.get("Ts", 0.0)
    return {name: BlockContext(name, b["nin"], b["nout"], b["inputNames"],
                               Ts, b["params"], runDir)
            for name, b in data["blocks"].items()}


def contextForBlock(runDir, name):
    ctx = loadContexts(runDir).get(name)
    if ctx is None:
        ctx = BlockContext(name, 0, 0, [], 0.0, [], runDir)
    return ctx
