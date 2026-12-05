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

# Bộ ghi xung dừng bằng tệp cờ "stop" thay vì kill (kill làm dừng luôn shell chính ở lần chạy đầu).
# Dùng read và \$EPOCHREALTIME (lệnh có sẵn của shell) để không phải tạo tiến trình mới mỗi mẫu.
adb shell "
cd $D; rm -f stop freq.txt bench.csv bench.err tis*.txt
cat $P/policy0/stats/time_in_state > tis0_before.txt; cat $P/policy4/stats/time_in_state > tis4_before.txt
( while [ ! -f stop ]; do read c0 < $P/policy0/scaling_cur_freq; read m0 < $P/policy0/scaling_max_freq; read c4 < $P/policy4/scaling_cur_freq; read m4 < $P/policy4/scaling_max_freq; echo \"\$EPOCHREALTIME \$c0 \$m0 \$c4 \$m4\"; sleep 0.5; done > freq.txt ) &
LD_LIBRARY_PATH=bin ./bin/llama-bench -m models/$MODEL -t 4,8 -p 128 -n 64 -r 3 --delay 10 -o csv > bench.csv 2> bench.err
touch stop; sleep 1
cat $P/policy0/stats/time_in_state > tis0_after.txt; cat $P/policy4/stats/time_in_state > tis4_after.txt
true
" </dev/null || echo "CẢNH BÁO: adb shell trả mã lỗi, vẫn kéo tệp về." | tee -a "$OUT/run.log"

for f in freq.txt bench.csv bench.err tis0_before.txt tis4_before.txt tis0_after.txt tis4_after.txt; do
  MSYS_NO_PATHCONV=1 adb pull "$D/$f" "$OUT/$f" >/dev/null
done
bash "$HERE/device.sh" status | tee -a "$OUT/run.log"
echo "Xong: $OUT"
