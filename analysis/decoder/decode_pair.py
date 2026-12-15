"""Decode every ADS-B (DF17/18) message in a matched rx1/rx2 pair and measure the
inter-channel phase for each one.

Output: one CSV row per CRC-valid message:
    t_abs, t_rel, sample, icao, df, typecode, altitude_ft, lat, lon,
    phase_deg  (angle of sum rx1*conj(rx2) over the message's pulse samples; RAW: still
                includes the fixed inter-channel cable/LO offset, so calibrate before converting to AoA),
    phase_std_deg, rho (|normalized correlation|), snr1_db, snr2_db, n_pulse, hex

Known limitation: overlapping replies merge into one burst and only the leading
message can be decoded (matters in dense traffic near airports).

Usage:
    python decode_pair.py RX1.dat RX2.dat OUT.csv [max_seconds]
"""
import sys
import re
from datetime import datetime, timezone

import numpy as np
import pandas as pd
import pyModeS

FS = 2.4e6
SPU = FS / 1e6                       # samples per microsecond
MSG_US = 120                         # 8 us preamble + 112 bits
BLOCK_S = 5.0                        # process the file in 5 s blocks
OVERLAP = int(130 * SPU)             # so a message straddling a block edge is not lost
PREROLL = 20                         # samples loaded before each block (onset needs 10 samples of history)
COLUMNS = ["t_abs", "t_rel", "sample", "icao", "df", "typecode", "altitude_ft", "lat", "lon",
           "phase_deg", "phase_std_deg", "rho", "snr1_db", "snr2_db", "n_pulse", "hex"]
THRESH_X_NOISE = 6.0                 # burst threshold relative to median magnitude
OFFSETS = np.arange(-3.0, 2.01, 0.1) # fractional start search around burst onset (samples); +2 edge: some starts exceed +1
_HALF = np.linspace(0, 0.5 * SPU, 5, endpoint=False)
_GEN = 0x1FFF409


def crc_ok(v: int) -> bool:
    """Mode S CRC over a 112-bit integer: remainder 0 means valid."""
    for i in range(111, 23, -1):
        if v >> i & 1:
            v ^= _GEN << (i - 24)
    return (v & 0xFFFFFF) == 0


def chunk_start_time(path: str) -> float:
    """Second timestamp in the filename = chunk start (treated as UTC; real timezone unknown)."""
    stamps = re.findall(r"(\d{8}T\d{6})\.(\d+)", path)
    (ymdhms, frac) = stamps[1] if len(stamps) > 1 else stamps[0]
    dt = datetime.strptime(ymdhms, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)
    return dt.timestamp() + float("0." + frac)


def load_block(mm, a, n):
    x = np.asarray(mm[2 * a: 2 * (a + n)], dtype=np.float32).reshape(-1, 2) / 2048.0
    return x[:, 0] + 1j * x[:, 1]


def find_bursts(mag, thresh, min_len=int(60 * SPU), max_gap=int(5 * SPU)):
    # max_gap must exceed the 3 us silence between preamble end (5 us) and first data pulse (8 us);
    # with 3 us (7 samples) about half of all messages were split and lost.
    idx = np.flatnonzero(mag > thresh)
    if idx.size == 0:
        return np.empty(0, int)
    brk = np.flatnonzero(np.diff(idx) > max_gap)
    starts = np.r_[idx[0], idx[brk + 1]]
    ends = np.r_[idx[brk], idx[-1]] + 1
    return starts[(ends - starts) >= min_len]


def demod_candidates(mag, onset):
    """Demodulate 112 bits for every candidate start offset at once.
    Returns (starts[k], bits[k,112]) where starts are fractional sample indices."""
    starts = onset + OFFSETS
    # half-bit windows: for each candidate, 224 half-bits, 5 interpolation points each
    t = (starts[:, None] + (8 + 0.5 * np.arange(224))[None, :] * SPU)[:, :, None] + _HALF
    lv = np.interp(t.ravel(), np.arange(len(mag)), mag).reshape(len(starts), 224, 5).mean(2)
    bits = (lv[:, 0::2] > lv[:, 1::2]).astype(np.uint8)
    return starts, bits


def bits_to_int(b):
    return int("".join("1" if x else "0" for x in b), 2)


def decode_pair(f1, f2, out, max_s=None):
    m1 = np.memmap(f1, dtype="<i2", mode="r")
    m2 = np.memmap(f2, dtype="<i2", mode="r")
    total = min(len(m1), len(m2)) // 2
    if max_s:
        total = min(total, int(max_s * FS))
    t0_abs = chunk_start_time(f1)
    pipe = pyModeS.PipeDecoder()
    rows, n_bursts = [], 0
    block = int(BLOCK_S * FS)

    for a in range(0, total, block):
        a0 = max(a - PREROLL, 0)                 # load a little before the block so onsets at its very start are usable
        n = min(block + OVERLAP + (a - a0), total - a0)
        r1, r2 = load_block(m1, a0, n), load_block(m2, a0, n)
        mag = np.abs(r1) + np.abs(r2)          # non-coherent combine for detection/demod
        noise = np.median(mag)
        n1, n2 = np.median(np.abs(r1)), np.median(np.abs(r2))
        onsets = find_bursts(mag, THRESH_X_NOISE * noise)
        # each burst belongs to exactly one block: onset (absolute) in [a, a+block)
        onsets = onsets[(onsets >= 10) & (onsets + a0 >= a) & (onsets + a0 < a + block)
                        & (onsets + MSG_US * SPU + 10 < n)]
        n_bursts += len(onsets)

        for on in onsets:
            w0 = on - 10
            starts, bits = demod_candidates(mag[w0: w0 + int(MSG_US * SPU) + 30], 10)
            starts = starts + w0
            df = bits[:, 0] * 16 + bits[:, 1] * 8 + bits[:, 2] * 4 + bits[:, 3] * 2 + bits[:, 4]
            good = [k for k in np.flatnonzero((df == 17) | (df == 18)) if crc_ok(bits_to_int(bits[k]))]
            if not good:
                continue
            k = good[len(good) // 2]                       # middle of the valid offset range
            start = starts[k]
            hexmsg = "%028X" % bits_to_int(bits[k])

            # phase over the message's pulse samples
            s, e = int(np.floor(start)), int(np.ceil(start + MSG_US * SPU))
            a1, a2, mg = r1[s:e], r2[s:e], mag[s:e]
            pulse = mg > 0.5 * np.percentile(mg, 95)
            c = a1[pulse] * np.conj(a2[pulse])
            cs = c.sum()
            rho = np.abs(cs) / np.sqrt((np.abs(a1[pulse]) ** 2).sum() * (np.abs(a2[pulse]) ** 2).sum())
            dev = np.angle(c * np.conj(cs))

            t_rel = (a0 + start) / FS
            d = pipe.decode(hexmsg, timestamp=t0_abs + t_rel)
            rows.append(dict(
                t_abs=t0_abs + t_rel, t_rel=round(t_rel, 7), sample=round(a0 + start, 1),
                icao=d.get("icao"), df=d.get("df"), typecode=d.get("typecode"),
                altitude_ft=d.get("altitude"), lat=d.get("latitude"), lon=d.get("longitude"),
                phase_deg=np.degrees(np.angle(cs)), phase_std_deg=np.degrees(np.std(dev)),
                rho=rho,
                snr1_db=20 * np.log10(np.abs(a1[pulse]).mean() / n1),
                snr2_db=20 * np.log10(np.abs(a2[pulse]).mean() / n2),
                n_pulse=int(pulse.sum()), hex=hexmsg,
            ))
        print(f"  {min(a + block, total) / FS:6.1f} s  bursts={n_bursts}  decoded={len(rows)}", flush=True)

    df = pd.DataFrame(rows, columns=COLUMNS).drop_duplicates(subset=["hex", "sample"])
    df.to_csv(out, index=False)
    print(f"bursts {n_bursts}, DF17/18 decoded {len(df)}, aircraft {df.icao.nunique()}, "
          f"with position {df.lat.notna().sum()}  → {out}")


if __name__ == "__main__":
    a = sys.argv[1:]
    decode_pair(a[0], a[1], a[2], float(a[3]) if len(a) > 3 else None)
