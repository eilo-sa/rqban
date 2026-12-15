#!/usr/bin/env python3
"""No function in a server module may be defined twice: a later definition silently replaces the earlier one
(15 Dec: a push helper named _countries(v) replaced the country registry and broke the dashboard state)."""
import ast, os, sys
D = os.path.dirname(os.path.abspath(__file__)); bad = []; total = 0
for f in sorted(os.listdir(D)):
    if not f.endswith(".py") or f.startswith("test_"): continue
    seen = {}
    for n in ast.parse(open(os.path.join(D, f), encoding="utf-8").read()).body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if n.name in seen: bad.append("%s: %s (lines %d and %d)" % (f, n.name, seen[n.name], n.lineno))
            seen[n.name] = n.lineno
    total += len(seen)
for b in bad: print("FAIL defined twice:", b)
print("server names: ok", total, "fail", len(bad)); sys.exit(1 if bad else 0)
