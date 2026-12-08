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
# PROMPTS (128,512), NGHI_MIN_S (0), NGHI_MAX_S (600), NGHI_TOL (0.03; headroom được vượt mức tham chiếu),
# rq2nghi: app đo 2 giây một lần, chạy lượt kế ngay khi mức nhiệt 0, trần xung A73 không bị hạ và headroom về mức đầu + NGHI_TOL,
#   hoặc máy không nguội thêm (headroom giảm < NGHI_PHANG 0.005 trong NGHI_CUA_SO_S 20 giây) và headroom ≤ mức đầu + NGHI_TRAN 0.05.
# MIN_PIN (30: pin dưới mức này thì dừng trước lần mở app kế tiếp), ADB_WAIT_S (1800: chờ adb nối lại tối đa).
#
# Chạy tiếp sau khi máy tính hoặc điện thoại bị sập: chạy lại ĐÚNG lệnh cũ (cùng mã phiên).
#   - Lần mở app nào đã xong (meta có "done": true) thì bỏ qua.
#   - Nếu app vẫn đang đo đúng cấu hình đó (máy tính sập, điện thoại vẫn chạy) thì script nối vào và chờ app xong,
#     không mở lại app.
#   - Lần mở app dở (app bị tắt, điện thoại khởi động lại) thì app tự xoá dòng cũ và đo lại trọn lần đó. Đơn vị chạy
#     lại là một lần mở app (một cấu hình, khoảng 5–12 phút), không phải từng lượt, vì ở bảng A các lượt trong một lần
#     mở app nối nhau và nóng dần: ghép lượt của hai lần mở app sẽ làm sai điều kiện nhiệt.
#   - Kết quả được kéo về máy tính sau mỗi lần mở app, nên máy tính sập cũng không mất số đã đo.
#   - Mất adb (Wi-Fi chập chờn, điện thoại khởi động lại): script thử nối lại mỗi 30 giây, tối đa ADB_WAIT_S giây.
#     Sau khi điện thoại khởi động lại, adb qua Wi-Fi tắt: phải cắm USB, chạy "adb tcpip 5555", rút USB,
#     rồi "adb connect <ip>:5555" (script tự thử connect).
set -uo pipefail

SESSION=${1:?Cần mã phiên, ví dụ 20270115-pin}
MODE=${2:?Cần chế độ rq2, rq2nghi, rq3 hoặc nen}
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
MIN_PIN=${MIN_PIN:-30}
ADB_WAIT_S=${ADB_WAIT_S:-1800}

PKG=com.example.llama.aichat
FILES=/sdcard/Android/data/$PKG/files
HERE="$(dirname "$0")"
OUT="$HERE/results/app-$SESSION"
mkdir -p "$OUT"
LOG="$OUT/run.log"
D=/data/local/tmp/llama
ADB_TIMEOUT_S=${ADB_TIMEOUT_S:-300}  # mọi lệnh adb có giới hạn thời gian để Wi-Fi treo nửa chừng không làm script đứng mãi
sh_() { timeout "$ADB_TIMEOUT_S" adb shell "$@" </dev/null | tr -d '\r'; }
say() { echo "$(date +%H:%M:%S) $*" | tee -a "$LOG"; }

adb_ok() { [ "$(timeout 30 adb get-state 2>/dev/null)" = "device" ]; }
# Chờ adb nối lại (thử "adb connect" nếu ANDROID_SERIAL là ip:cổng). Trả 0 nếu nối được.
ensure_adb() {
  adb_ok && return 0
  say "Mất kết nối adb, thử nối lại mỗi 30 giây (tối đa ${ADB_WAIT_S}s)."
  local t=0
  while [ $t -lt "$ADB_WAIT_S" ]; do
    case "${ANDROID_SERIAL:-}" in *:*) timeout 30 adb connect "$ANDROID_SERIAL" >/dev/null 2>&1 ;; esac
    sleep 30; t=$((t+30))
    if adb_ok; then say "Đã nối lại adb sau ${t}s."; return 0; fi
  done
  return 1
}
need_adb() { ensure_adb || { say "Không nối lại được adb sau ${ADB_WAIT_S}s. Nối lại điện thoại rồi chạy lại đúng lệnh này để chạy tiếp."; exit 2; }; }
boot_id() { sh_ 'cat /proc/sys/kernel/random/boot_id'; }
pull_results() { MSYS_NO_PATHCONV=1 timeout "$ADB_TIMEOUT_S" adb pull "$FILES/results/$SESSION/." "$OUT/" >/dev/null 2>&1; }

trap 'if adb_ok; then sh_ "touch $D/stop_ap; am force-stop $PKG" >/dev/null; pull_results; timeout 300 bash "$HERE/device.sh" restore | tee -a "$LOG"; fi; say "== Script dừng."' EXIT
need_adb
say "== Phiên $SESSION, chế độ $MODE, nhãn $LABEL, $ROUNDS vòng, mô hình: ${MODELS[*]}"

# Máy tính sập lúc app đang đo: nhớ lần mở app đang chạy dở (nếu có) để nối vào thay vì mở lại.
RUNNING_TAG=""
if [ -n "$(sh_ "pidof $PKG")" ]; then
  l=$(sh_ "logcat -d -s ThesisBench:V" | grep "START mode=" | tail -1)
  if [ -n "$l" ] && ! sh_ "logcat -d -s ThesisBench:V" | grep -qE "DONE model=|LOI "; then
    m=$(echo "$l" | sed -n 's/.*model=\([^ ]*\).*/\1/p'); r=$(echo "$l" | sed -n 's/.*round=\([0-9]*\).*/\1/p')
    mo=$(echo "$l" | sed -n 's/.*mode=\([^ ]*\).*/\1/p'); se=$(echo "$l" | sed -n 's/.*session=\([^ ]*\).*/\1/p')
    if [ "$se" = "$SESSION" ] && [ "$mo" = "$MODE" ]; then
      RUNNING_TAG="$r-${m%.gguf}-$MODE-$LABEL"; [ -z "$m" ] && RUNNING_TAG="$r-khong-mo-hinh-$MODE-$LABEL"
      say "App đang đo dở $RUNNING_TAG từ lần chạy trước: nối vào, không mở lại."
    fi
  fi
fi
[ -z "$RUNNING_TAG" ] && { timeout 600 bash "$HERE/device.sh" prepare | tee -a "$LOG"; }

# Kiểm SHA256 của tệp mô hình trên máy so với bench/models-sha256.txt (một lần mỗi phiên, trước khi chờ nguội).
if [ "$MODE" != nen ] && [ -z "$RUNNING_TAG" ]; then
  for m in "${MODELS[@]}"; do
    want=$(grep -E "  $m\$" "$HERE/models-sha256.txt" | cut -d' ' -f1)
    have=$(sh_ "sha256sum $FILES/$m" | cut -d' ' -f1)
    if [ -z "$want" ] || [ "$want" != "$have" ]; then say "SHA256 sai hoặc thiếu: $m (cần $want, có $have)"; exit 1; fi
  done
  say "SHA256 khớp cho ${#MODELS[@]} tệp."
fi

for r in $(seq 1 "$ROUNDS"); do
  # Xáo thứ tự cố định theo "<phiên>-<vòng>" (chạy lại ra cùng thứ tự). Nguồn ngẫu nhiên là dòng khoá AES-CTR từ chuỗi đó.
  # Trước 08/12/2026 dùng `yes "<phiên>-<vòng>"`: shuf chỉ đọc vài byte đầu ("rq2…") nên mọi phiên và vòng ra cùng
  # một thứ tự (bảng A và B vòng 1 đều chạy 0.5B, 3B, 1.5B Q4_0, Q4_K_M, Q5_K_M, Q8_0).
  ORDER=$(printf '%s\n' "${MODELS[@]}" | shuf --random-source=<(head -c 65536 /dev/zero |
    openssl enc -aes-256-ctr -pass pass:"$SESSION-$r" -nosalt -pbkdf2 2>/dev/null))
  [ -z "$ORDER" ] && { say "Không xáo được thứ tự (thiếu openssl?)"; exit 1; }
  say "== Vòng $r, thứ tự: $(echo $ORDER)"
  i=0
  for m in $ORDER ""; do
    [ "$MODE" != nen ] && [ -z "$m" ] && continue
    [ "$MODE" = nen ] && [ $i -ge 1 ] && break
    i=$((i+1))
    tag="$r-${m%.gguf}-$MODE-$LABEL"; [ -z "$m" ] && tag="$r-khong-mo-hinh-$MODE-$LABEL"
    need_adb
    if sh_ "grep -q '\"done\": true' $FILES/results/$SESSION/meta-$tag.json 2>/dev/null && echo yes" | grep -q yes; then
      say "[$r/$i] $tag đã xong, bỏ qua."; continue
    fi

    if [ "$tag" = "$RUNNING_TAG" ]; then
      RUNNING_TAG=""
      say "[$r/$i] $tag: nối vào lần mở app đang chạy"
    else
      say "[$r/$i] $tag: chờ nguội"
      timeout 2400 bash "$HERE/device.sh" wait_cool 1800 40 | tail -1 | tee -a "$LOG"
      need_adb
      bat=$(sh_ 'dumpsys battery'); lvl=$(echo "$bat" | grep -m1 "  level" | tr -dc 0-9)
      plugged=$(echo "$bat" | grep -E "(AC|USB|Wireless) powered: true" | head -1)
      if [ "$LABEL" = pin ] && [ -n "$plugged" ]; then say "Máy đang sạc ($plugged) mà nhãn là pin: rút cáp rồi chạy lại."; exit 1; fi
      if [ "$LABEL" = sac ] && [ -z "$plugged" ]; then say "Nhãn sac nhưng máy không sạc: cắm sạc rồi chạy lại."; exit 1; fi
      if [ "$LABEL" = pin ] && [ "${lvl:-0}" -lt "$MIN_PIN" ]; then
        say "Pin $lvl% < $MIN_PIN%: sạc đầy rồi chạy lại cùng lệnh (máy phải nguội lại)."; exit 1
      fi

      sh_ "am force-stop $PKG; logcat -c"
      sh_ "input keyevent KEYCODE_WAKEUP; sleep 1; wm dismiss-keyguard; sleep 2"
      if sh_ "dumpsys window" | grep -q "isKeyguardShowing=true"; then say "Màn hình khoá vẫn hiện: mở khoá máy rồi chạy lại."; exit 1; fi
      # Nhiệt chip (AP) mỗi 5 giây; cột đầu là /proc/uptime (cùng gốc CLOCK_BOOTTIME với app, đơn vị giây).
      sh_ "cd $D; rm -f stop_ap ap.txt; nohup sh -c 'while [ ! -f stop_ap ]; do read u _ < /proc/uptime; a=\$(dumpsys thermalservice | grep -m1 \"mName=AP\" | sed \"s/.*mValue=\([0-9.]*\).*/\1/\"); s=\$(dumpsys thermalservice | grep \"^Thermal Status\" | tr -dc 0-9); echo \"\$u \$a \$s\"; sleep 5; done > ap.txt' >/dev/null 2>&1 &"
      extras="--es mode $MODE --es session $SESSION --ei round $r --ei order $i --es label $LABEL"
      [ -n "$m" ] && extras="$extras --es model $m"
      [ -n "${PROMPTS:-}" ] && extras="$extras --es prompts $PROMPTS"
      for v in REPS:reps WARMUP:warmup MINUTES:minutes BASELINE_S:baseline_s AFTER_S:after_s SAMPLE_MS:sample_ms NEN_S:nen_s NGHI_MIN_S:nghi_min_s NGHI_MAX_S:nghi_max_s NGHI_CUA_SO_S:nghi_cua_so_s; do
        name=${v%%:*}; [ -n "${!name:-}" ] && extras="$extras --ei ${v#*:} ${!name}"
      done
      [ "$MODE" = rq2nghi ] && extras="$extras --ef nghi_tol ${NGHI_TOL:-0.03}"
      [ -n "${NGHI_PHANG:-}" ] && extras="$extras --ef nghi_phang $NGHI_PHANG"
      [ -n "${NGHI_TRAN:-}" ] && extras="$extras --ef nghi_tran $NGHI_TRAN"
      say "[$r/$i] $tag: mở app, pin $lvl% ($extras)"
      sh_ "am start -W -n $PKG/com.example.llama.MainActivity $extras" | tee -a "$LOG" >/dev/null
    fi

    BOOT=$(boot_id)
    lim=$((45*60)); [ "$MODE" = rq3 ] && lim=$(( (${MINUTES:-20} + 20) * 60 ))
    # rq2nghi: thêm thời gian nghỉ tối đa cho mỗi lượt đo.
    [ "$MODE" = rq2nghi ] && lim=$(( 45*60 + ${REPS:-5} * $(echo "${PROMPTS:-128,512}" | tr ',' ' ' | wc -w) * ${NGHI_MAX_S:-600} ))
    t=0; st=""
    until [ -n "$st" ]; do
      sleep 15; t=$((t+15))
      if ! adb_ok; then
        need_adb
        # Chỉ coi là khởi động lại khi đọc được cả hai mã khởi động mà chúng khác nhau. Trước 08/12/2026 adb rớt đúng lúc
        # mở app làm BOOT rỗng, so với mã thật thì khác, nên 3B vòng 2 bảng B bị bỏ nhầm là MAY_KHOI_DONG_LAI.
        nb=$(boot_id); [ -z "$BOOT" ] && BOOT=$nb
        if [ -n "$nb" ] && [ "$nb" != "$BOOT" ]; then st="MAY_KHOI_DONG_LAI"; break; fi
      fi
      st=$(sh_ "logcat -d -s ThesisBench:V" | grep -m1 -oE "DONE model=|LOI .*" || true)
      # App bị tắt (hệ thống giết, bị dừng tay) mà chưa có DONE: dừng chờ, lần này tính là dở.
      [ -z "$st" ] && adb_ok && [ -z "$(sh_ "pidof $PKG")" ] && st="APP_DA_TAT"
      [ $t -ge $lim ] && { st="HET_GIO"; break; }
    done
    sh_ "touch $D/stop_ap"
    sh_ "dumpsys activity activities" | grep -m1 -E 'topResumedActivity' | tee -a "$LOG" >/dev/null
    sh_ "logcat -d -s ThesisBench:V AiChat:V ai-chat:V" > "$OUT/logcat-$tag.txt"
    sleep 6
    MSYS_NO_PATHCONV=1 timeout 60 adb pull "$D/ap.txt" "$OUT/ap-$tag.txt" >/dev/null 2>&1
    sh_ "am force-stop $PKG"
    pull_results
    say "[$r/$i] $tag: $st (sau ${t}s); $(grep -c 'LUOT' "$OUT/logcat-$tag.txt") lượt"
    [ "$st" != "DONE model=" ] && say "CẢNH BÁO: $tag chưa xong, chạy lại cùng lệnh để làm lại lần này."
    timeout 120 bash "$HERE/device.sh" status | tail -3 | tee -a "$LOG"
  done
done

pull_results && say "Đã kéo kết quả về $OUT"
say "== XONG PHIÊN $SESSION ($MODE, $ROUNDS vòng)."
exit 0
