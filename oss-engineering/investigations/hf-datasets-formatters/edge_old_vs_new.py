"""Dump formatter output for the edge-case table so two source trees can be diffed.
usage: PYTHONPATH=<tree>/src python edge_old_vs_new.py {numpy|jax|jax64|tf} > out.txt"""
import sys, re, runpy, io, contextlib, pathlib
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    sys.argv = ["edge_cases.py", sys.argv[1]]
    runpy.run_path(str(pathlib.Path(__file__).with_name("edge_cases.py")), run_name="__main__")
for l in buf.getvalue().splitlines():
    p = l.split(" | ")
    print(" | ".join(p[1:3]) if len(p) > 2 else l)
