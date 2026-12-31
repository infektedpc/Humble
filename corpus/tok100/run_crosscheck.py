#!/usr/bin/env python3
"""Compile+run every corpus program with tokc.py (x86_64) and byte-compare stdout
against expected/. Also runs --prove on the promise-category programs.
Usage: python3 run_crosscheck.py [--tokc PATH] [--keep-going]
Exit 0 iff all 100 match. Prints COMPLETED SUCCESS!!! / COMPLETELY FAILED!!! last.
"""
import json, pathlib, subprocess, sys, tempfile
ROOT = pathlib.Path(__file__).parent
tokc = pathlib.Path.home()/"workspace/tok-lang/tokc.py"
if "--tokc" in sys.argv: tokc = pathlib.Path(sys.argv[sys.argv.index("--tokc")+1])
manifest = json.loads((ROOT/"manifest.json").read_text())
fails = []
with tempfile.TemporaryDirectory() as td:
    for p in manifest["programs"]:
        src = ROOT/p["program"]; want = (ROOT/p["expected"]).read_bytes()
        exe = pathlib.Path(td)/p["name"]
        cmd = [sys.executable, str(tokc), str(src), "--target", "x86_64", "--exe", "-o", str(exe)]
        if p["category"] in ("promises",) or p["name"].endswith("struct-invariant-promise"):
            cmd.append("--prove")
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            fails.append((p["name"], "compile", (r.stdout+r.stderr).strip()[-400:])); continue
        elf = pathlib.Path(str(exe)+".elf")
        r = subprocess.run([str(elf)], capture_output=True, timeout=10)
        if r.returncode != 0:
            fails.append((p["name"], f"exit {r.returncode}", r.stderr.decode(errors="replace")[-400:]))
        elif r.stdout != want:
            fails.append((p["name"], "stdout mismatch", f"want={want!r} got={r.stdout!r}"))
print(f"{100-len(fails)}/100 passed")
for name, kind, detail in fails:
    print(f"FAIL {name}: {kind}\n  {detail}")
print("COMPLETED SUCCESS!!!" if not fails else "COMPLETELY FAILED!!!")
sys.exit(0 if not fails else 1)
