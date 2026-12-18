"""Where does the beamforming gain come from? Usage: python gain_breakdown.py RESULTS_DIR

Works on compare.py csv files and on the card's csv files (host/adsb_host.py): needs only hex, base, beam.
Per recording, an aircraft is "ground" if any of its messages is a surface position (typecode 5-8), else "airborne".
"""
import glob
import os
import sys

import numpy as np
import pandas as pd

d = sys.argv[1]
t = pd.concat([pd.read_csv(f, dtype={"hex": str}).assign(chunk=os.path.basename(f)[:6]) for f in sorted(glob.glob(os.path.join(d, "??????.csv")))])
t = t[(t.base | t.beam) == 1].copy()
t["icao"] = t.hex.str[2:8]
t["tc"] = t.hex.str[8:10].apply(lambda h: int(h, 16) >> 3)
t["ground"] = t.groupby(["chunk", "icao"]).tc.transform(lambda s: s.between(5, 8).any())


def gain(x):
    b, m = x.base.sum(), x.beam.sum()
    return pd.Series(dict(aircraft=x.groupby(["chunk", "icao"]).ngroups, baseline=b, beamforming=m, extra=m - b,
                          gain=f"{100 * (m / b - 1):+.1f}%" if b else "inf"))


pd.set_option("display.width", 200, "display.max_columns", 20)
print(f"{t.chunk.nunique()} recordings, {len(t)} messages (baseline or beamforming)\n")
print("all\n", gain(t).to_string())
print("\nby aircraft class\n", t.groupby(np.where(t.ground, "ground", "airborne"))[t.columns.tolist()].apply(gain).to_string())

# Is the gain spread over many aircraft or a few? Extra messages per aircraft per recording.
a = t.groupby(["chunk", "icao"]).agg(base=("base", "sum"), beam=("beam", "sum"), ground=("ground", "first"))
a["extra"] = a.beam - a.base
a = a.sort_values("extra", ascending=False)
tot = a.extra.sum()
print(f"\nextra messages: {tot} over {len(a)} aircraft-recordings")
for k in (1, 5, 10, 20):
    print(f"  top {k:>2} aircraft give {a.extra.head(k).sum() / tot:6.1%}")
print(f"  aircraft with gain > 0: {(a.extra > 0).sum()}, = 0: {(a.extra == 0).sum()}, < 0: {(a.extra < 0).sum()}")
a["ratio"] = np.where(a.base > 0, a.beam / a.base.clip(lower=1), np.inf)
big = a[(a.base == 0) | (a.ratio >= 2)]
print(f"  aircraft where beamforming at least doubles the baseline: {len(big)}, giving {big.extra.sum() / tot:.1%} of the extra")
print(f"  without those, gain is {100 * (a.drop(big.index).beam.sum() / a.drop(big.index).base.sum() - 1):+.1f}%")
print("\ntop aircraft\n", a.head(12)[["base", "beam", "extra", "ground"]].to_string())

if "snr_db" in t:                                       # only the compare.py csv files have it
    t["q"] = pd.qcut(t.snr_db, 4, labels=["weakest", "2", "3", "strongest"])
    print("\nby signal strength (quartiles) and class\n",
          t.groupby([np.where(t.ground, "ground", "airborne"), "q"], observed=True)[t.columns.tolist()].apply(gain).to_string())
