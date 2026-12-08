#!/usr/bin/env bash
# Phiên đo RQ3 (nhiệt khi dùng liên tục), đặc tả bench/android/dac-ta-app-benchmark.md, chế độ `rq3`:
#   3 cấu hình (1.5B Q4_0, 1.5B Q8_0, 3B Q4_0), mỗi cấu hình một lần mở app: nền 60 giây, 1 lượt khởi động,
#   rồi lặp prompt 128 + sinh 128 không nghỉ trong 20 phút. Trước mỗi cấu hình chờ máy nguội hẳn (device.sh wait_cool).
#   Chạy bằng pin, 1 vòng, thứ tự xáo theo mã phiên (in ra run.log).
#
# Cách dùng (điện thoại rút sạc, mở khoá màn hình, adb qua Wi-Fi hoặc USB):
#   ANDROID_SERIAL=192.168.2.61:5555 bash bench/rq3.sh            # mã phiên mặc định: rq3
#   ANDROID_SERIAL=192.168.2.61:5555 bash bench/rq3.sh rq3-lan2   # mã phiên khác
# Sập giữa chừng: chạy lại ĐÚNG lệnh cũ, cấu hình đã xong được bỏ qua (cơ chế của app_rq.sh).
# Xong phiên tự chạy bench/tong_hop_rq3.py để ra bảng.
#
# Biến tuỳ chọn: MINUTES (20), PIN_DAU (60: pin tối thiểu lúc bắt đầu phiên; mỗi cấu hình chạy 20 phút
#   ở khoảng 3,5 W tốn khoảng 8–9% pin, cả phiên khoảng 30%, và app_rq.sh còn đòi ≥ 30% trước mỗi cấu hình),
#   cùng mọi biến của app_rq.sh (MIN_PIN, ADB_WAIT_S, SAMPLE_MS, BASELINE_S, AFTER_S...).
# Thời gian ước tính: mỗi cấu hình khoảng 24 phút đo + thời gian chờ nguội (tối đa 30 phút), cả phiên khoảng 1,5–2,5 giờ.
set -uo pipefail

SESSION=${1:-rq3}
HERE="$(dirname "$0")"
OUT="$HERE/results/app-$SESSION"
export MINUTES=${MINUTES:-20}
PIN_DAU=${PIN_DAU:-60}
MODELS=(qwen2.5-1.5b-instruct-q4_0.gguf qwen2.5-1.5b-instruct-q8_0.gguf qwen2.5-3b-instruct-q4_0.gguf)

if [ "$(timeout 30 adb get-state 2>/dev/null)" != "device" ]; then
  case "${ANDROID_SERIAL:-}" in *:*) timeout 30 adb connect "$ANDROID_SERIAL" >/dev/null 2>&1 ;; esac
  [ "$(timeout 30 adb get-state 2>/dev/null)" = "device" ] || { echo "Không thấy điện thoại qua adb (ANDROID_SERIAL=${ANDROID_SERIAL:-chưa đặt})."; exit 1; }
fi

# Kiểm tra pin lúc đầu phiên (chỉ khi phiên chưa có cấu hình nào xong, để chạy tiếp sau sập vẫn được).
bat=$(timeout 60 adb shell dumpsys battery </dev/null | tr -d '\r')
lvl=$(echo "$bat" | grep -m1 "  level" | tr -dc 0-9)
plugged=$(echo "$bat" | grep -E "(AC|USB|Wireless) powered: true" | head -1)
if [ -n "$plugged" ]; then echo "Máy đang sạc ($plugged): RQ3 đo bằng pin, rút cáp rồi chạy lại."; exit 1; fi
if [ ! -f "$OUT/luot.csv" ] && [ "${lvl:-0}" -lt "$PIN_DAU" ]; then
  echo "Pin $lvl% < $PIN_DAU%: cả phiên tốn khoảng 30% pin, sạc thêm rồi chạy lại (hoặc đặt PIN_DAU thấp hơn)."; exit 1
fi

mkdir -p "$OUT"
echo "== $(date '+%H:%M:%S %d/%m/%Y'): RQ3, 3 cấu hình × $MINUTES phút liên tục, nhãn pin, pin đầu $lvl%, adb ${ANDROID_SERIAL:-mặc định}." >> "$OUT/run.log"

bash "$HERE/app_rq.sh" "$SESSION" rq3 pin 1 "${MODELS[@]}"
rc=$?

if grep -q "XONG PHIÊN $SESSION" "$OUT/run.log" 2>/dev/null; then
  python -X utf8 "$HERE/tong_hop_rq3.py" "$OUT" --ten "$SESSION"
else
  echo "Phiên chưa xong (mã thoát $rc). Xem $OUT/run.log, sửa nguyên nhân rồi chạy lại đúng lệnh này."
fi
exit $rc
