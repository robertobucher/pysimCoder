"""Generic lookup of block hooks (preRun, onDoubleClick) by function name.

Every rcpBlk/<folder>/<file>.py is imported as module <folder>.<file>, as the
generated tmp.py does. No block names appear here.
"""

import importlib
import os
import sys

PRE_RUN = "preRun"
ON_DOUBLE_CLICK = "onDoubleClick"


class HookRegistry:
    def __init__(self, rcpBlkDir):
        self.rcpBlkDir = rcpBlkDir
        self.errors = []
        self._funcs = {}   # function name -> module
        self._loaded = False

    def load(self):
        if self._loaded:
            return
        self._loaded = True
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
        return funcName in self._funcs

    def get(self, funcName, hook):
        mod = self._funcs.get(funcName)
        if mod is None:
            return None
        fn = getattr(mod, hook, None)
        return fn if callable(fn) else None
