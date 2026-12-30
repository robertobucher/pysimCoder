"""
Numbering and validation of subsystem In/Out blocks.

Qt-free. Port k of a subsystem belongs to the In (or Out) block inside it
whose port number is k; names are only labels. The GUI collects the numbers
of each subsystem and asks this module what is wrong with them.
"""

from typing import Iterable


def number_from_name(name: str, prefix: str):
    """Port number in an old-style IO block name ('in_3' -> 3), or None."""
    if not isinstance(name, str) or not name.startswith(prefix):
        return None
    rest = name[len(prefix):]
    if not rest.isdigit():
        return None
    n = int(rest)
    return n if n >= 1 else None


def next_free(used: Iterable[int]) -> int:
    """Smallest port number >= 1 not in used."""
    used = set(used)
    k = 1
    while k in used:
        k += 1
    return k


def default_name(kind: str, n: int) -> str:
    """Name given to a new In/Out block numbered n ('in' -> In3)."""
    return ('In' if kind == 'in' else 'Out') + str(n)


def renumbered_name(name: str, kind: str, old: int, new: int):
    """New name for a block renumbered old -> new if its name is a default
    one for old (In1 / in_1 style kept), else None (the name stays)."""
    for prefix in ((('In', 'in_') if kind == 'in' else ('Out', 'out_'))):
        if name == prefix + str(old):
            return prefix + str(new)
    return None


def check_numbers(numbers: list) -> list:
    """Messages for numbers used more than once and for gaps in 1..max."""
    msgs = []
    seen = set()
    dups = []
    for n in numbers:
        if n in seen and n not in dups:
            dups.append(n)
        seen.add(n)
    for n in sorted(dups):
        msgs.append('%d is used twice' % n)
    if seen:
        for k in range(1, max(seen) + 1):
            if k not in seen:
                msgs.append('%d is missing' % k)
    return msgs


def port_names(ios: list, n: int) -> list:
    """Name of the IO block numbered k for each port k = 1..n (None if none)."""
    names = [None] * n
    for num, name in ios:
        if 1 <= num <= n and names[num - 1] is None:
            names[num - 1] = name
    return names


def validate_tree(tree: dict) -> list:
    """Messages for everything that blocks code generation.

    tree = {'name': str, 'top_io': <number of In/Out blocks at the top level>,
            'subsystems': [{'name', 'in': [numbers], 'out': [numbers],
                            'nin': <input ports>, 'nout': <output ports>,
                            'children': [same shape]}]}
    ('nin'/'nout' are optional.)
    """
    msgs = []
    if tree.get('top_io', 0):
        msgs.append('In/Out blocks are only allowed inside a subsystem '
                    '(%d found at the top level)' % tree['top_io'])

    def walk(subs, prefix):
        for s in subs:
            path = prefix + s['name']
            for side, key, blk in (('input', 'in', 'In'), ('output', 'out', 'Out')):
                nums = s.get(key, [])
                for m in check_numbers(nums):
                    msgs.append('%s: %s %s' % (path, side, m))
                for k in range(max(nums, default=0) + 1, s.get('n' + key, 0) + 1):
                    msgs.append('%s: %s %d has no %s block' % (path, side, k, blk))
            walk(s.get('children', []), path + '/')

    walk(tree.get('subsystems', []), '')
    return msgs
