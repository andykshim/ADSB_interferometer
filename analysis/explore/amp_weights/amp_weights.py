"""Amplitude + phase beam weights with the card's own logic (detector, max + 3/8 min, the design's 6 lanes).
Beam: y = x1 + rho * e^{j theta} * x2, theta in {0, 90, 180, 270}, rho in {1/4, 1/2, 1, 2, 4} (powers of 2: shifts in
hardware), plus each antenna alone and the simple sum. Writes one .npz per recording with every decode, so any subset of
beams can be scored afterwards (amp_weights_report.py).

Usage: python amp_weights.py OUT_DIR START_S DUR_S RX1.dat
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "hw_sweep"))
sys.path.insert(0, os.path.join(HERE, "..", "beamforming"))
from hw_sweep import FS, LANE_END, LANES10, detect, lane_matrix, strength  # noqa: E402
from beamform_experiment import H  # noqa: E402

DESIGN6 = [-3, -7, 1, 9, -9, -31]                    # start times in tenths of a sample
RHOS = [0.25, 0.5, 1, 2, 4]
BEAMS = [(r, k) for r in RHOS for k in range(4)]     # (rho, quarter turns)
NAMES = ["sum", "ant1", "ant2"] + [f"r{r:g}_s{90 * k}" for r, k in BEAMS]


def main(out_dir, start, dur, f1):
    os.makedirs(out_dir, exist_ok=True)
    li = [int(np.nonzero(LANES10 == v)[0][0]) for v in DESIGN6]
    D = lane_matrix().reshape(len(LANES10), 112, -1)[li].reshape(len(li) * 112, -1)
    Hf = H.astype(np.float32)
    a, n = int(start * FS), int(dur * FS)
    x1, x2 = (np.array(np.memmap(f, "<i2", "r")[2 * a:2 * (a + n)]).reshape(-1, 2) for f in (f1, f1.replace("_rx1", "_rx2")))
    S = sum(strength(x[:, 0].astype(np.int32), x[:, 1].astype(np.int32), "3/8") for x in (x1, x2))
    on, opened, busy = detect(S, 3 * float(np.median(S)))
    W = np.array([r * 1j ** k for r, k in BEAMS], np.complex64)
    rec = []
    for b in range(0, len(on), 32):
        o = on[b:b + 32]
        ix = o[:, None] + np.arange(LANE_END + 1)
        u1 = x1[ix].astype(np.float32).view(np.complex64)[..., 0]
        u2 = x2[ix].astype(np.float32).view(np.complex64)[..., 0]
        y = u1[:, None] + W[None, :, None] * u2[:, None]
        E = np.concatenate([S[ix][:, None].astype(np.float32), strength(u1.real, u1.imag, "3/8")[:, None],
                            strength(u2.real, u2.imag, "3/8")[:, None], strength(y.real, y.imag, "3/8")], axis=1)
        nc = E.shape[1]
        bits = ((D @ E.reshape(-1, LANE_END + 1).T) > 0).reshape(len(li), 112, len(o), nc)
        df = np.tensordot(np.array([16, 8, 4, 2, 1]), bits[:, :5], axes=(0, 1))
        l, k, c = np.nonzero((df == 17) | (df == 18))
        B = bits[l, :, k, c]
        ok = ~(np.rint(B.astype(np.float32) @ Hf).astype(np.int32) & 1).any(1)
        for ki, ci, li_ in zip(k[ok], c[ok], l[ok]):
            rec.append((o[ki], ci, li_))
    r = np.array(rec, np.int64).reshape(-1, 3)
    chunk = os.path.basename(f1).split("_")[1][9:15]
    np.savez_compressed(os.path.join(out_dir, f"amp_{chunk}.npz"), onset=r[:, 0], comb=r[:, 1], lane=r[:, 2], names=NAMES, bursts=len(on))
    print(chunk, "bursts", len(on), "4 phase-only beams:", len(np.unique(r[np.isin(r[:, 1], [3 + 8, 3 + 9, 3 + 10, 3 + 11]), 0])))


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4])
