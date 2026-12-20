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
