"""Text data file written by listeners and tailed by the plotter.

Format: first line ``# time <name0> <name1> ...``, then one line per sample
``time v0 v1 ...`` (single-space separated, ``%.12g``).
"""

import os


def headerLine(names):
    return "# time " + " ".join(names) + "\n" if names else "# time\n"


def formatRow(t, values):
    return " ".join("%.12g" % v for v in (t, *values)) + "\n"


class DataFileWriter:
    def __init__(self, path, names):
        d = os.path.dirname(path)
        if d:
            os.makedirs(d, exist_ok=True)
        self._f = open(path, "w")
        self._f.write(headerLine(names))
        self._f.flush()

    def write(self, t, values):
        self._f.write(formatRow(t, values))

    def flush(self):
        self._f.flush()

    def close(self):
        self._f.close()


class DataFileTail:
    def __init__(self, path):
        self._path = path
        self._offset = 0
        self._header = None

    def header(self):
        return self._header

    def readRows(self):
        try:
            with open(self._path, "rb") as f:
                f.seek(self._offset)
                data = f.read()
        except OSError:
            return []
        end = data.rfind(b"\n")
        if end < 0:
            return []
        self._offset += end + 1
        rows = []
        for line in data[:end].decode("ascii", "replace").split("\n"):
            line = line.strip()
            if not line:
                continue
            if line.startswith("#"):
                if self._header is None:
                    parts = line[1:].split()
                    if parts and parts[0] == "time":
                        self._header = parts[1:]
                continue
            rows.append(tuple(float(x) for x in line.split()))
        return rows
