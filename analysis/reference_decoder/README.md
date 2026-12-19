# Reference decoder (dump1090-fa)

**Why:** check our decoder against a mature one, and see whether beamforming also helps a good decoder.

**Found** (3 full recordings, DF17/18):
- dump1090 on the 4 beams finds +10.4% more messages than on either antenna alone (+8.6% with its 1-bit correction).
- Our decoder is the weak link: dump1090 on all 6 streams gets +44% over our card (+67% with correction). Of dump1090's
  messages, our detector never opened a burst for 18% (half while busy with another burst), and we don't correct errors.
- Software estimate of adding dump1090's ideas to our design (`estimate_features.py`, 10 recordings): 1-bit correction
  +14.2% baseline / +10.5% beamforming; a second burst context +4%. The 1-bit correction is now in the card design.
- Details: `REPORT.md` section 6.

**Files:**
- `streams.py RX1 OUT_DIR [S]`: writes 6 SC16 streams: rx1, rx2 and the 4 shifted sums (rx1 + jᵏ·rx2)/2.
- `union.py DIR`: counts DF17/18 from dump1090's `--mlat` output; the same message in two streams (same hex within 20 samples)
  counts once.
- `run.sh BINARY RX1 WORK [S]`: streams → dump1090 `--no-fix`, then `--fix` → union; deletes the streams after (~6 GB per
  full recording in WORK).
- `estimate_features.py OUT RX1 [S]`: the card's exact Python model plus A (1-bit correction) and B (second burst context).

**Run:**

    git clone https://github.com/flightaware/dump1090
    make -C dump1090 RTLSDR=no BLADERF=no HACKRF=no LIMESDR=no SOAPYSDR=no
    analysis/reference_decoder/run.sh dump1090/dump1090 adsb/dec09/<recording>_rx1.dat /tmp/work
    python3 analysis/reference_decoder/estimate_features.py analysis/results/features adsb/dec09/<recording>_rx1.dat
