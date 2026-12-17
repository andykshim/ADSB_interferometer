"""Tables for the baseline vs beamforming comparison. Usage: python report.py RESULTS_DIR   (the csv files from compare.py)"""
import glob
import os
import sys

import numpy as np
import pandas as pd

TUNED = {"082030", "092300", "102530"}                   # recordings that were used to pick the start times
d = sys.argv[1]
t = pd.concat([pd.read_csv(f, dtype={"hex": str, "icao": str}).assign(chunk=os.path.basename(f)[:6]) for f in sorted(glob.glob(os.path.join(d, "??????.csv")))])
t["kind"] = np.select([(t.base == 1) & (t.beam == 1), t.beam == 1, t.base == 1], ["both", "extra", "lost"], "antenna only")


def row(x):
    b, m = x.base.sum(), x.beam.sum()
    return pd.Series(dict(baseline=b, beamforming=m, gain=f"{100 * (m / b - 1):+.1f}%", extra=(x.kind == "extra").sum(), lost=(x.kind == "lost").sum(),
                          either=((x.base | x.beam) == 1).sum(), ant1=x.ant1.sum(), ant2=x.ant2.sum(), best_single_or_other=((x.ant1 | x.ant2) == 1).sum(),
                          aircraft_base=x[x.base == 1].icao.nunique(), aircraft_beam=x[x.beam == 1].icao.nunique()))


pd.set_option("display.width", 250, "display.max_columns", 30)
print(t.groupby("chunk")[t.columns.tolist()].apply(row).to_string())
print("\nall recordings\n", row(t).to_string())
print("\nonly recordings not used to pick start times\n", row(t[~t.chunk.isin(TUNED)]).to_string())

print("\nAre the extra messages real?")
seen = {c: set(x[x.base == 1].icao) for c, x in t.groupby("chunk")}
e = t[t.kind == "extra"]
print(f"  aircraft also seen by the baseline in the same recording: {np.mean([i in seen[c] for c, i in zip(e.chunk, e.icao)]):.1%} of {len(e)}")
print(f"  expected false decodes, all 30 decoders, all recordings: well under 1 (24-bit checksum)")
print(f"  also decoded by a single antenna: {((e.ant1 | e.ant2) == 1).mean():.1%};  by neither antenna nor the baseline: {((e.ant1 | e.ant2) == 0).sum()}")

hw = t[(t.base | t.beam) == 1].copy()
hw["q"] = pd.qcut(hw.snr_db, 4, labels=["weakest", "2", "3", "strongest"])
print("\nby signal strength (quartiles)\n", hw.groupby("q", observed=True)[["base", "beam"]].sum().assign(gain=lambda x: (100 * (x.beam / x.base - 1)).round(1)).to_string())
hw["ph"] = pd.cut(hw.phase_deg, np.arange(-180, 181, 45))
print("\nby measured phase between antennas\n", hw.groupby("ph", observed=True)[["base", "beam"]].sum().assign(gain=lambda x: (100 * (x.beam / x.base - 1)).round(1)).to_string())
print("\nbursts where different decoders gave different valid messages:", (t.n_msgs > 1).sum())
pos = {k: x[(x.typecode.between(9, 18)) | x.typecode.between(20, 22)].shape[0] for k, x in (("base", t[t.base == 1]), ("beam", t[t.beam == 1]))}
print("airborne position messages:", pos)
only = t[~t.chunk.isna()].groupby(["chunk", "icao"])[["base", "beam"]].sum()
only = only[(only.base == 0) & (only.beam > 0)].sort_values("beam", ascending=False)
print("\naircraft found only with beamforming (per recording):", len(only), " with 2+ messages:", (only.beam >= 2).sum(), "\n", only.head(12).to_string())
