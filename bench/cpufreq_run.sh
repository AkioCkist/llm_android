#!/usr/bin/env bash
# Đo llama-bench một mô hình và ghi xung CPU cùng lúc, để so sánh lúc cắm sạc và lúc chạy pin.
#   ANDROID_SERIAL=<ip>:5555 bash bench/cpufreq_run.sh pin     # máy chạy pin
#   ANDROID_SERIAL=<ip>:5555 bash bench/cpufreq_run.sh sac     # máy đang cắm sạc
# Ghi: CSV của llama-bench, mẫu xung CPU mỗi 0,5 giây (xung hiện tại và mức trần của 2 cụm nhân),
# và time_in_state trước/sau (thời gian chạy ở từng mức xung).
set -euo pipefail

LABEL=${1:?Cần nhãn: pin hoặc sac}
MODEL=${MODEL:-qwen2.5-1.5b-instruct-q4_0.gguf}
HERE="$(dirname "$0")"
OUT="$HERE/results/cpufreq-$LABEL-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
D=/data/local/tmp/llama
P=/sys/devices/system/cpu/cpufreq

trap 'bash "$HERE/device.sh" restore | tee -a "$OUT/run.log"' EXIT
bash "$HERE/device.sh" prepare | tee "$OUT/run.log"
bash "$HERE/device.sh" wait_cool 1200 40 | tail -1 | tee -a "$OUT/run.log" || true
bash "$HERE/device.sh" status | tee -a "$OUT/run.log"

adb shell "
cat $P/policy0/stats/time_in_state > $D/tis0_before.txt; cat $P/policy4/stats/time_in_state > $D/tis4_before.txt
( while true; do echo \"\$(date +%s.%N) \$(cat $P/policy0/scaling_cur_freq) \$(cat $P/policy0/scaling_max_freq) \$(cat $P/policy4/scaling_cur_freq) \$(cat $P/policy4/scaling_max_freq)\"; sleep 0.5; done > $D/freq.txt ) &
SP=\$!
cd $D && LD_LIBRARY_PATH=bin ./bin/llama-bench -m models/$MODEL -t 4,8 -p 128 -n 64 -r 3 --delay 10 -o csv > $D/bench.csv 2> $D/bench.err
kill \$SP
cat $P/policy0/stats/time_in_state > $D/tis0_after.txt; cat $P/policy4/stats/time_in_state > $D/tis4_after.txt
" </dev/null

for f in freq.txt bench.csv bench.err tis0_before.txt tis4_before.txt tis0_after.txt tis4_after.txt; do
  MSYS_NO_PATHCONV=1 adb pull "$D/$f" "$OUT/$f" >/dev/null
done
bash "$HERE/device.sh" status | tee -a "$OUT/run.log"
echo "Xong: $OUT"
