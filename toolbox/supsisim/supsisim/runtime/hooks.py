"""Generic lookup of block hooks (preRun, onDoubleClick) by function name.

Every rcpBlk/<folder>/<file>.py is imported as module <folder>.<file>, as the
generated tmp.py does. No block names appear here.
"""

import importlib
import os
import sys
import threading

PRE_RUN = "preRun"
ON_DOUBLE_CLICK = "onDoubleClick"


class NoListener(Exception):
    """Raised by a preRun hook that deliberately starts nothing.

    RunSession reports it as a non-fatal problem
    ``<codeName>: no listener (<reason>)`` and continues the run.
    """


class HookRegistry:
    def __init__(self, rcpBlkDir):
        self.rcpBlkDir = rcpBlkDir
        self.errors = []
        self._funcs = {}   # function name -> module
        self._loaded = False
        self._lock = threading.Lock()

    def load(self):
        # Serialised so a concurrent caller waits for the full map instead
        # of seeing a partially filled one.
        with self._lock:
            if self._loaded:
                return
            try:
                self._load()
            finally:
                self._loaded = True

    def _load(self):
        if self.rcpBlkDir not in sys.path:
            sys.path.insert(0, self.rcpBlkDir)
        try:
            folders = sorted(os.listdir(self.rcpBlkDir))
        except OSError as e:
            self.errors.append("%s: %s" % (self.rcpBlkDir, e))
            return
        for folder in folders:
            fdir = os.path.join(self.rcpBlkDir, folder)
            if not os.path.isdir(fdir) or folder.startswith(("_", ".")):
                continue
            for fn in sorted(os.listdir(fdir)):
                if not fn.endswith(".py") or fn.startswith("_"):
                    continue
                modName = "%s.%s" % (folder, fn[:-3])
                try:
                    mod = importlib.import_module(modName)
                except BaseException as e:
                    if isinstance(e, KeyboardInterrupt):
                        raise
                    self.errors.append("%s: %s" % (modName, e))
                    continue
                for attr, val in vars(mod).items():
                    if callable(val) and getattr(val, "__module__", None) == modName:
                        self._funcs[attr] = mod

    def has(self, funcName):
        self.load()
        return funcName in self._funcs

    def get(self, funcName, hook):
        self.load()
        mod = self._funcs.get(funcName)
        if mod is None:
            return None
        fn = getattr(mod, hook, None)
        return fn if callable(fn) else None
