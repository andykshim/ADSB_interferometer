# server/

Scripts for the lab servers (hft06 builds; hft01/02/03/05 have the U55C cards). Files move through git. The scripts
never commit or push: you do that by hand after looking at what was collected.

**First time on hft06**
```bash
git clone https://github.com/andykshim/ADSB_interferometer.git ~/IE497
```
(Any folder name works; the commands below assume `~/IE497`.)

**Build** (inside `tmux`, so it survives a dropped session)
```bash
cd ~/IE497 && git pull
tmux new -s build
./server/run.sh hw_emu        # emulation: ~4 min
# Ctrl-b c   (new tmux window)
./server/run.sh hw            # card build: ~40 min
# Ctrl-b d   (detach; reattach later with: tmux attach -t build)
```
Check progress: `cat ~/IE497/build/*/STATUS`. When a build ends, its logs are copied to `server_logs/<target>/<date_time>/`
(`ERRORS.txt` first). To send them back: look them over, then
```bash
git add server_logs/... && git commit -m "hw logs" && git pull --rebase && git push
```

Tools used: Vitis 2024.2 (`/tools/Xilinx/Vitis/2024.2`), XRT (`/opt/xilinx/xrt`), platform `xilinx_u55c_gen3x16_xdma_3_202210_1`.
