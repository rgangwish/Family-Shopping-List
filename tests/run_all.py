#!/usr/bin/env python3
"""Run every test suite: static checks, parser tests, end-to-end API + UI. Exit code 1 if anything fails."""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
suites = ["test_static.py", "test_parsers.py", "test_receipts.py", "test_invites.py", "test_e2e.py"]
extra = [a for a in sys.argv[1:] if a.startswith("--")]
bad = []
for s in suites:
    print(f"\n===== {s} =====")
    r = subprocess.run([sys.executable, os.path.join(HERE, s)] + (extra if s == "test_e2e.py" else []))
    if r.returncode: bad.append(s)
print("\n" + ("ALL SUITES GOOD" if not bad else "FAILED SUITES: " + ", ".join(bad)))
sys.exit(1 if bad else 0)
