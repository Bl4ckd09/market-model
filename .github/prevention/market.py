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
    spread = extract('model.py', 'spread', np=np).spread
    y = np.arange(5.)
    control = spread(y, y, np.full(5, 0. if mutant else 0.25))
    # Two dates with identical within-date ranks but disjoint score ranges.
    pooled = spread(np.arange(10.), np.tile(y, 2), np.zeros(10))
    return dict(both_legs_pay_cost=bool(control == 3.5), matches_daily_quintiles=bool(pooled == 4.))


result = market(mutant)
print(json.dumps(result, allow_nan=False))
