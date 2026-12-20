"""
Qt-free wire routing for the block editor.

Points are (x, y) float tuples. A route is the full list
[port1, corner..., port2]. No function modifies its arguments.
"""

STUB = 20  # minimum straight run next to a port, in px


def orientation(a, b):
    """'h' for a horizontal segment, 'v' for vertical, None otherwise."""
    if a == b:
        return None
    if a[1] == b[1]:
        return 'h'
    if a[0] == b[0]:
        return 'v'
    return None


def simplify(route):
    """Drop repeated points and middle points of collinear runs; keep both ends."""
    route = [tuple(p) for p in route]
    if len(route) <= 2:
        return route
    pts = [route[0]]
    for p in route[1:-1]:
        if p != pts[-1]:
            pts.append(p)
    if len(pts) > 1 and pts[-1] == route[-1]:
        pts.pop()
    pts.append(route[-1])
    changed = True
    while changed and len(pts) > 2:
        changed = False
        for n in range(1, len(pts) - 1):
            a, p, b = pts[n - 1], pts[n], pts[n + 1]
            if a[0] == p[0] == b[0] or a[1] == p[1] == b[1]:
                del pts[n]
                changed = True
                break
    return pts


def _last_dir(fixed, default):
    if len(fixed) >= 2:
        d = orientation(fixed[-2], fixed[-1])
        if d is not None:
            return d
    return default


def preview(fixed, cursor, start_dir):
    """Fixed part plus a bend continuing the last segment's direction, ending at cursor."""
    fixed = [tuple(p) for p in fixed]
    last = fixed[-1]
    d = _last_dir(fixed, start_dir)
    if d == 'h':
        corner = (cursor[0], last[1])
    else:
        corner = (last[0], cursor[1])
    return fixed + [corner, tuple(cursor)]


def port_side(is_input, flipped):
    """+1: wire reaches the port from the left (stub at x - STUB); -1: from the right."""
    side = 1 if is_input else -1
    return -side if flipped else side


def route_to_port(fixed, port, side, avoid=None, last_dir=None):
    """Finish a route from `fixed` into `port`, entering from `side` through a stub.

    `avoid` is the target block's (x0, y0, x1, y1); `last_dir` overrides the
    orientation of the last fixed segment.
    """
    fixed = [tuple(p) for p in fixed]
    port = tuple(port)
    last = fixed[-1]
    sx = port[0] - side * STUB
    d = last_dir if last_dir is not None else _last_dir(fixed, 'h')
    pts = list(fixed)
    if side * (sx - last[0]) >= 0:
        if d == 'v':
            pts.append((last[0], port[1]))
        else:
            mx = (last[0] + port[0]) / 2
            if side * (sx - mx) < 0:
                mx = sx
            pts += [(mx, last[1]), (mx, port[1])]
    else:
        if avoid is not None:
            up, down = avoid[1] - STUB, avoid[3] + STUB
        else:
            up, down = port[1] - 2 * STUB, port[1] + 2 * STUB
        dy = up if abs(last[1] - up) <= abs(last[1] - down) else down
        pts += [(last[0], dy), (sx, dy), (sx, port[1])]
    pts.append(port)
    return simplify(pts)


def auto_route(src, src_side, dst, dst_side, avoid=None):
    """Default orthogonal route from port src to port dst."""
    src, dst = tuple(src), tuple(dst)
    src_stub = src[0] - src_side * STUB
    dst_stub = dst[0] - dst_side * STUB
    start = [src]
    if (-src_side) * (dst_stub - src_stub) < 0:
        start.append((src_stub, src[1]))
    return route_to_port(start, dst, dst_side, avoid)


def segment_at(route, pt, tol):
    """(index, orientation) of the segment of `route` within `tol` of `pt`, or None."""
    for i in range(len(route) - 1):
        a, b = route[i], route[i + 1]
        o = orientation(a, b)
        if o is None:
            continue
        if (min(a[0], b[0]) - tol <= pt[0] <= max(a[0], b[0]) + tol and
                min(a[1], b[1]) - tol <= pt[1] <= max(a[1], b[1]) + tol):
            return i, o
    return None


def _project(route, at):
    """Nearest orthogonal segment index and the projection of `at` onto it."""
    best = None
    for i in range(len(route) - 1):
        a, b = route[i], route[i + 1]
        o = orientation(a, b)
        if o is None:
            continue
        if o == 'h':
            x = min(max(at[0], min(a[0], b[0])), max(a[0], b[0]))
            p = (x, a[1])
        else:
            y = min(max(at[1], min(a[1], b[1])), max(a[1], b[1]))
            p = (a[0], y)
        dist = (p[0] - at[0]) ** 2 + (p[1] - at[1]) ** 2
        if best is None or dist < best[0]:
            best = (dist, i, p, o)
    return best[1], best[2], best[3]


def branch(source, at, tail, side, avoid=None):
    """Route of a branch leaving `source` at `at` and continuing through `tail`."""
    source = [tuple(p) for p in source]
    tail = [tuple(p) for p in tail]
    i, p, o = _project(source, at)
    prefix = source[:i + 1] + [p]
    perp = 'h' if o == 'v' else 'v'
    if len(tail) == 1:
        return route_to_port(prefix, tail[0], side, avoid, last_dir=perp)
    t0 = tail[0]
    corner = (t0[0], p[1]) if perp == 'h' else (p[0], t0[1])
    return simplify(prefix + [corner] + tail)


def move_segment(route, i, pos, side1, side2):
    """Move segment i to `pos`; end segments get a stub so ports stay orthogonal."""
    pts = [tuple(p) for p in route]
    n = len(pts)
    o = orientation(pts[i], pts[i + 1])
    if o is None:
        return pts
    first, last = i == 0, i == n - 2
    if (first or last) and o == 'v':
        return pts  # port segments are horizontal; nothing sensible to move
    if o == 'v':
        pts[i] = (pos[0], pts[i][1])
        pts[i + 1] = (pos[0], pts[i + 1][1])
        return simplify(pts)
    v = pos[1]
    head, tail = [], []
    if first:
        p0 = pts[0]
        sx = p0[0] - side1 * STUB
        head = [p0, (sx, p0[1]), (sx, v)]
    else:
        pts[i] = (pts[i][0], v)
    if last:
        p2 = pts[-1]
        sx = p2[0] - side2 * STUB
        tail = [(sx, v), (sx, p2[1]), p2]
    else:
        pts[i + 1] = (pts[i + 1][0], v)
    body = pts[1 if first else 0: n - 1 if last else n]
    return simplify(head + body + tail)


def _valid_end(pts, side):
    if len(pts) < 2:
        return False
    for a, b in zip(pts, pts[1:]):
        if a != b and orientation(a, b) is None:
            return False
    port = pts[-1]
    corner = pts[-2]
    sx = port[0] - side * STUB
    return corner[1] == port[1] and side * (sx - corner[0]) >= 0


def reroute_end(route, which, new_port, side, avoid=None):
    """Re-route the end of `route` whose port moved to `new_port` (which: 0 or -1)."""
    if which == 0:
        rev = list(reversed([tuple(p) for p in route]))
        return list(reversed(reroute_end(rev, -1, new_port, side, avoid)))
    pts = [tuple(p) for p in route]
    old = pts[-1]
    new_port = tuple(new_port)
    pts[-1] = new_port
    if len(pts) > 2 and pts[-2][1] == old[1]:
        pts[-2] = (pts[-2][0], new_port[1])
    cand = simplify(pts)
    if _valid_end(cand, side):
        return cand
    rest = pts[:-3] if len(pts) >= 4 else pts[:1]
    return route_to_port(rest, new_port, side, avoid)


def nearest_free_port(ports, pt):
    """Id of the closest free port in [(id, (x, y), free)], or None."""
    best = None
    for pid, pos, free in ports:
        if not free:
            continue
        d = (pos[0] - pt[0]) ** 2 + (pos[1] - pt[1]) ** 2
        if best is None or d < best[0]:
            best = (d, pid)
    return None if best is None else best[1]
