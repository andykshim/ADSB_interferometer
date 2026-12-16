"""Find one strong ADS-B message in an rx1 file, demodulate it by hand, check CRC, and plot it."""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FS = 2.4e6
SPU = FS / 1e6                      # samples per microsecond (2.4)
PREAMBLE_US = [0.0, 1.0, 3.5, 4.5]  # pulse start times, each 0.5 us wide

def crc24(bits):
    """Mode S CRC (generator 0x1FFF409). Remainder 0 over all 112 bits = valid."""
    v = int("".join(map(str, bits)), 2)
    gen = 0x1FFF409
    for i in range(111, 23, -1):
        if v >> i & 1:
            v ^= gen << (i - 24)
    return v & 0xFFFFFF

def level(mag, t_us):
    """Mean magnitude over the half-microsecond starting at t_us (fractional samples, interpolated)."""
    ts = t_us * SPU + np.linspace(0, 0.5 * SPU, 5, endpoint=False)
    return np.interp(ts, np.arange(len(mag)), mag).mean()

_OFF = np.linspace(0, 0.5 * SPU, 5, endpoint=False)
def demod(mag, t0):
    """Compare mean magnitude in 1st vs 2nd half of each 1-us bit (fractional-sample interpolation)."""
    halves = (t0 + 8 + 0.5 * np.arange(224))[:, None] * SPU + _OFF   # 224 half-bits x 5 points
    lv = np.interp(halves.ravel(), np.arange(len(mag)), mag).reshape(224, 5).mean(1)
    return list((lv[0::2] > lv[1::2]).astype(int))

def main(path, out):
    raw = np.memmap(path, dtype="<i2", mode="r")[: int(10 * FS) * 2]   # first 10 s
    x = raw.astype(np.float32).reshape(-1, 2) / 2048.0
    iq = x[:, 0] + 1j * x[:, 1]
    mag = np.abs(iq)
    noise = np.median(mag)

    # try candidate start points at strong samples; refine start in 0.1-sample steps; accept on CRC
    above = np.flatnonzero(mag > 15 * noise)
    cands = above[np.r_[True, np.diff(above) > 300]][:2000]     # first strong sample of each burst
    best = None
    for c in cands:
        for start in np.arange(c - 6, c + 2, 0.1):
            t0 = start / SPU
            seg = mag[int(start) - 5 : int(start) + int(121 * SPU)]
            if len(seg) < 280:
                continue
            bits = demod(mag[int(start) - 20: int(start) + 320], (start - (int(start) - 20)) / SPU)
            if bits[:5] == [1, 0, 0, 0, 1] and crc24(bits) == 0:   # DF17 (ADS-B) + valid CRC
                best = (start, bits); break
        if best:
            break
    if not best:
        print("no valid DF17 message found"); return
    start, bits = best
    hexmsg = "%028X" % int("".join(map(str, bits)), 2)
    print(f"found message at sample {start:.1f} ({start/FS*1e3:.3f} ms)")
    print("hex:", hexmsg)
    print("DF (downlink format) =", int("".join(map(str, bits[:5])), 2), "(17 = ADS-B)")
    print("ICAO address =", hexmsg[2:8])
    print("type code =", int("".join(map(str, bits[32:37])), 2),
          "(1-4 ident, 9-18 airborne position, 19 velocity)")
    print("CRC remainder = 0 → valid")

    s0 = int(start) - 10
    n = int(122 * SPU) + 20
    t = (np.arange(s0, s0 + n) - start) / SPU
    fig, ax = plt.subplots(3, 1, figsize=(16, 9), sharex=False)

    ax[0].plot(t, iq.real[s0:s0+n], lw=0.8, label="I")
    ax[0].plot(t, iq.imag[s0:s0+n], lw=0.8, label="Q")
    ax[0].plot(t, mag[s0:s0+n], "k", lw=1.2, label="|IQ| magnitude")
    ax[0].set(title=f"Raw IQ of one ADS-B message (ICAO {hexmsg[2:8]}): 120 µs, 2.4 samples/µs",
              xlabel="µs from message start"); ax[0].legend(loc="upper right")

    z = slice(0, int(26 * SPU) + 12)
    ax[1].plot(t[z], mag[s0:s0+n][z], "k.-", lw=1)
    for p in PREAMBLE_US:
        ax[1].axvspan(p, p + 0.5, color="orange", alpha=0.3)
    for k in range(16):
        b = bits[k]
        x0 = 8 + k + (0 if b else 0.5)
        ax[1].axvspan(x0, x0 + 0.5, color="green" if b else "blue", alpha=0.15)
        ax[1].text(8 + k + 0.5, ax[1].get_ylim()[1] * 0.9, str(b), ha="center", fontsize=11)
    ax[1].set(title="Zoom: preamble (orange) then bits. Pulse in 1st half → 1 (green), 2nd half → 0 (blue). Dots = samples",
              xlabel="µs from message start", ylabel="magnitude")

    ph = np.degrees(np.angle(iq[s0:s0+n]))
    strong = mag[s0:s0+n] > 0.5 * mag[s0:s0+n].max()
    ax[2].plot(t[strong], ph[strong], ".", ms=3)
    ax[2].set(title="Phase of the strong samples (this is what beamforming compares between rx1 and rx2)",
              xlabel="µs from message start", ylabel="phase (deg)")
    fig.tight_layout(); fig.savefig(out, dpi=110)
    print("saved", out)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
