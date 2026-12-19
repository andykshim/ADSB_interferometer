"""dump1090 --mlat outputs (*.mlat) -> DF17/18 counts per stream and unions. Same message = same hex within 20 samples.
Usage: python union.py DIR"""
import glob
import os
import sys

M = {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.mlat"))):
    M[os.path.basename(f)[:-5]] = [(int(l[1:13], 16) / 5, l[13:41].upper()) for l in open(f)
                                   if len(l.strip()) == 42 and (int(l[13:15], 16) >> 3) in (17, 18)]   # 12 MHz clock -> samples


def union(keys):
    n, last = 0, {}
    for t, h in sorted(x for k in keys for x in M[k]):
        n += h not in last or t - last[h] > 20
        last[h] = t
    return n


b, s, a = union(["rx1", "rx2"]), union(["s0", "s90", "s180", "s270"]), union(list(M))
print(" ".join(f"{k} {len(v)}" for k, v in M.items()), f"| either antenna {b} | 4 shifts {s} ({100 * (s / b - 1):+.1f}%) | all 6 {a} ({100 * (a / b - 1):+.1f}%)")
