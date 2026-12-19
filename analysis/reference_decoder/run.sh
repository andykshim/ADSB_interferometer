#!/bin/bash
# dump1090-fa as a reference decoder on one recording: each antenna, the 4 phase-shifted sums, error correction off and on.
# Usage: run.sh DUMP1090_BINARY RX1.dat WORK_DIR [MAX_SECONDS]      (needs ~6 GB in WORK_DIR for a full recording; deleted after)
set -e
B=$1; F=$2; W=$3; S=$4
HERE=$(dirname "$0")
mkdir -p "$W"
python3 "$HERE/streams.py" "$F" "$W" $S
for fix in no-fix fix; do
  for s in rx1 rx2 s0 s90 s180 s270; do
    "$B" --ifile "$W/$s.dat" --iformat SC16 --mlat --$fix 2>/dev/null | grep -iE '^@[0-9a-f]{40};' > "$W/$s.mlat" &
  done; wait
  echo "$(basename "$F" | cut -d_ -f2 | cut -c10-15) --$fix: $(python3 "$HERE/union.py" "$W")"
done
rm -f "$W"/*.dat "$W"/*.mlat
