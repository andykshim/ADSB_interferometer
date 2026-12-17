"""Baseline (simple sum) vs beamforming (4 phase shifts) on full recordings, with the FPGA design's exact logic:
same detector, 3x threshold, strength 8max+3min, six start times. Both sides decode the SAME bursts.
Also decodes each antenna alone, for context (the FPGA doesn't do this).

Usage: python compare.py OUT_DIR RX1.dat [MAX_SECONDS]     -> OUT_DIR/<HHMMSS>.csv, one row per message, and one summary line
Columns: pass = hardware pass mask (bit 5*(lane-1)+(group-1), group 5 = simple sum); base, beam, ant1, ant2 = decoded by that method
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "explore", d) for d in ("hw_sweep", "beamforming")]
import hw_sweep as hs  # noqa: E402
from beamform_experiment import H  # noqa: E402

LANES = [-3, -7, 1, 9, -9, -31]                          # tenths of a sample, in the design's order
ROT = np.array([1, 1j, -1, -1j], np.complex64)
N = hs.LANE_END + 1
BLOCK = 4_800_000


def S(x):
    return hs.strength(x.real, x.imag, "3/8")


def main(out_dir, f1, max_s=None):
    os.makedirs(out_dir, exist_ok=True)
    m = [np.memmap(f, "<i2", "r") for f in (f1, f1.replace("_rx1", "_rx2"))]
    n = min(len(a) for a in m) // 2
    if max_s:
        n = min(n, int(float(max_s) * hs.FS))

    def simple_sum(a, b):
        return sum(hs.strength(v[2 * a:2 * b:2].astype(np.int32), v[2 * a + 1:2 * b:2].astype(np.int32), "3/8") for v in m)

    # threshold as the host does it: floor(3 * median) over the whole recording (median from a histogram of integers)
    hist = np.zeros(45057, np.int64)
    for a in range(0, n, BLOCK):
        hist += np.bincount(simple_sum(a, min(a + BLOCK, n)), minlength=len(hist))
    c = np.cumsum(hist)
    med = (np.searchsorted(c, (n + 1) // 2) + np.searchsorted(c, n // 2 + 1)) / 2
    thr = int(3 * med)
    hits = np.concatenate([a + np.flatnonzero(simple_sum(a, min(a + BLOCK, n)) > thr) for a in range(0, n, BLOCK)])
    on, opened, busy = hs.detect_hits(hits)
    on = on[on + hs.LANE_END < n]

    hs.LANES10 = np.array(LANES)
    D, Hf = hs.lane_matrix(), H.astype(np.float32)
    rows = []
    for b in range(0, len(on), 64):
        o = on[b:b + 64]
        ix = o[:, None] + np.arange(N)
        u1, u2 = (np.stack([v[2 * ix], v[2 * ix + 1]], -1).astype(np.float32).view(np.complex64)[..., 0] for v in m)
        s1, s2 = S(u1), S(u2)
        E = np.concatenate([S(u1[:, None] + ROT[None, :, None] * u2[:, None]), (s1 + s2)[:, None], s1[:, None], s2[:, None]], 1)
        bits = ((D @ E.reshape(-1, N).T) > 0).reshape(len(LANES), 112, len(o), 7)
        df = np.tensordot(np.array([16, 8, 4, 2, 1]), bits[:, :5], axes=(0, 1))
        l, k, g = np.nonzero((df == 17) | (df == 18))
        B = bits[l, :, k, g]
        ok = ~(np.rint(B.astype(np.float32) @ Hf).astype(np.int64) & 1).any(1)
        l, k, g, B = l[ok], k[ok], g[ok], B[ok]
        for i in np.unique(k):
            q = np.flatnonzero(k == i)
            hw = q[g[q] < 5]
            first = (hw if len(hw) else q)
            first = first[np.lexsort((g[first], l[first]))[0]]          # the decoder whose message the hardware reports
            msgs = {np.packbits(B[j]).tobytes().hex().upper() for j in q}
            p = (s1[i] + s2[i]) > thr
            z = (u1[i][p] * np.conj(u2[i][p])).sum()
            rows.append(dict(onset=o[i], lane=l[first] + 1, group=g[first] + 1, hex=np.packbits(B[first]).tobytes().hex().upper(),
                             **{"pass": sum(1 << int(5 * l[j] + g[j]) for j in hw)},
                             base=int((g[q] == 4).any()), beam=int((g[q] < 4).any()), ant1=int((g[q] == 5).any()), ant2=int((g[q] == 6).any()),
                             n_msgs=len(msgs), p1=(np.abs(u1[i][p]) ** 2).mean(), p2=(np.abs(u2[i][p]) ** 2).mean(),
                             phase_deg=np.degrees(np.angle(z)), n_pulse=int(p.sum())))
    t = pd.DataFrame(rows)
    chunk = os.path.basename(f1).split("_")[1][9:15]
    t["snr_db"] = 10 * np.log10((t.p1 + t.p2) / (2 * (med / 2 / 8) ** 2))   # relative scale only: median strength as noise level
    t["icao"] = t.hex.str[2:8]
    t["typecode"] = t.hex.str[8:10].apply(int, base=16) // 8
    t["t_s"] = t.onset / hs.FS
    t.to_csv(os.path.join(out_dir, f"{chunk}.csv"), index=False)
    print(f"{chunk} {n / hs.FS:.1f}s thr {thr} bursts {len(on)} base {t.base.sum()} beam {t.beam.sum()} extra {(t.beam & ~t.base & 1).sum()} "
          f"lost {(t.base & ~t.beam & 1).sum()} ant1 {t.ant1.sum()} ant2 {t.ant2.sum()} busy {100 * busy / n:.0f}%", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
