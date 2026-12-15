"""Quick coherence check between rx1 and rx2 (SC16Q11, 2.4 MSPS).

For each strong burst (candidate ADS-B message), measure:
  - phase of sum(rx1 * conj(rx2))   -> inter-channel phase difference
  - |normalized cross-correlation|  -> do both channels see the same signal?
If channels are coherent, phases cluster (one cluster per aircraft direction) and
stay stable over time; if not, they are scattered uniformly / drift.
"""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FS = 2.4e6

def load(path, start_s, dur_s):
    raw = np.memmap(path, dtype="<i2", mode="r")
    a, n = int(start_s * FS) * 2, int(dur_s * FS) * 2
    x = raw[a:a + n].astype(np.float32).reshape(-1, 2) / 2048.0
    return x[:, 0] + 1j * x[:, 1]

def bursts(mag, thresh, min_len=int(60e-6 * FS), max_gap=int(3e-6 * FS)):
    """Contiguous regions above thresh (gaps up to max_gap merged)."""
    idx = np.flatnonzero(mag > thresh)
    if idx.size == 0:
        return []
    breaks = np.flatnonzero(np.diff(idx) > max_gap)
    starts = np.r_[idx[0], idx[breaks + 1]]
    ends = np.r_[idx[breaks], idx[-1]] + 1
    return [(s, e) for s, e in zip(starts, ends) if e - s >= min_len]

def main(f1, f2, start_s=0.0, dur_s=20.0, out="coherence.png"):
    r1, r2 = load(f1, start_s, dur_s), load(f2, start_s, dur_s)
    m1, m2 = np.abs(r1), np.abs(r2)
    noise1, noise2 = np.median(m1), np.median(m2)
    print(f"noise floor  rx1={noise1:.4f}  rx2={noise2:.4f}  (normalized)")
    print(f"DC offset    rx1={np.mean(r1):.4f}  rx2={np.mean(r2):.4f}")

    # integer-sample alignment check on the strongest stretch
    k = np.argmax(m1 + m2); w = slice(max(k - 4000, 0), k + 4000)
    xc = np.correlate(m2[w] - m2[w].mean(), m1[w] - m1[w].mean(), "full")
    print(f"magnitude xcorr lag (rx2 vs rx1): {np.argmax(xc) - (len(m1[w]) - 1)} samples")

    thr = 8 * max(noise1, noise2)
    rows = []
    for s, e in bursts(np.minimum(m1, m2), thr):
        a, b = r1[s:e], r2[s:e]
        c = np.vdot(b, a)                       # sum(a * conj(b))
        rho = np.abs(c) / np.sqrt(np.vdot(a, a).real * np.vdot(b, b).real)
        # phase drift within burst: compare first vs second half
        h = (e - s) // 2
        dphi = np.angle(np.vdot(b[h:], a[h:]) * np.conj(np.vdot(b[:h], a[:h])))
        rows.append((s / FS + start_s, np.angle(c), rho, dphi, (e - s) / FS * 1e6,
                     20 * np.log10(np.mean(np.abs(a)) / noise1)))
    rows = np.array(rows)
    if rows.size == 0:
        print("no bursts found"); return
    t, ph, rho, dphi, dur, snr = rows.T
    print(f"bursts: {len(t)}   median |rho| = {np.median(rho):.3f}   "
          f"(>0.9 means both channels see the same signal)")
    print(f"median |within-burst phase drift| = {np.degrees(np.median(np.abs(dphi))):.2f} deg")
    print(f"burst length (us): median {np.median(dur):.0f}, SNR (dB) median {np.median(snr):.1f}")
    hist, _ = np.histogram(ph, bins=36, range=(-np.pi, np.pi))
    print("phase histogram (10-deg bins):", hist.tolist())

    fig, ax = plt.subplots(1, 3, figsize=(16, 4.5))
    sc = ax[0].scatter(t, np.degrees(ph), c=snr, s=6, cmap="viridis")
    ax[0].set(xlabel="time (s)", ylabel="phase(rx1·conj(rx2)) (deg)",
              title="Inter-channel phase per burst"); fig.colorbar(sc, ax=ax[0], label="SNR dB")
    ax[1].hist(np.degrees(ph), bins=72); ax[1].set(xlabel="phase (deg)", title="Phase histogram")
    ax[2].hist(rho, bins=50); ax[2].set(xlabel="|normalized correlation|", title="Channel similarity")
    fig.tight_layout(); fig.savefig(out, dpi=110)
    print("saved", out)

if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0], a[1], *(float(v) for v in a[2:4]), *(a[4:5]))
