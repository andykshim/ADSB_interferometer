"""Make input for tb_core_axis.v from real data, and check its output against the MATLAB records.
  python3 check_core_axis.py make DIR N1,N2,...    one run per N: the first N samples of chunk 082030 (writes samples.hex)
  python3 check_core_axis.py check DIR N1,N2,...   compares out.txt with matlab/results/beamform_hdl_20s.csv"""
import glob
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
THR = 1416                                              # threshold of the 20 s MATLAB run
mode, d, runs = sys.argv[1], sys.argv[2], [int(n) for n in sys.argv[3].split(",")]
if mode == "make":
    f1 = glob.glob(os.path.join(ROOT, "adsb/dec09/*_20261209T082030.*_rx1.dat"))
    f1 = [f for f in f1 if os.path.basename(f).split("_")[1].startswith("20261209T082030")][0]
    a, b = (np.fromfile(f, "<u2", 2 * max(runs)).reshape(-1, 2) for f in (f1, f1.replace("_rx1", "_rx2")))
    with open(os.path.join(d, "samples.hex"), "w") as f:
        for n in runs:
            f.write(f"0{THR:016x}\n")
            x = np.c_[b[:n, 1], b[:n, 0], a[:n, 1], a[:n, 0]]
            f.writelines(f"{int(k == n - 1)}{q2:04x}{i2:04x}{q1:04x}{i1:04x}\n" for k, (q2, i2, q1, i1) in enumerate(x))
else:
    t = pd.read_csv(os.path.join(ROOT, "matlab/results/beamform_hdl_20s.csv"), dtype={"hex": str})
    beats = [l.split() for l in open(os.path.join(d, "out.txt"))]
    ok, i = True, 0
    for n in runs:
        ref = t[t.onset + 289 < n]
        got = []
        while beats[i][0] == "0":
            b = bytes.fromhex(beats[i][1])[::-1]; i += 1
            w = np.frombuffer(b, "<u4"); s = np.frombuffer(b[24:40], "<i8")
            got.append((w[0], w[1] & 255, w[1] >> 8 & 255, s[0], s[1], w[10], w[11], w[1] >> 16, b[8:22].hex().upper(), w[12], w[13], w[14], w[15]))
        e = np.frombuffer(bytes.fromhex(beats[i][1])[::-1], "<u4"); i += 1
        want = [(*r[:12], 1) for r in ref[["onset", "lane", "shift", "acc_re", "acc_im", "p1", "p2", "n_pulse", "hex", "pass", "fix", "fixed"]].itertuples(index=False)]
        good = [tuple(map(str, g)) for g in got] == [tuple(map(str, r)) for r in want] and e[15] == 2 and e[0] == n and e[1] == len(want)
        ok &= good
        print(f"run of {n}: {len(got)} messages, expected {len(want)}, end beat says {e[0]} samples / {e[1]} messages -> {'OK' if good else 'MISMATCH'}")
    ok &= i == len(beats)
    print("ALL OK" if ok else "FAILED")
    sys.exit(not ok)
