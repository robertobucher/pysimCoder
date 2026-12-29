"""Framed wire format of the pysimCoder TCP/UDP sender blocks.

A frame is the 5 ASCII bytes ``pysim``, a native (little-endian) double with
the run time, then ``nin`` doubles; no padding, ``13 + 8*nin`` bytes.
"""

import struct

FRAME_MAGIC = b"pysim"
FRAME_HEADER_LEN = 13


def frameSize(nin):
    return FRAME_HEADER_LEN + 8 * nin


def packFrame(t, values):
    return struct.pack('<5sd' + 'd' * len(values), FRAME_MAGIC, t, *values)


def _unpack(buf, nin):
    fields = struct.unpack('<5sd' + 'd' * nin, bytes(buf))
    return fields[1], tuple(fields[2:])


class FrameParser:
    """Incremental parser for a byte stream of frames with ``nin`` values."""

    def __init__(self, nin):
        self.nin = nin
        self._size = frameSize(nin)
        self._buf = bytearray()

    def feed(self, data):
        """Append ``data``; return the complete frames as (time, values)."""
        buf, fs, out = self._buf, self._size, []
        buf += data
        while True:
            i = buf.find(FRAME_MAGIC)
            if i < 0:
                del buf[:max(0, len(buf) - (len(FRAME_MAGIC) - 1))]
                return out
            del buf[:i]
            if len(buf) < fs:
                return out
            if len(buf) >= fs + len(FRAME_MAGIC) \
                    and buf[fs:fs + len(FRAME_MAGIC)] != FRAME_MAGIC:
                del buf[:1]          # false magic inside garbage
                continue
            out.append(_unpack(buf[:fs], self.nin))
            del buf[:fs]


def parseDatagram(data, nin):
    """Parse one whole datagram; None if length or magic is wrong."""
    if len(data) != frameSize(nin) or data[:len(FRAME_MAGIC)] != FRAME_MAGIC:
        return None
    return _unpack(data, nin)
