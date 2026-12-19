# kernel/

The wrapper that connects the decoder core to the U55C's memory. The core (`matlab/beamform/adsb_beamform_pipe.m` → Verilog) is used as is.

```
HBM rx1 ─┐
         ├─► adsb_read ──64-bit stream──► adsb_core_axis ──512-bit stream──► adsb_write ─► HBM records
HBM rx2 ─┘   (C++, HLS)                   (Verilog + core)                   (C++, HLS)
```

| File | What |
|---|---|
| `adsb_read.cpp` | Reads both recordings; sends the threshold, then one sample pair per clock |
| `adsb_core_axis.v` | Resets the core for each run, pauses it when either side isn't ready, flushes the end, packs records. Stream and record formats are at the top of the file |
| `adsb_write.cpp` | Stores records. Word 0 of the output buffer is a summary: samples, messages found, messages stored |
| `adsb_mem.h` | Interfaces of the two C++ kernels |
| `package_core.tcl` | Packages the shell + core as `adsb_core_axis.xo`: `vivado -mode batch -source package_core.tcl` |
| `link.cfg`, `build_server.sh` | Link the three `.xo` files for the card: `./build_server.sh hw_emu\|hw PLATFORM` (Linux server) |
| `build_hls.tcl` | Tests and packages both C++ kernels: `vitis_hls -f build_hls.tcl` |
| `tb/` | Tests: `tb_mem.cpp` (reader, writer); `tb_core_axis.v` + `check_core_axis.py` (shell + core on real data vs MATLAB) |
| `../vivado/synth_shell.tcl` | Place & route of the shell + core |

Tools run on Windows: copy the files to a folder on C: first.

**Swapping the core** needs no changes here if its ports stay the same and its latency stays under 32 clocks (`FLUSH_N`; 17 now). Record words 13–14 (fix mask, fixed flag) were added with the 1-bit correction.

The host program is in `../host/`.

**Done:** `v++` link and hardware emulation on hft06 (`server/`), card runs on hft03 (`../host/`): card == software, also with the 1-bit correction.
