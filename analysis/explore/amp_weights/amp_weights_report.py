"""Score subsets of beams from amp_weights.py output. Usage: python amp_weights_report.py DIR"""
import glob
import os
import sys

import numpy as np

Z = [np.load(f) for f in sorted(glob.glob(os.path.join(sys.argv[1], "amp_*.npz")))]
names = list(Z[0]["names"])


def count(sel):
    ix = [names.index(s) for s in sel]
    return sum(len(np.unique(z["onset"][np.isin(z["comb"], ix)])) for z in Z)


ph = lambda r: [f"r{r:g}_s{90 * k}" for k in range(4)]
base = count(["sum"])
rows = [("Simple sum (built-in baseline)", ["sum"]), ("4 phase-only beams (rho = 1)", ph(1)),
        ("Card: 4 beams + simple sum", ph(1) + ["sum"]), ("4 beams + each antenna alone", ph(1) + ["ant1", "ant2"]),
        ("4 phases x rho {1/2, 1, 2}", ph(0.5) + ph(1) + ph(2)), ("4 phases x rho {1/4 ... 4}", sum((ph(r) for r in (0.25, 0.5, 1, 2, 4)), [])),
        ("all of the above + sum + antennas", names)]
print(f"{len(Z)} recordings x 20 s; baseline {base}")
for lab, sel in rows:
    c = count(sel)
    print(f"  {lab:38s} beams {len(sel):2d} decoders {6 * len(sel):3d}  {c:6d}  {100 * (c / base - 1):+5.1f}%")
print("greedy best beams (from all 23):")
chosen = []
for k in range(1, 11):
    best = max((b for b in names if b not in chosen), key=lambda b: count(chosen + [b]))
    chosen.append(best)
    c = count(chosen)
    print(f"  {k:2d} beams ({6 * k:3d} decoders): {c:6d} {100 * (c / base - 1):+5.1f}%  + {best}")
