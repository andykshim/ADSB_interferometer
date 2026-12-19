"""Run recordings through the U55C and save the decoded messages.

  python3 adsb_host.py XCLBIN OUT_DIR RX1.dat [RX1.dat ...] [--seconds S] [--check CSV_DIR] [--device 0]

Each recording: compute the threshold, copy both antennas to HBM, run, read the records back, write OUT_DIR/<HHMMSS>.csv.
--check compares with the software results from analysis/baseline_vs_beamforming/compare.py (same HHMMSS.csv names).
Needs numpy, pandas and XRT's pyxrt. For hardware emulation set XCL_EMULATION_MODE=hw_emu and use a small --seconds (e.g. 0.05).
"""
import argparse
import os
import sys
import time

import numpy as np
import pandas as pd

FS = 2.4e6
MAX_RECORDS = 1_000_000                                  # 64 MB; a 104 s recording gives about 25,000
RECORD = np.dtype([("onset", "<u4"), ("lane", "u1"), ("group", "u1"), ("n_pulse", "<u2"), ("msg", "u1", 14), ("pad", "u1", 2),
                   ("acc_re", "<i8"), ("acc_im", "<i8"), ("p1", "<u4"), ("p2", "<u4"), ("pass", "<u4"), ("fix", "<u4"), ("fixed", "<u4"), ("type", "<u4")])
BASE_BITS = sum(1 << (5 * j + 4) for j in range(6))      # pass mask bits of the simple sum (no beamforming)


def strength(x):
    a = np.abs(x.reshape(-1, 2).astype(np.int32))
    return 8 * a.max(1) + 3 * a.min(1)


def threshold(x1, x2, block=4_800_000):
    """floor(3 x median of the summed strength). Exact, from a histogram, so a 1 GB file doesn't have to fit in memory."""
    hist = np.zeros(1 << 20, np.int64)
    for a in range(0, len(x1), 2 * block):
        hist += np.bincount(strength(x1[a:a + 2 * block]) + strength(x2[a:a + 2 * block]), minlength=len(hist))
    c, n = np.cumsum(hist), len(x1) // 2
    return int(3 * (np.searchsorted(c, (n + 1) // 2) + np.searchsorted(c, n // 2 + 1)) / 2)


def parse(buf, n_samples):
    """Output buffer -> table of messages. Word 0 is the summary."""
    r = np.frombuffer(buf, RECORD)
    s = np.frombuffer(buf[:64], "<u4")
    samples, found, stored = int(s[0]), int(s[1]), int(s[2])
    if s[15] != 2 or samples != n_samples:
        raise RuntimeError(f"bad summary: type {s[15]}, {samples} samples processed, expected {n_samples}")
    if stored != found:
        print(f"WARNING: {found} messages found but only {stored} stored, raise MAX_RECORDS")
    r = r[1:1 + stored]
    if not (r["type"] == 1).all():
        raise RuntimeError("a record has the wrong type")
    t = pd.DataFrame({k: r[k].astype(np.int64) for k in ("onset", "lane", "group", "n_pulse", "acc_re", "acc_im", "p1", "p2", "pass", "fix", "fixed")})
    t.insert(3, "hex", [m.tobytes().hex().upper() for m in r["msg"]])
    t["base"] = ((t["pass"] & BASE_BITS) != 0).astype(int)
    t["beam"] = ((t["pass"] & ~BASE_BITS) != 0).astype(int)
    t["base_fix"] = (((t["pass"] | t["fix"]) & BASE_BITS) != 0).astype(int)      # with 1-bit error correction
    t["beam_fix"] = (((t["pass"] | t["fix"]) & ~BASE_BITS) != 0).astype(int)
    t["phase_deg"] = np.degrees(np.arctan2(t.acc_im.astype(float), t.acc_re.astype(float)))
    return t


def check(t, csv):
    ref = pd.read_csv(csv, dtype={"hex": str})
    k = ["onset", "lane", "group", "hex", "n_pulse", "pass", "fix", "fixed", "base", "beam", "base_fix", "beam_fix"]
    ref = ref[(ref["pass"] > 0) | (ref["fix"] > 0)][k].reset_index(drop=True)
    same = len(ref) == len(t) and (ref.values == t[k].values).all()
    print(f"  check against software: {len(t)} vs {len(ref)} messages -> {'IDENTICAL' if same else 'DIFFERENT'}")
    return same


class Card:
    def __init__(self, xclbin, device):
        import pyxrt
        self.x = pyxrt
        self.dev = pyxrt.device(device)
        uuid = self.dev.load_xclbin(pyxrt.xclbin(xclbin))
        self.read, self.write = pyxrt.kernel(self.dev, uuid, "adsb_read"), pyxrt.kernel(self.dev, uuid, "adsb_write")

    def run(self, x1, x2, thr):
        x, n, size = self.x, len(x1) // 2, -(-x1.nbytes // 4096) * 4096
        tic = time.time()
        bufs = []
        for arg, data in enumerate((x1, x2)):
            b = x.bo(self.dev, size, x.bo.normal, self.read.group_id(arg))
            b.write(data.tobytes(), 0)
            b.sync(x.xclBOSyncDirection.XCL_BO_SYNC_BO_TO_DEVICE, size, 0)
            bufs.append(b)
        out = x.bo(self.dev, 64 * (MAX_RECORDS + 1), x.bo.normal, self.write.group_id(0))
        t_copy, tic = time.time() - tic, time.time()
        w = self.write(out, MAX_RECORDS)                 # writer first, so it is waiting when messages arrive
        r = self.read(bufs[0], bufs[1], n, thr)
        for run in (r, w):
            state = run.wait(600_000)
            if state != x.ert_cmd_state.ERT_CMD_STATE_COMPLETED:
                raise RuntimeError(f"kernel did not finish: {state}")
        t_run = time.time() - tic
        out.sync(x.xclBOSyncDirection.XCL_BO_SYNC_BO_FROM_DEVICE, 64, 0)
        stored = int(np.frombuffer(bytes(out.read(64, 0)), "<u4")[2])
        out.sync(x.xclBOSyncDirection.XCL_BO_SYNC_BO_FROM_DEVICE, 64 * (stored + 1), 0)
        return bytes(out.read(64 * (stored + 1), 0)), t_copy, t_run


def main():
    p = argparse.ArgumentParser()
    p.add_argument("xclbin"); p.add_argument("out_dir"); p.add_argument("rx1", nargs="+")
    p.add_argument("--seconds", type=float); p.add_argument("--check"); p.add_argument("--device", type=int, default=0)
    a = p.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    card, ok, base, beam, base_f, beam_f = Card(a.xclbin, a.device), True, 0, 0, 0, 0
    for f in a.rx1:
        chunk = os.path.basename(f).split("_")[1][9:15]
        x1, x2 = (np.memmap(g, "<i2", "r") for g in (f, f.replace("_rx1", "_rx2")))
        n = min(len(x1), len(x2)) // 2
        if a.seconds:
            n = min(n, int(a.seconds * FS))
        x1, x2 = x1[:2 * n], x2[:2 * n]
        thr = threshold(x1, x2)
        buf, t_copy, t_run = card.run(x1, x2, thr)
        t = parse(buf, n)
        t.to_csv(os.path.join(a.out_dir, chunk + ".csv"), index=False)
        base, beam, base_f, beam_f = base + t.base.sum(), beam + t.beam.sum(), base_f + t.base_fix.sum(), beam_f + t.beam_fix.sum()
        print(f"{chunk}: {n / FS:.1f} s, threshold {thr}, baseline {t.base.sum()}, beamforming {t.beam.sum()}, "
              f"with 1-bit correction {t.base_fix.sum()} / {t.beam_fix.sum()}, copy {t_copy:.2f} s, card {t_run:.3f} s = {n / FS / t_run:.0f}x real time", flush=True)
        if a.check:
            ok &= check(t, os.path.join(a.check, chunk + ".csv"))
    print(f"total: baseline {base}, beamforming {beam}, gain {100 * (beam / max(base, 1) - 1):+.1f}% | with 1-bit correction: "
          f"baseline {base_f}, beamforming {beam_f}, gain {100 * (beam_f / max(base_f, 1) - 1):+.1f}%")
    sys.exit(not ok)


if __name__ == "__main__":
    main()
