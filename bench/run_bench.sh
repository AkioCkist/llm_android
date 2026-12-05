#!/usr/bin/env bash
# Đo tốc độ llama.cpp trên Galaxy A51 qua adb (chạy từ Git Bash trên máy tính).
# Yêu cầu: llama-bench trong /data/local/tmp/llama/bin, mô hình trong /data/local/tmp/llama/models.
# Nên chạy qua adb Wi-Fi và rút cáp, để máy không sạc khi đo:
#   ANDROID_SERIAL=<ip>:5555 bash bench/run_bench.sh
# Trước mỗi mô hình: chờ máy nguội về Thermal Status 0 và chip <= COOL_C. Thứ tự mô hình được xáo ngẫu nhiên.
set -euo pipefail

DEV_DIR=/data/local/tmp/llama
HERE="$(dirname "$0")"
OUT_DIR="$HERE/results"
STAMP=$(date +%Y%m%d-%H%M%S)
CSV="$OUT_DIR/bench-$STAMP.csv"
LOG="$OUT_DIR/bench-$STAMP.log"
mkdir -p "$OUT_DIR"

MODELS=(
  qwen2.5-0.5b-instruct-q4_k_m.gguf
  qwen2.5-1.5b-instruct-q4_0.gguf
  qwen2.5-1.5b-instruct-q4_k_m.gguf
  qwen2.5-1.5b-instruct-q8_0.gguf
  qwen2.5-3b-instruct-q4_k_m.gguf
)
THREADS=4,8      # 4 = số nhân A73, 8 = tất cả nhân
N_PROMPT=128     # tốc độ đọc prompt (pp)
N_GEN=64         # tốc độ sinh token (tg)
REPS=5
DELAY=30         # giây nghỉ giữa các test trong cùng một mô hình
COOL_C=40        # ngưỡng nhiệt độ chip (°C) trước mỗi mô hình
COOL_MAX=1200    # chờ nguội tối đa (giây)
MIN_BATT=30      # dừng nếu pin dưới mức này (%)

state() {
  adb shell 'b=$(dumpsys battery); echo "pin=$(echo "$b" | grep "  level" | head -1 | tr -dc 0-9)% nhiet_pin=$(echo "$b" | grep temperature | head -1 | tr -dc 0-9) usb=$(echo "$b" | grep "USB powered" | head -1 | cut -d: -f2) ac=$(echo "$b" | grep "AC powered" | head -1 | cut -d: -f2)"; dumpsys thermalservice | grep -E "^Thermal Status|mName=AP" | head -2; grep MemAvailable /proc/meminfo' </dev/null | tr -d '\r'
}
batt() { adb shell 'dumpsys battery | grep "  level" | head -1' </dev/null | tr -dc 0-9; }

trap 'bash "$HERE/device.sh" restore | tee -a "$LOG"' EXIT   # luôn trả lại cài đặt máy, kể cả khi lỗi giữa chừng
bash "$HERE/device.sh" prepare | tee "$LOG"

ORDER=$(printf '%s\n' "${MODELS[@]}" | shuf)
{
  echo "== Bắt đầu $STAMP, thiết bị ${ANDROID_SERIAL:-mặc định}"
  adb shell getprop ro.build.display.id </dev/null | tr -d '\r'
  echo "Thứ tự mô hình (ngẫu nhiên):"; echo "$ORDER" | nl
  state
} | tee -a "$LOG"
if state | grep -q "usb= true\|ac= true"; then echo "CẢNH BÁO: máy đang sạc, số liệu nhiệt và tốc độ sẽ bị ảnh hưởng." | tee -a "$LOG"; fi

first=1
for m in $ORDER; do
  b=$(batt); if [ "${b:-0}" -lt $MIN_BATT ]; then echo "Dừng: pin còn $b%." | tee -a "$LOG"; break; fi
  echo "== $m" | tee -a "$LOG"
  bash "$HERE/device.sh" wait_cool $COOL_MAX $COOL_C 2>&1 | tail -1 | tee -a "$LOG" || true
  echo "-- trước:" | tee -a "$LOG"; state | tee -a "$LOG"
  t0=$(date +%s)
  out=$(adb shell "cd $DEV_DIR && LD_LIBRARY_PATH=bin ./bin/llama-bench -m models/$m -t $THREADS -p $N_PROMPT -n $N_GEN -r $REPS --delay $DELAY -o csv" </dev/null 2>>"$LOG" | tr -d '\r')
  echo "-- sau ($(( $(date +%s) - t0 ))s):" | tee -a "$LOG"; state | tee -a "$LOG"
  if [ $first -eq 1 ]; then echo "$out" > "$CSV"; first=0; else echo "$out" | tail -n +2 >> "$CSV"; fi
done

echo "== Xong. Kết quả: $CSV" | tee -a "$LOG"
