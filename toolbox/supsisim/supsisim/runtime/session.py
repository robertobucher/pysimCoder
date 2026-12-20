"""RunSession: Qt-free orchestration of one editor Run (spec section 7)."""

import os
import shutil
import signal
import subprocess
import threading
from dataclasses import dataclass

from supsisim.runtime.context import contextForBlock
from supsisim.runtime.hooks import PRE_RUN, NoListener
from supsisim.runtime.launcher import LocalProcessLauncher, NoLauncher
from supsisim.runtime.rundir import RUNS_BASE, newRunDir

SIM_TEMPLATES = ("sim.tmf", "fmusim.tmf")


def isSimTemplate(template):
    return template in SIM_TEMPLATES


@dataclass
class RunConfig:
    diagram: str
    template: str
    buildCmd: list
    modelArgv: list
    blocks: list            # (codeName, funcName)
    cleanupPaths: list
    baseDir: str = RUNS_BASE


def _defaultFactory(config, sim):
    return LocalProcessLauncher(config.modelArgv) if sim else NoLauncher()


class RunSession:
    def __init__(self, config, registry, onStatus=print, launcherFactory=None):
        self.config = config
        self.registry = registry
        self.onStatus = onStatus
        self.launcherFactory = launcherFactory or _defaultFactory
        self.runDir = None
        self.sim = isSimTemplate(config.template)
        self._lock = threading.Lock()
        self._stopped = False
        self._build = None
        self._launcher = None

    def stop(self):
        with self._lock:
            self._stopped = True
            build = self._build
            launcher = self._launcher
        if build is not None and build.poll() is None:
            self._killBuild(build)
        if launcher is not None:
            try:
                launcher.stop()
            except Exception as e:
                self.onStatus("stop: %s" % e)

    @staticmethod
    def _killBuild(build):
        try:
            if os.name == "nt":
                build.terminate()
                return
            pgid = os.getpgid(build.pid)
            os.killpg(pgid, signal.SIGTERM)
            try:
                build.wait(2.0)
            except subprocess.TimeoutExpired:
                os.killpg(pgid, signal.SIGKILL)
        except OSError:
            pass

    def _isStopped(self):
        with self._lock:
            return self._stopped

    def run(self):
        cfg = self.config
        handles = []
        self.runDir = newRunDir(cfg.diagram, cfg.baseDir)
        env = {"PYSIM_RUN_DIR": self.runDir}
        code = 0
        try:
            with self._lock:
                if self._stopped:
                    return True
                try:
                    self._build = subprocess.Popen(
                        cfg.buildCmd, env=dict(os.environ, **env),
                        start_new_session=(os.name != "nt"))
                except OSError as e:
                    self.onStatus("build: %s" % e)
                    return False
                build = self._build
            rc = build.wait()
            if self._isStopped():
                return True
            if rc != 0:
                self.onStatus("build failed with exit code %d" % rc)
                return False

            for codeName, funcName in cfg.blocks:
                hook = self.registry.get(funcName, PRE_RUN)
                if hook is None:
                    continue
                try:
                    h = hook(contextForBlock(self.runDir, codeName))
                except NoListener as e:
                    self.onStatus("%s: no listener (%s)" % (codeName, e))
                    continue
                except Exception as e:
                    self.onStatus("%s: %s" % (codeName, e))
                    continue
                if h is not None:
                    handles.append(h)

            launcher = self.launcherFactory(cfg, self.sim)
            with self._lock:
                self._launcher = launcher
                stopped = self._stopped
            if stopped:
                launcher.stop()
            try:
                launcher.start(env)
            except OSError as e:
                self.onStatus("model: %s" % e)
                return False
            code = launcher.wait()
            if self._isStopped():
                return True
            if code != 0:
                self.onStatus("model exited with code %d" % code)
            return code == 0
        finally:
            for h in handles:
                try:
                    h.stop()
                except Exception as e:
                    self.onStatus("stopping handle: %s" % e)
            if self.sim:
                for p in cfg.cleanupPaths:
                    try:
                        if os.path.isdir(p) and not os.path.islink(p):
                            shutil.rmtree(p, ignore_errors=True)
                        else:
                            os.remove(p)
                    except FileNotFoundError:
                        pass
                    except OSError as e:
                        self.onStatus("cleanup %s: %s" % (p, e))
