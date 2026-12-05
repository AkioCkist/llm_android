#!/usr/bin/env bash
# Chạy benchmark TRONG APP (app ở tiền cảnh) và ghi xung CPU cùng lúc.
# App: llama.android của llama.cpp, đã sửa để tự nạp mô hình và chạy bench khi được mở bằng adb.
#   ANDROID_SERIAL=<ip>:5555 bash bench/app_bench.sh <nhãn> [tệp.gguf]
# Mô hình phải có sẵn trong /sdcard/Android/data/com.example.llama.aichat/files/.
set -euo pipefail

LABEL=${1:?Cần nhãn, ví dụ pin hoặc sac}
MODEL=${2:-qwen2.5-1.5b-instruct-q4_0.gguf}
NR=${NR:-3}   # số lần lặp; đặt NR=5 để khớp các lần đo llama-bench
PKG=com.example.llama.aichat
HERE="$(dirname "$0")"
OUT="$HERE/results/app-$LABEL-$(date +%Y%m%d-%H%M%S)"
mkdir -p "$OUT"
P=/sys/devices/system/cpu/cpufreq
D=/data/local/tmp/llama

trap 'adb shell "touch $D/stop; am force-stop $PKG" </dev/null || true; bash "$HERE/device.sh" restore | tee -a "$OUT/run.log"' EXIT
bash "$HERE/device.sh" prepare | tee "$OUT/run.log"
bash "$HERE/device.sh" wait_cool 1200 40 | tail -1 | tee -a "$OUT/run.log" || true
bash "$HERE/device.sh" status | tee -a "$OUT/run.log"

adb shell "am force-stop $PKG; logcat -c" </dev/null
# App chỉ thật sự ở tiền cảnh khi màn hình bật và không bị màn hình khoá che.
adb shell "input keyevent KEYCODE_WAKEUP; sleep 1; wm dismiss-keyguard; sleep 2" </dev/null
if adb shell "dumpsys window" </dev/null | grep -q "isKeyguardShowing=true"; then
  echo "Màn hình khoá vẫn hiện: mở khoá máy rồi chạy lại." | tee -a "$OUT/run.log"; exit 1
fi
# Bộ ghi xung chạy nền trên máy, dừng bằng tệp cờ stop.
adb shell "cd $D; rm -f stop freq.txt; nohup sh -c 'while [ ! -f stop ]; do read c0 < $P/policy0/scaling_cur_freq; read m0 < $P/policy0/scaling_max_freq; read c4 < $P/policy4/scaling_cur_freq; read m4 < $P/policy4/scaling_max_freq; echo \"\$EPOCHREALTIME \$c0 \$m0 \$c4 \$m4\"; sleep 0.5; done > freq.txt' >/dev/null 2>&1 &" </dev/null
adb shell "am start -W -n $PKG/com.example.llama.MainActivity --es bench_model $MODEL --ei pp 128 --ei tg 64 --ei nr $NR" </dev/null | tr -d '\r' | tee -a "$OUT/run.log"

# Chờ dòng DONE trong logcat, tối đa 20 phút.
t=0
until adb shell "logcat -d -s ThesisBench:I" </dev/null | grep -q "DONE model=$MODEL"; do
  [ $t -ge 1200 ] && { echo "Hết 20 phút chờ, chưa thấy DONE." | tee -a "$OUT/run.log"; break; }
  sleep 15; t=$((t+15))
done
adb shell "touch $D/stop" </dev/null
# Ghi lại app nào đang ở tiền cảnh lúc đo xong (phải là $PKG).
adb shell "dumpsys activity activities" </dev/null | tr -d '\r' | grep -m1 -E 'topResumedActivity|mResumedActivity' | tee -a "$OUT/run.log" || true
adb shell "logcat -d" </dev/null | tr -d '\r' | grep -E "ThesisBench|$PKG.*(stop|Kill|remove)" | grep -v -E "TopTaskTracker|SurfaceFlinger|Layer " > "$OUT/lifecycle.txt" || true
adb shell "logcat -d -s ThesisBench:I ai-chat:I AiChat:I" </dev/null | tr -d '\r' > "$OUT/logcat.txt"
sleep 1
MSYS_NO_PATHCONV=1 adb pull "$D/freq.txt" "$OUT/freq.txt" >/dev/null
bash "$HERE/device.sh" status | tee -a "$OUT/run.log"
grep -A4 "RESULT" "$OUT/logcat.txt" | tee -a "$OUT/run.log"
echo "Xong: $OUT"
