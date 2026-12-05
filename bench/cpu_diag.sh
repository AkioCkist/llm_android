#!/usr/bin/env bash
# Chẩn đoán ngắn: llama-bench chạy trên nhân nào, các nhân có bị tắt không, xung bao nhiêu.
#   ANDROID_SERIAL=<ip>:5555 bash bench/cpu_diag.sh <nhãn>
# In: thời gian bận của từng nhân (từ /proc/stat), mặt nạ nhân đang bật, Cpus_allowed của llama-bench,
# và xung trung bình của cpu0 và cpu4 khi đang chạy.
set -euo pipefail
LABEL=${1:?Cần nhãn}
OUT="$(dirname "$0")/results/diag-$LABEL-$(date +%Y%m%d-%H%M%S).txt"
D=/data/local/tmp/llama
adb shell "
cd $D
echo \"== \$(dumpsys battery | grep -E 'AC powered|USB powered' | tr -s ' ' | tr '\n' ' ')\"
grep '^cpu[0-7]' /proc/stat > stat_before.txt
LD_LIBRARY_PATH=bin ./bin/llama-bench -m models/qwen2.5-1.5b-instruct-q4_0.gguf -t 4 -p 0 -n 64 -r 2 -o csv > diag_bench.csv 2>/dev/null &
BP=\$!
sleep 3
P=\$(pidof llama-bench)
echo \"llama-bench pid=\$P \$(grep Cpus_allowed_list /proc/\$P/status 2>/dev/null) cpuset=\$(cat /proc/\$P/cpuset 2>/dev/null)\"
i=0; while [ -d /proc/\$P ] && [ \$i -lt 120 ]; do
  read on < /sys/devices/system/cpu/online
  read f0 < /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
  read f4 < /sys/devices/system/cpu/cpu4/cpufreq/scaling_cur_freq 2>/dev/null || f4=offline
  echo \"mau online=\$on cpu0=\$f0 cpu4=\$f4\"
  sleep 0.5; i=\$((i+1))
done
wait \$BP
grep '^cpu[0-7]' /proc/stat > stat_after.txt
paste stat_before.txt stat_after.txt | awk '{b=\$2+\$3+\$4+\$7+\$8; a=\$13+\$14+\$15+\$18+\$19; printf \"%s ban=%ds\\n\", \$1, (a-b)/100}'
tail -1 diag_bench.csv | cut -d, -f12,40,41
true
" </dev/null | tr -d '\r' > "$OUT"
grep -v '^mau ' "$OUT"
echo "Mặt nạ nhân đang bật (số mẫu):"; grep '^mau ' "$OUT" | awk '{print $2}' | sort | uniq -c
echo "Xung cpu4 (số mẫu):"; grep '^mau ' "$OUT" | awk '{print $4}' | sort | uniq -c
echo "Lưu: $OUT"
