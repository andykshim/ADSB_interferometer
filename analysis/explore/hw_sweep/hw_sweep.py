"""Sweep threshold x antenna combining x start-time lanes using the FPGA's own logic (see matlab/original/adsb_pipeline_hdl.m):
same strength formula on raw counts, same one-burst-at-a-time detector, same integer box-weight lanes, one record per burst.
Strength S(x) is |I|+|Q| ('l1', the original design) or max + 3/8 min ('3/8', computed as the integer 8 max + 3 min).
Bursts are always detected on the simple sum S(x1)+S(x2); only the decoding input changes:
  sum   the same simple sum          shifts  S(x1 + e^{j theta} x2), theta = multiples of 45 deg
Each burst is decoded with every lane in a wide pool and every combining, so any subset can be scored afterwards.

Usage: python hw_sweep.py OUT_DIR THR_LIST(comma) START_S DUR_S RX1.dat [l1|3/8]    (rx2 name is derived; writes one .npz per threshold)
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "beamforming"))
from beamform_experiment import H  # noqa: E402

FS, GAP_MAX, LANE_END = 2_400_000, 12, 289
LANES10 = np.arange(-119, 12, 2)                    # lane offsets in tenths of a sample (pool; includes the 8 HW lanes)
HW8 = [-9, -5, -1, 3, -33, -29, -25, -21]
SHIFTS = np.exp(2j * np.pi * np.arange(8) / 8)
COMB = ["sum"] + [f"s{45 * k}" for k in range(8)] + ["sum_mag"] + [f"m{90 * k}" for k in range(4)]   # *_mag / m*: exact |.| instead of L1


def lane_matrix():
    """(n_lane*112, 290): first-half minus second-half weights, in tenths of a sample (same as lane_rom.m)."""
    s0 = 10 * np.arange(LANE_END + 1) - 5
    M = np.zeros((len(LANES10), 224, LANE_END + 1), np.float32)
    for j, off in enumerate(LANES10):
        a = off + 192 + 12 * np.arange(224)[:, None]
        M[j] = np.clip(np.minimum(s0 + 10, a + 12) - np.maximum(s0, a), 0, None)
    return (M[:, 0::2] - M[:, 1::2]).reshape(-1, LANE_END + 1)


def strength(re, im, kind):
    a, b = np.abs(re), np.abs(im)
    return a + b if kind == "l1" else 8 * np.maximum(a, b) + 3 * np.minimum(a, b)


def detect(L1, thr):
    """Onsets of bursts that survive to r = LANE_END, plus number opened and samples spent busy."""
    out, opened, busy = detect_hits(np.flatnonzero(L1 > thr))
    return out[out + LANE_END < len(L1)], opened, busy


def detect_hits(h):
    """Same, from the sorted sample numbers that are above the threshold."""
    last = np.r_[np.flatnonzero(np.diff(h) > GAP_MAX + 1), len(h) - 1]       # index of last hit before each long gap
    run_end = h[np.repeat(last, np.diff(np.r_[-1, last]))]                   # for each hit: last hit of its run
    out, opened, busy, i = [], 0, 0, 0
    while i < len(h):
        o = int(h[i]); opened += 1
        e = int(run_end[i]) + GAP_MAX + 1                                    # sample at which gap exceeds the limit
        if e > o + LANE_END:
            e = o + LANE_END; out.append(o)
        busy += e - o + 1
        i += int(np.searchsorted(h[i:i + LANE_END + 20], e, side="right"))
    return np.array(out, np.int64), opened, busy


def main(out_dir, thrs, start, dur, f1, kind="l1"):
    assert kind in ("l1", "3/8")
    os.makedirs(out_dir, exist_ok=True)
    D, Hf = lane_matrix(), H.astype(np.float32)
    a, n = int(start * FS), int(dur * FS)
    x1, x2 = (np.array(np.memmap(f, "<i2", "r")[2 * a:2 * (a + n)]).reshape(-1, 2) for f in (f1, f1.replace("_rx1", "_rx2")))
    L1 = sum(strength(x[:, 0].astype(np.int32), x[:, 1].astype(np.int32), kind) for x in (x1, x2))   # int32: 8 max + 3 min overflows int16
    med = float(np.median(L1))
    nl, nc = len(LANES10), len(COMB)
    for tx in thrs:
        on, opened, busy = detect(L1, tx * med)
        rec = []
        for b in range(0, len(on), 32):
            o = on[b:b + 32]
            ix = o[:, None] + np.arange(LANE_END + 1)
            u1 = x1[ix].astype(np.float32).view(np.complex64)[..., 0]
            u2 = x2[ix].astype(np.float32).view(np.complex64)[..., 0]
            y = u1[:, None] + SHIFTS.astype(np.complex64)[None, :, None] * u2[:, None]
            E = np.concatenate([L1[ix][:, None].astype(np.float32), strength(y.real, y.imag, kind),
                                (np.abs(u1) + np.abs(u2))[:, None], np.abs(y[:, ::2])], axis=1)
            bits = ((D @ E.reshape(-1, LANE_END + 1).T) > 0).reshape(nl, 112, len(o), nc)
            df = np.tensordot(np.array([16, 8, 4, 2, 1]), bits[:, :5], axes=(0, 1))
            l, k, c = np.nonzero((df == 17) | (df == 18))
            B = bits[l, :, k, c]
            ok = ~(np.rint(B.astype(np.float32) @ Hf).astype(np.int32) & 1).any(1)
            for li, ki, ci, bb in zip(l[ok], k[ok], c[ok], B[ok]):
                rec.append((o[ki], ci, li, np.packbits(bb).tobytes().hex().upper()))
        r = np.array([x[:3] for x in rec], np.int64).reshape(-1, 3)
        chunk = os.path.basename(f1).split("_")[1][9:]
        np.savez_compressed(os.path.join(out_dir, f"hwsweep_{chunk[:6]}_{tx:g}.npz"), onset=r[:, 0], comb=r[:, 1], lane=r[:, 2],
                            hex=np.array([x[3] for x in rec], "U28"), opened=opened, full=len(on), busy=busy / n, med=med, dur=dur)
        hw = np.isin(LANES10[r[:, 2]], HW8)
        cur = np.unique(r[hw & (r[:, 1] == 0), 0])
        print(f"{chunk[:6]} {tx:g}x thr {tx * med:.0f}: opened {opened / dur:.0f}/s, full-length {len(on) / dur:.0f}/s, busy {100 * busy / n:.1f}%, "
              f"current design decodes {len(cur)}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1], [float(t) for t in sys.argv[2].split(",")], float(sys.argv[3]), float(sys.argv[4]), *sys.argv[5:7])
