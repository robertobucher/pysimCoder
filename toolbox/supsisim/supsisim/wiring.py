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
