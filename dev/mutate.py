"""Breaks one line at a time, each in its own copy, and checks that the tests notice.

Usage: python dev/mutate.py LIST, a file with a Python list of tuples
(file inside the package, original text, broken text, test files...).
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
ROOT=pathlib.Path(__file__).resolve().parent.parent
M=eval(open(sys.argv[1]).read())
def run(m):
    f,a,b=m[:3]; tests=m[3:] or ("tests",)
    with tempfile.TemporaryDirectory() as d:
        d=pathlib.Path(d)
        for n in ("src","tests","vectors","docs","pyproject.toml","SPEC.md","HOW-TO-VERIFY.md"):
            (shutil.copytree if (ROOT/n).is_dir() else shutil.copy)(ROOT/n,d/n)
        p=d/"src/ital8_seed_tools"/f; t=p.read_text()
        if a not in t: return "NOT FOUND",f,a
        p.write_text(t.replace(a,b,1))
        r=subprocess.run(["pytest","-x","-q",*tests],cwd=d,capture_output=True,env={**os.environ,"PYTHONPATH":str(d/"src")})
        return ("caught  " if r.returncode==1 else f"SURVIVED {r.returncode}"),f,a
with ThreadPoolExecutor(6) as pool: R=list(pool.map(run,M))
for r in R:
    if not r[0].startswith("caught"): print(*r)
print("caught",sum(r[0].startswith("caught") for r in R),"of",len(R))
