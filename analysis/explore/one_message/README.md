# One message, decoded by hand

**Why:** to learn how an ADS-B message goes from raw IQ to bits before writing a full decoder.

**Found:** preamble → bits → CRC works on one real message (A313BF). A single channel's phase drifts ~200° over the message (`one_message.png`).

**Run:** `python3 analysis/explore/one_message/one_message.py RX1 out.png`
