"""Tables for mvdr.py. Usage: python mvdr_report.py RESULTS_DIR  (the csv and _corr.npy files from mvdr.py)"""
import glob
import os
import sys

import numpy as np
import pandas as pd

d = sys.argv[1]
t = pd.concat([pd.read_csv(f, dtype={"hex": str}).assign(chunk=os.path.basename(f)[:6]) for f in sorted(glob.glob(os.path.join(d, "??????.csv")))])
t["card"] = t.base | t.beam
t["ground"] = t.groupby(["chunk", "icao"]).typecode.transform(lambda s: s.between(5, 8).any())
corr = np.concatenate([np.load(f) for f in sorted(glob.glob(os.path.join(d, "*_corr.npy")))])


def row(x):
    c = x.card.sum()
    def add(k):
        return f"{k.sum() - c:+d} ({100 * (k.sum() / c - 1):+.1f}%)" if c else f"{k.sum() - c:+d}"
    return pd.Series({"baseline": x.base.sum(), "card (base or beam)": c, "mvdr alone": x.mvdr.sum(), "mrc alone": x.mrc.sum(),
                      "equal alone": x.equal.sum(), "card + mrc": add(x.card | x.mrc), "card + mvdr": add(x.card | x.mvdr),
                      "card + mrc + mvdr": add(x.card | x.mrc | x.mvdr), "only mvdr gets": int((x.mvdr & ~(x.card | x.mrc | x.equal) & 1).sum())})


pd.set_option("display.width", 250, "display.max_columns", 30)
print(f"{t.chunk.nunique()} recordings, {len(corr)} bursts detected, {len(t)} decoded by some method\n")
print(t.groupby("chunk")[t.columns.tolist()].apply(row).to_string())
print("\nall\n", row(t).to_string())
print("\nground aircraft\n", row(t[t.ground]).to_string())
print("\nA53DB2 (094350)\n", row(t[(t.chunk == "094350") & (t.icao == "A53DB2")]).to_string())
lo = t["corr"] < 0.5
print("\nbursts with low antenna correlation (< 0.5: strong echo or a second signal)\n", row(t[lo]).to_string())
print("\nbursts with 2+ different valid messages (real overlaps)\n", row(t[t.n_msgs > 1]).to_string())
print(f"\nmvdr gave a valid message that no fixed shift gave in the same burst: {t.mvdr_new.sum()}")

print("\nantenna correlation, all detected bursts (decoded or not):")
for a, b in ((0, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1.01)):
    print(f"  {a:.1f}-{min(b, 1):.1f}: {np.mean((corr >= a) & (corr < b)):6.1%}")
print("decoded bursts:", " ".join(f"{np.mean((t['corr'] >= a) & (t['corr'] < b)):.1%}" for a, b in ((0, .3), (.3, .5), (.5, .7), (.7, .9), (.9, 1.01))))
