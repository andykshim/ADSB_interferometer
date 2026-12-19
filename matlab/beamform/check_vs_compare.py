"""Check a beamform CSV from MATLAB (run_beamform_hdl) against compare.py's csv for the same recording and length, record by
record: same bursts, same reported decoder and message bits (corrected bit included), same pass mask, fix mask and fixed flag.
Usage: python3 check_vs_compare.py MATLAB_CSV COMPARE_CSV"""
import sys

import pandas as pd

m = pd.read_csv(sys.argv[1], dtype={"hex": str}).rename(columns={"shift": "group"})
c = pd.read_csv(sys.argv[2], dtype={"hex": str})
c = c[(c["pass"] > 0) | (c["fix"] > 0)]                 # rows the card reports (the rest are antenna-only)
k = ["onset", "lane", "group", "hex", "pass", "fix", "fixed", "n_pulse"]
m, c = m[k].astype(str).reset_index(drop=True), c[k].astype(str).reset_index(drop=True)
same = len(m) == len(c) and (m.values == c.values).all()
print(f"matlab {len(m)}, compare.py {len(c)} records (of which corrected: {int((c.fixed == '1').sum())}) -> {'IDENTICAL' if same else 'DIFFERENT'}")
if not same and len(m) == len(c):
    bad = (m.values != c.values).any(1)
    print(pd.concat([m[bad].head(5), c[bad].head(5)], keys=["matlab", "compare"]))
sys.exit(not same)
