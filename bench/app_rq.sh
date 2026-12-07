#!/usr/bin/env bash
# Chạy một phiên đo RQ2/RQ3 bằng app benchmark (đặc tả: bench/android/dac-ta-app-benchmark.md).
#   ANDROID_SERIAL=192.168.2.61:5555 bash bench/app_rq.sh <phiên> <rq2|rq2nghi|rq3|nen> <pin|sac> [số vòng] [tệp.gguf ...]
# rq2 = bảng A (các lượt nối nhau, máy nóng dần); rq2nghi = bảng B (trước mỗi lượt chờ máy nguội về mức lúc đầu).
# Ví dụ:
#   bash bench/app_rq.sh 20270115-pin rq2 pin 2                 # 6 cấu hình RQ2 × 2 vòng, mỗi vòng xáo thứ tự
#   bash bench/app_rq.sh 20270116-nghi rq2nghi pin 1            # cùng 6 cấu hình, có nghỉ cho nguội giữa các lượt
#   bash bench/app_rq.sh 20270120-rq3 rq3 pin 1                 # 3 cấu hình RQ3, chạy liên tục 20 phút mỗi cấu hình
#   REPS=1 bash bench/app_rq.sh thu-app rq2 pin 1 qwen2.5-1.5b-instruct-q4_0.gguf   # chạy thử một cấu hình
# Biến tuỳ chọn: REPS (5), WARMUP (1), MINUTES (20), BASELINE_S (60), AFTER_S (30), SAMPLE_MS (100), NEN_S (300),
# PROMPTS (128,512), NGHI_MIN_S (20), NGHI_MAX_S (600), NGHI_TOL (0.02; headroom được vượt mức tham chiếu).
# Chạy lại đúng lệnh cũ sau khi bị ngắt: lần mở app nào đã xong (meta có "done": true) thì bỏ qua,
# lần dở thì app tự xoá dòng cũ và chạy lại cả lần đó.
set -uo pipefail

SESSION=${1:?Cần mã phiên, ví dụ 20270115-pin}
MODE=${2:?Cần chế độ rq2, rq3 hoặc nen}
LABEL=${3:?Cần nhãn pin hoặc sac}
ROUNDS=${4:-1}
shift $(( $# < 4 ? $# : 4 ))
case "$MODE" in
  rq2|rq2nghi) DEFAULT=(qwen2.5-0.5b-instruct-q4_k_m.gguf qwen2.5-1.5b-instruct-q4_0.gguf qwen2.5-1.5b-instruct-q4_k_m.gguf
                qwen2.5-1.5b-instruct-q5_k_m.gguf qwen2.5-1.5b-instruct-q8_0.gguf qwen2.5-3b-instruct-q4_0.gguf) ;;
  rq3) DEFAULT=(qwen2.5-1.5b-instruct-q4_0.gguf qwen2.5-1.5b-instruct-q8_0.gguf qwen2.5-3b-instruct-q4_0.gguf) ;;
  nen) DEFAULT=("") ;;
  *) echo "Chế độ không hợp lệ: $MODE (rq2, rq2nghi, rq3, nen)"; exit 1 ;;
esac
if [ $# -gt 0 ]; then MODELS=("$@"); else MODELS=("${DEFAULT[@]}"); fi

PKG=com.example.llama.aichat
FILES=/sdcard/Android/data/$PKG/files
HERE="$(dirname "$0")"
OUT="$HERE/results/app-$SESSION"
mkdir -p "$OUT"
LOG="$OUT/run.log"
D=/data/local/tmp/llama
sh_() { adb shell "$@" </dev/null | tr -d '\r'; }
say() { echo "$(date +%H:%M:%S) $*" | tee -a "$LOG"; }

trap 'sh_ "touch $D/stop_ap; am force-stop $PKG" >/dev/null; bash "$HERE/device.sh" restore | tee -a "$LOG"' EXIT
say "== Phiên $SESSION, chế độ $MODE, nhãn $LABEL, $ROUNDS vòng, mô hình: ${MODELS[*]}"
bash "$HERE/device.sh" prepare | tee -a "$LOG"

# Kiểm SHA256 của tệp mô hình trên máy so với bench/models-sha256.txt (một lần mỗi phiên, trước khi chờ nguội).
if [ "$MODE" != nen ]; then
  for m in "${MODELS[@]}"; do
    want=$(grep -E "  $m\$" "$HERE/models-sha256.txt" | cut -d' ' -f1)
    have=$(sh_ "sha256sum $FILES/$m" | cut -d' ' -f1)
    if [ -z "$want" ] || [ "$want" != "$have" ]; then say "SHA256 sai hoặc thiếu: $m (cần $want, có $have)"; exit 1; fi
  done
  say "SHA256 khớp cho ${#MODELS[@]} tệp."
fi

for r in $(seq 1 "$ROUNDS"); do
  ORDER=$(printf '%s\n' "${MODELS[@]}" | shuf --random-source=<(yes "$SESSION-$r"))
  say "== Vòng $r, thứ tự: $(echo $ORDER)"
  i=0
  for m in $ORDER ""; do
    [ "$MODE" != nen ] && [ -z "$m" ] && continue
    [ "$MODE" = nen ] && [ $i -ge 1 ] && break
    i=$((i+1))
    tag="$r-${m%.gguf}-$MODE-$LABEL"; [ -z "$m" ] && tag="$r-khong-mo-hinh-$MODE-$LABEL"
    if sh_ "grep -q '\"done\": true' $FILES/results/$SESSION/meta-$tag.json 2>/dev/null && echo yes" | grep -q yes; then
      say "[$r/$i] $tag đã xong, bỏ qua."; continue
    fi
    say "[$r/$i] $tag: chờ nguội"
    bash "$HERE/device.sh" wait_cool 1800 40 | tail -1 | tee -a "$LOG"
    bat=$(sh_ 'dumpsys battery'); lvl=$(echo "$bat" | grep -m1 "  level" | tr -dc 0-9)
    plugged=$(echo "$bat" | grep -E "(AC|USB|Wireless) powered: true" | head -1)
    if [ "$LABEL" = pin ] && [ -n "$plugged" ]; then say "Máy đang sạc ($plugged) mà nhãn là pin: rút cáp rồi chạy lại."; exit 1; fi
    if [ "$LABEL" = sac ] && [ -z "$plugged" ]; then say "Nhãn sac nhưng máy không sạc: cắm sạc rồi chạy lại."; exit 1; fi
    if [ "$LABEL" = pin ] && [ "${lvl:-0}" -lt 50 ]; then say "Pin $lvl% < 50%: sạc đầy rồi chạy lại cùng lệnh (máy phải nguội lại)."; exit 1; fi

    sh_ "am force-stop $PKG; logcat -c"
    sh_ "input keyevent KEYCODE_WAKEUP; sleep 1; wm dismiss-keyguard; sleep 2"
    if sh_ "dumpsys window" | grep -q "isKeyguardShowing=true"; then say "Màn hình khoá vẫn hiện: mở khoá máy rồi chạy lại."; exit 1; fi
    # Nhiệt chip (AP) mỗi 5 giây; cột đầu là /proc/uptime (cùng gốc CLOCK_BOOTTIME với app, đơn vị giây).
    sh_ "cd $D; rm -f stop_ap ap.txt; nohup sh -c 'while [ ! -f stop_ap ]; do read u _ < /proc/uptime; a=\$(dumpsys thermalservice | grep -m1 \"mName=AP\" | sed \"s/.*mValue=\([0-9.]*\).*/\1/\"); s=\$(dumpsys thermalservice | grep \"^Thermal Status\" | tr -dc 0-9); echo \"\$u \$a \$s\"; sleep 5; done > ap.txt' >/dev/null 2>&1 &"
    extras="--es mode $MODE --es session $SESSION --ei round $r --ei order $i --es label $LABEL"
    [ -n "$m" ] && extras="$extras --es model $m"
    [ -n "${PROMPTS:-}" ] && extras="$extras --es prompts $PROMPTS"
    for v in REPS:reps WARMUP:warmup MINUTES:minutes BASELINE_S:baseline_s AFTER_S:after_s SAMPLE_MS:sample_ms NEN_S:nen_s NGHI_MIN_S:nghi_min_s NGHI_MAX_S:nghi_max_s; do
      name=${v%%:*}; [ -n "${!name:-}" ] && extras="$extras --ei ${v#*:} ${!name}"
    done
    [ -n "${NGHI_TOL:-}" ] && extras="$extras --ef nghi_tol $NGHI_TOL"
    say "[$r/$i] $tag: mở app ($extras)"
    sh_ "am start -W -n $PKG/com.example.llama.MainActivity $extras" | tee -a "$LOG" >/dev/null
    lim=$((45*60)); [ "$MODE" = rq3 ] && lim=$(( (${MINUTES:-20} + 20) * 60 ))
    # rq2nghi: thêm thời gian nghỉ tối đa cho mỗi lượt đo.
    [ "$MODE" = rq2nghi ] && lim=$(( 45*60 + ${REPS:-5} * $(echo "${PROMPTS:-128,512}" | tr ',' ' ' | wc -w) * ${NGHI_MAX_S:-600} ))
    t=0; st=""
    until [ -n "$st" ]; do
      sleep 15; t=$((t+15))
      st=$(sh_ "logcat -d -s ThesisBench:V" | grep -m1 -oE "DONE model=|LOI .*" || true)
      # App bị tắt (hệ thống giết, bị dừng tay) mà chưa có DONE: dừng chờ, lần này tính là dở.
      [ -z "$st" ] && [ -z "$(sh_ "pidof $PKG")" ] && st="APP_DA_TAT"
      [ $t -ge $lim ] && { st="HET_GIO"; break; }
    done
    sh_ "touch $D/stop_ap"
    sh_ "dumpsys activity activities" | grep -m1 -E 'topResumedActivity' | tee -a "$LOG" >/dev/null
    sh_ "logcat -d -s ThesisBench:V AiChat:V ai-chat:V" > "$OUT/logcat-$tag.txt"
    sleep 6
    MSYS_NO_PATHCONV=1 adb pull "$D/ap.txt" "$OUT/ap-$tag.txt" >/dev/null 2>&1
    sh_ "am force-stop $PKG"
    say "[$r/$i] $tag: $st (sau ${t}s); $(grep -c 'LUOT' "$OUT/logcat-$tag.txt") lượt"
    [ "$st" != "DONE model=" ] && say "CẢNH BÁO: $tag chưa xong, chạy lại cùng lệnh để làm lại lần này."
    bash "$HERE/device.sh" status | tail -3 | tee -a "$LOG"
  done
done

MSYS_NO_PATHCONV=1 adb pull "$FILES/results/$SESSION/." "$OUT/" >/dev/null && say "Đã kéo kết quả về $OUT"
