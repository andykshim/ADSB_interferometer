"""Score the hw_sweep.py outputs: settings are chosen on TUNE recordings and checked on TEST recordings.
Usage: python hw_sweep_report.py OUT_DIR TUNE(comma HHMMSS) TEST(comma HHMMSS)
       python hw_sweep_report.py final DIR_3_8 DIR_ORIGINAL CHOOSE CHECK FINAL
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hw_sweep import COMB, HW8, LANES10  # noqa: E402

THR = [6, 5, 4, 3.5, 3, 2.5]
SETS = {"sum": ["sum"], "4 shifts": ["s0", "s90", "s180", "s270"], "4 shifts odd": ["s45", "s135", "s225", "s315"],
        "8 shifts": [f"s{45 * k}" for k in range(8)], "sum exact": ["sum_mag"], "4 shifts exact": [f"m{90 * k}" for k in range(4)],
        "4 shifts+sum": ["sum", "s0", "s90", "s180", "s270"]}
LANESETS = {"4": [-9, -5, -1, 3], "2+2": [-7, 1, -31, -23], "6=3+3": [-9, -3, 3, -33, -27, -21], "8=4+4": HW8}


def load(d, chunks, t):
    """(burst id, comb, lane) arrays pooled over recordings."""
    out, off = [], 0
    for c in chunks:
        z = np.load(f"{d}/hwsweep_{c}_{t:g}.npz")
        out.append(np.c_[z["onset"] + off, z["comb"], z["lane"]]); off += 10**9
    return np.concatenate(out)


def mask(r, s):
    return np.isin(r[:, 1], [COMB.index(x) for x in SETS[s]])


def count(r, s, lanes):
    return len(np.unique(r[mask(r, s) & np.isin(LANES10[r[:, 2]], lanes), 0]))


def greedy(r, s, n):
    r = r[mask(r, s)]
    got, pick = np.empty(0, np.int64), []
    by = [np.unique(r[r[:, 2] == l, 0]) for l in range(len(LANES10))]
    for _ in range(n):
        new = [len(np.setdiff1d(b, got, assume_unique=True)) for b in by]
        k = int(np.argmax(new)); pick.append(int(LANES10[k])); got = np.union1d(got, by[k])
    return pick


def final(d, d0, choose, check, fin):
    """Final table at 3x with max + 3/8 min. Start times are picked on CHOOSE only; the reported numbers are the FINAL group."""
    C, K, F = (load(d, g, 3) for g in (choose, check, fin))
    shifts = ["sum", "4 shifts", "8 shifts"]
    lanes = {}
    for s in shifts:
        p = greedy(C, s, 8)
        lanes[s] = {"original 4": LANESETS["4"], "original 8": HW8, **{f"best {n}": p[:n] for n in (3, 4, 6, 8)}}
    base = {n: count(g, "sum", HW8) for n, g in (("choose", C), ("check", K), ("final", F))}
    print(f"baseline = simple sum, original 8 start times, 3x, 3/8: {base}\n")
    print(f"{'combining':10s}{'start times':13s}{'decoders':>8s}{'FINAL msgs':>12s}{'final':>9s}{'check':>9s}{'choose':>9s}")
    for s in shifts:
        for n, l in lanes[s].items():
            c = [count(g, s, l) for g in (F, K, C)]
            pc = [f"{100 * (x / base[k] - 1):+8.1f}%" for x, k in zip(c, ("final", "check", "choose"))]
            print(f"{s:10s}{n:13s}{len(SETS[s]) * len(l):8d}{c[0]:12d}{''.join(pc)}")
        print(f"{'':10s}picked: {[x / 10 for x in lanes[s]['best 8']]}; all 66 positions: {100 * (count(F, s, LANES10) / base['final'] - 1):+.1f}% (final)")
    b6 = lanes["4 shifts"]["best 6"]
    print("\nper recording: original design (|I|+|Q|, 6x, simple sum, 8) -> same at 3x with 3/8 -> 4 shifts, best 6")
    tot = np.zeros(3, int)
    for g in fin:
        r = load(d, [g], 3)
        v = np.array([count(load(d0, [g], 6), "sum", HW8), count(r, "sum", HW8), count(r, "4 shifts", b6)]); tot += v
        print(f"  {g}: {v[0]} -> {v[1]} -> {v[2]}   total {100 * (v[2] / v[0] - 1):+.1f}%, beamforming + start times {100 * (v[2] / v[1] - 1):+.1f}%")
    print(f"  all: {tot[0]} -> {tot[1]} -> {tot[2]}   total {100 * (tot[2] / tot[0] - 1):+.1f}%")
    print("check vs alpha-beta test (expect +65.9 / +76.1): " + " / ".join(
        f"{100 * (count(g, '4 shifts', LANESETS['4']) / count(load(d0, n, 6), 'sum', HW8) - 1):+.1f}" for g, n in ((C, choose), (K, check))))


if __name__ == "__main__":
    if sys.argv[1] == "final":
        final(sys.argv[2], sys.argv[3], *(a.split(",") for a in sys.argv[4:7]))
        sys.exit()
    d, tune, test = sys.argv[1], sys.argv[2].split(","), sys.argv[3].split(",")
    T, V = {t: load(d, tune, t) for t in THR}, {t: load(d, test, t) for t in THR}
    b0, b1 = count(T[6], "sum", HW8), count(V[6], "sum", HW8)
    print(f"current design (6x, sum, 4+4 lanes): tune {b0}, test {b1}\n\nTEST gain over current design, existing lane positions")
    print(f"{'combining':16s}{'lanes':8s}{'decoders':>8s}" + "".join(f"{t:>8g}x" for t in THR))
    for s in SETS:
        for n, l in LANESETS.items():
            print(f"{s:16s}{n:8s}{len(SETS[s]) * len(l):8d}" + "".join(f"{100 * (count(V[t], s, l) / b1 - 1):+8.1f}%" for t in THR))
    print("\nLanes re-picked greedily on TUNE, scored on TEST; 'all' = whole 66-lane pool")
    for s in ("sum", "4 shifts", "8 shifts"):
        for t in (5, 4, 3.5, 3):
            p = greedy(T[t], s, 12)
            print(f"{s:9s}{t:>4g}x " + " ".join(f"{n}:{100 * (count(V[t], s, p[:n]) / b1 - 1):+.1f}%" for n in (2, 3, 4, 6, 8, 12))
                  + f" all:{100 * (count(V[t], s, LANES10) / b1 - 1):+.1f}%  picks {[x / 10 for x in p[:8]]}")
