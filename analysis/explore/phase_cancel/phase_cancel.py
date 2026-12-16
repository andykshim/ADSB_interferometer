"""Plot phase of rx1, rx2 and phase(rx1*conj(rx2)) for one message (the one found by one_message.py)."""
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FS = 2.4e6; SPU = FS / 1e6

def load(path, n):
    x = np.memmap(path, dtype="<i2", mode="r")[: 2 * n].astype(np.float32).reshape(-1, 2) / 2048.0
    return x[:, 0] + 1j * x[:, 1]

f1, f2, start, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
s0 = int(start) - 10; n = int(122 * SPU) + 20
r1 = load(f1, s0 + n)[s0:]; r2 = load(f2, s0 + n)[s0:]
t = (np.arange(s0, s0 + n) - start) / SPU
strong = np.minimum(np.abs(r1), np.abs(r2)) > 0.5 * np.abs(r1).max()

p1 = np.degrees(np.unwrap(np.angle(r1[strong])))
p2 = np.degrees(np.unwrap(np.angle(r2[strong])))
d = np.degrees(np.angle(r1[strong] * np.conj(r2[strong])))
print(f"rx1 phase span: {p1.max()-p1.min():.0f} deg, rx2 span: {p2.max()-p2.min():.0f} deg")
print(f"difference: mean {np.degrees(np.angle(np.mean(np.exp(1j*np.radians(d))))):.1f} deg, std {np.std(d):.1f} deg")

fig, ax = plt.subplots(2, 1, figsize=(14, 7), sharex=True)
ax[0].plot(t[strong], p1, ".", label="rx1 phase"); ax[0].plot(t[strong], p2, ".", label="rx2 phase")
ax[0].set(ylabel="deg", title="Each channel alone: phase drifts (transmitter vs Pluto oscillator)"); ax[0].legend()
ax[1].plot(t[strong], d, "k.")
ax[1].set(ylim=(-180, 180), ylabel="deg", xlabel="µs from message start",
          title="phase(rx1 · conj(rx2)): drift cancels, a constant is left (this encodes the angle of arrival)")
fig.tight_layout(); fig.savefig(out, dpi=110); print("saved", out)
