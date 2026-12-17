# original/

The first full design: simple sum of both antennas, |I|+|Q| strength, 8 start times, not pipelined.
Kept as the **baseline** for the message counts and the FPGA comparison. Meets 100 MHz (28k LUTs), not 300 MHz.

| File | What |
|---|---|
| `adsb_pipeline.m`, `run_pipeline.m` | Float version, compared with the Python golden decoder |
| `adsb_pipeline_hdl.m`, `run_pipeline_hdl.m` | Integer version that becomes hardware, compared with the float version |
| `gen_hdl.m`, `tb_adsb_pipeline_hdl.m` | Generate the Verilog and its test bench |

20 s of data: 2,007 records, 87% of the golden messages. Build steps are in `DIARY.md` (2026-12-15).
