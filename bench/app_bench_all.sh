#!/usr/bin/env bash
# Chạy benchmark trong app (tiền cảnh) cho nhiều mô hình, thứ tự ngẫu nhiên, rồi gom kết quả vào một CSV.
#   ANDROID_SERIAL=<ip>:5555 NR=5 bash bench/app_bench_all.sh <nhãn>
# Mỗi mô hình gọi app_bench.sh (chuẩn bị máy, chờ nguội, chạy, khôi phục).
set -uo pipefail
LABEL=${1:?Cần nhãn, ví dụ pin}
HERE="$(dirname "$0")"
STAMP=$(date +%Y%m%d-%H%M%S)
SUM="$HERE/results/app-all-$LABEL-$STAMP.csv"
MODELS=(
  qwen2.5-0.5b-instruct-q4_k_m.gguf
  qwen2.5-1.5b-instruct-q4_0.gguf
  qwen2.5-1.5b-instruct-q4_k_m.gguf
  qwen2.5-1.5b-instruct-q8_0.gguf
  qwen2.5-3b-instruct-q4_k_m.gguf
)
ORDER=$(printf '%s\n' "${MODELS[@]}" | shuf)
echo "Thứ tự: $(echo $ORDER)"
echo "thu_tu,mo_hinh,test,tps,std,thu_muc" > "$SUM"
i=0
for m in $ORDER; do
  i=$((i+1))
  echo "== [$i/5] $m"
  out=$(bash "$HERE/app_bench.sh" "$LABEL" "$m" 2>&1); echo "$out" | tail -8
  dir=$(echo "$out" | sed -n 's/^Xong: //p' | tail -1)
  # Dòng kết quả dạng: | qwen2 1.5B Q4_0 | 0.987GiB | 1.78B | CPU | pp 128 | 24.4 ± 0.68 |
  [ -n "$dir" ] && grep -E "\| (pp|tg) [0-9]+ \|" "$dir/logcat.txt" | sed -E 's/.*\| (pp|tg) ([0-9]+) \| ([0-9.]+) ± ([0-9.]+) \|.*/\1\2,\3,\4/' | while IFS=, read -r t v s; do echo "$i,$m,$t,$v,$s,$dir" >> "$SUM"; done
done
echo "== Tổng hợp: $SUM"; cat "$SUM"
