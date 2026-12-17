#!/bin/bash
# Build the card file on the Linux server. Usage: ./build_server.sh hw_emu|hw PLATFORM [BUILD_DIR]
# Source the Vitis and XRT settings first (server/run.sh does this). The core's Verilog is kernel/adsb_beamform_pipe.v:
# a copy of matlab/codegen/adsb_beamform_pipe/hdlsrc/adsb_beamform_pipe.v; copy it again after regenerating.
set -euo pipefail
target=$1; platform=$2; here=$(cd "$(dirname "$0")" && pwd); dir=${3:-$here/../build/$target}
mkdir -p "$dir/tb"; cp "$here"/*.cpp "$here"/*.h "$here"/*.tcl "$here"/*.v "$here"/link.cfg "$dir/"; cp "$here"/tb/tb_mem.cpp "$dir/tb/"
cd "$dir"
vitis_hls -f build_hls.tcl
vivado -mode batch -source package_core.tcl
v++ --link --target "$target" --platform "$platform" --config link.cfg --save-temps --output "adsb_$target.xclbin" \
    adsb_read.xo adsb_core_axis.xo adsb_write.xo
if [ "$target" = hw_emu ]; then emconfigutil --platform "$platform"; fi
ls -la "adsb_$target.xclbin"
