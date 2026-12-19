"""Write rx1, rx2 and the 4 phase-shifted sums (u1 + j^k u2)/2 of one recording as SC16 IQ files, for dump1090.
Usage: python streams.py RX1.dat OUT_DIR [MAX_SECONDS]"""
import sys

import numpy as np

f1, out = sys.argv[1], sys.argv[2]
m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
n = min(len(a) for a in m) // 2
if len(sys.argv) > 3:
    n = min(n, int(float(sys.argv[3]) * 2.4e6))
names = ["rx1", "rx2", "s0", "s90", "s180", "s270"]
fs = {k: open(f"{out}/{k}.dat", "wb") for k in names}
B = 10_000_000                                              # samples per block (memory)
for i in range(0, n, B):
    a, b = (v[2 * i:2 * min(i + B, n)].astype(np.float32).view(np.complex64) for v in m)
    for k, y in zip(names, [a, b] + [(a + 1j ** j * b) / 2 for j in range(4)]):
        np.round(y.view(np.float32)).astype("<i2").tofile(fs[k])
for f in fs.values():
    f.close()
