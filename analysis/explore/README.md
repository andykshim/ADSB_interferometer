# explore/

Experiments and sanity checks, in the order they were done. Not part of the pipeline. Each folder's README says why it was run and what it found.

| Folder | Question |
|---|---|
| `coherence_check/` | Are rx1 and rx2 in step? |
| `one_message/` | How does one ADS-B message decode by hand? |
| `phase_cancel/` | Is the phase difference between antennas steady? |
| `beamforming/` | Does combining the antennas by phase before decoding find more messages? |
| `hw_sweep/` | Which threshold, phase shifts and start times should the FPGA use? |
| `alpha_max_beta_min/` | Which signal-strength formula should the FPGA use? |
| `a53db2_echo/` | Why does the baseline miss aircraft A53DB2 (0 vs 78 messages)? |
| `amp_weights/` | Do amplitude weights (powers of 2) help the card's phase-only beams? |

`hw_sweep/` reuses code from `beamforming/`, and `alpha_max_beta_min/` reuses both.
