"""Test the host's record parsing without a card: feeds it the records that the simulated hardware produced.
Usage: python3 test_host.py OUT.txt CSV_DIR N1,N2,...
OUT.txt comes from kernel/tb/tb_core_axis.v (chunk 082030, threshold 1416 = first 20 s). CSV_DIR must use the same threshold:
python3 analysis/baseline_vs_beamforming/compare.py CSV_DIR <082030 rx1 file> 20"""
import sys

import numpy as np
import pandas as pd

import adsb_host as h

beats = [l.split() for l in open(sys.argv[1])]
ref = pd.read_csv(f"{sys.argv[2]}/082030.csv", dtype={"hex": str})
i, ok = 0, True
for n in map(int, sys.argv[3].split(",")):
    recs = []
    while beats[i][0] == "0":
        recs.append(bytes.fromhex(beats[i][1])[::-1]); i += 1
    end = np.frombuffer(bytes.fromhex(beats[i][1])[::-1], "<u4").copy(); i += 1
    end[2] = len(recs)                                   # what adsb_write adds
    t = h.parse(end.tobytes() + b"".join(recs), n)
    r = ref[(ref.onset + 289 < n) & (ref["pass"] > 0)].reset_index(drop=True)
    k = ["onset", "lane", "group", "hex", "n_pulse", "pass", "base", "beam"]
    same = len(r) == len(t) and (r[k].values == t[k].values).all() and np.allclose(r.phase_deg, t.phase_deg, atol=0.01)
    print(n, "samples:", len(t), "messages, baseline", t.base.sum(), "beamforming", t.beam.sum(), "->", "OK" if same else "MISMATCH")
    ok &= same
print("HOST PARSING OK" if ok else "FAILED")
sys.exit(not ok)
