"""Guard ordinary Python socket use in the reviewed offline probes."""
import sys
import json
import __future__
import ast
from pathlib import Path
from types import SimpleNamespace


def offline(event, args):
    if event in {'socket.connect', 'socket.bind', 'socket.sendto', 'socket.sendmsg',
                 'socket.getaddrinfo', 'socket.gethostbyname', 'socket.gethostbyaddr'}:
        raise PermissionError('offline source probe')


sys.addaudithook(offline)
mutant = sys.argv[1] == 'mutant'


def extract(path, names, **env):
    tree = ast.parse(Path(path).read_text())
    tree.body = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))
                 and n.name in names.split()]
    exec(compile(tree, path, 'exec', __future__.annotations.compiler_flag), env)
    return SimpleNamespace(**env)


def market(mutant):
    import numpy as np
    lib = extract('model.py', 'positions spread', np=np)
    y = np.arange(5.)
    scores = np.tile(y, 2)
    days = ["a"] * 5 + ["b"] * 5
    side = lib.positions(days, scores)
    cost = lib.spread(side, scores, np.full(10, .25), frozen=True)
    # Mutate the information available at decision time, keeping outcomes fixed.
    later = np.r_[scores, np.full(10, 100.)]
    if mutant:
        lo, hi = np.quantile(later, [.2, .8])
        prefix = np.where(scores > hi, 1, np.where(scores < lo, -1, 0))
    else:
        prefix = lib.positions(days + ["c"] * 10, later)[:10]
    return dict(both_legs_pay_cost=bool(cost == 3.5),
                decisions_use_past_only=bool(np.array_equal(prefix, side)
                                             and side.tolist() == [0]*5 + [-1, 0, 0, 0, 1]))


result = market(mutant)
print(json.dumps(result, allow_nan=False))
