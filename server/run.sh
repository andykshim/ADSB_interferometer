#!/bin/bash
# On hft06, inside tmux:  ./server/run.sh hw_emu   or   ./server/run.sh hw
# Builds into build/<target>/, then copies the logs to server_logs/ (server/collect.sh). Nothing is committed or pushed.
# Progress: cat build/<target>/STATUS    Full output: tail -f build/<target>/build.log
T=${1:?usage: run.sh hw_emu|hw}
R=$(cd "$(dirname "$0")/.." && pwd); B=$R/build/$T
PLATFORM=xilinx_u55c_gen3x16_xdma_3_202210_1
source /tools/Xilinx/Vitis/2024.2/settings64.sh
source /opt/xilinx/xrt/setup.sh > /dev/null
mkdir -p "$B"; t0=$(date +%s)
echo "$T started $(date '+%F %T') at commit $(git -C "$R" rev-parse --short HEAD)" > "$B/STATUS"
"$R/kernel/build_server.sh" "$T" "$PLATFORM" "$B" > "$B/build.log" 2>&1
rc=$?
echo "$T finished $(date '+%F %T'): $([ $rc = 0 ] && echo SUCCESS || echo "FAILED (exit $rc)"), $(( ($(date +%s) - t0) / 60 )) min" >> "$B/STATUS"
cat "$B/STATUS"
"$R/server/collect.sh" "$T"
