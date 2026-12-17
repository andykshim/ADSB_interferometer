#!/bin/bash
# Copy the useful logs and reports of build/<target>/ into server_logs/<target>/<date_time>/. Does NOT commit or push.
# Runs at the end of run.sh; can also be run by hand, e.g. for a build that is still going: ./server/collect.sh hw
T=${1:?usage: collect.sh hw_emu|hw}
R=$(cd "$(dirname "$0")/.." && pwd); B=$R/build/$T
D=server_logs/$T/$(date +%m%d_%H%M); mkdir -p "$R/$D"
cp "$B/STATUS" "$R/$D/" 2>/dev/null
tail -c 2000000 "$B/build.log" > "$R/$D/build.log" 2>/dev/null
# reports and logs, flattened into one folder; nothing over 20 MB
find "$B" -type f -size -20M \( -name "*timing_summary*.rpt" -o -name "*utilization*.rpt" -o -name "*.xclbin.info" -o -name "*.log" \
     -o -name "system_estimate*" -o -name "*_csynth.rpt" -o -name "link_summary*" \) ! -path "$B/build.log" | while read -r f; do
    cp "$f" "$R/$D/$(echo "${f#$B/}" | tr / _)"
done
grep -rhE "^(ERROR|CRITICAL WARNING)|\[v\+\+ [0-9-]+\] ERROR" "$R/$D" 2>/dev/null | sort | uniq -c | sort -rn | head -50 > "$R/$D/ERRORS.txt"
echo "collected $(du -sh "$R/$D" | cut -f1) in $D"
echo "to send: look it over, then:  cd $R && git add $D && git commit -m \"$T logs\" && git pull --rebase && git push"
