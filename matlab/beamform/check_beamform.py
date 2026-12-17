"""Check a beamform CSV from MATLAB against the Python sweep (analysis/results/hw_sweep_3_8), record by record:
same bursts decoded, same winning decoder (first pass in lane order, then group order), same message bits, and the
same set of passing decoders (pass mask).
Usage: python3 check_beamform.py CSV [NPZ]     (default NPZ: first 20 s of chunk 082030 at 3x)"""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
LANES10 = np.arange(-119, 12, 2)                       # lane pool of hw_sweep.py
LANE_ORDER = [-3, -7, 1, 9, -9, -31]                   # tenths of a sample; must match LANE_OFF in the model
COMB = {1: 1, 3: 2, 5: 3, 7: 4, 0: 5}                  # sweep index of s0/s90/s180/s270/simple sum -> group number

t = pd.read_csv(sys.argv[1], dtype={"hex": str})
z = np.load(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "analysis/results/hw_sweep_3_8/hwsweep_082030_3.npz"))
ref, mask = {}, {}
for o, c, l, h in zip(z["onset"], z["comb"], LANES10[z["lane"]], z["hex"]):
    if c in COMB and l in LANE_ORDER:
        key = (LANE_ORDER.index(l) + 1, COMB[c], str(h))
        ref[int(o)] = min(ref.get(int(o), key), key)
        mask[int(o)] = mask.get(int(o), 0) | 1 << (5 * (key[0] - 1) + key[1] - 1)
gmask = dict(zip(t.onset.astype(int), t["pass"].astype(int)))
got = {int(o): (int(l), int(s), h) for o, l, s, h in zip(t.onset, t["lane"], t["shift"], t.hex)}
both = ref.keys() & got.keys()
same = sum(ref[o] == got[o] for o in both)
same_mask = sum(mask[o] == gmask[o] for o in both)
print(f"python {len(ref)}, matlab {len(got)}, common bursts {len(both)}, identical lane+shift+bits {same}, identical pass mask {same_mask}")
SUM = sum(1 << (5 * j + 4) for j in range(6))
print(f"found without beamforming {sum(v & SUM != 0 for v in gmask.values())}, with beamforming {sum(v & ~SUM != 0 for v in gmask.values())}")
print("only python:", sorted(ref.keys() - got.keys())[:5], " only matlab:", sorted(got.keys() - ref.keys())[:5])
sys.exit(not (len(ref) == len(got) == same == same_mask))
