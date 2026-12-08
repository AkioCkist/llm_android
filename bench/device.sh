#!/usr/bin/env bash
# Chuẩn bị và khôi phục Galaxy A51 trước/sau khi đo, chỉ dùng thao tác đảo ngược được, không cần root.
#   bash bench/device.sh prepare            # lưu cài đặt hiện tại, dừng app nền, tắt mạng di động, giữ màn hình sáng
#   bash bench/device.sh restore            # trả lại cài đặt đã lưu
#   bash bench/device.sh status             # in RAM trống, pin, nhiệt
#   bash bench/device.sh wait_cool [giây] [°C]   # chờ Thermal Status 0, nhiệt độ chip <= ngưỡng, xung A73 không bị hạ trần
# Chạy qua adb Wi-Fi để rút được cáp (máy không sạc khi đo), nên KHÔNG bật chế độ máy bay
# (sẽ cắt Wi-Fi và mất kết nối adb). Thay vào đó tắt mạng di động; Bluetooth và định vị đã tắt sẵn.
# Không gỡ hay vô hiệu hoá (pm disable) gói hệ thống nào: dễ làm lỗi máy mà lợi rất ít.
set -euo pipefail

SAVE="$(dirname "$0")/results/device-settings-saved.txt"
mkdir -p "$(dirname "$SAVE")"

# </dev/null: adb shell không được đọc stdin, nếu không nó nuốt mất các dòng còn lại của vòng lặp "while read" trong restore.
sh_() { timeout "${ADB_TIMEOUT_S:-120}" adb shell "$@" </dev/null | tr -d '\r'; }

ap_temp() { sh_ 'dumpsys thermalservice | grep -m1 "mName=AP" | sed "s/.*mValue=\([0-9.]*\).*/\1/"'; }

status() {
  sh_ 'echo "MemAvailable: $(grep MemAvailable /proc/meminfo | tr -s " " | cut -d" " -f2) kB"
       b=$(dumpsys battery); echo "pin: $(echo "$b" | grep "  level" | head -1 | tr -dc 0-9)%  nhiet_pin: $(echo "$b" | grep temperature | head -1 | tr -dc 0-9) (x0.1 C)  sac_usb:$(echo "$b" | grep "USB powered" | head -1 | cut -d: -f2)  sac_ac:$(echo "$b" | grep "AC powered" | head -1 | cut -d: -f2)"
       dumpsys thermalservice | grep -E "^Thermal Status|mName=(AP|SKIN)" | head -3'
}

prepare() {
  if [ ! -f "$SAVE" ]; then
    sh_ 'for k in "global mobile_data" "system screen_off_timeout" "system screen_brightness_mode" "system screen_brightness" "global stay_on_while_plugged_in"; do set -- $k; echo "$1 $2 $(settings get $1 $2)"; done' > "$SAVE"
    echo "Đã lưu cài đặt gốc vào $SAVE"
  else
    echo "Đã có bản lưu cài đặt gốc từ lần trước, giữ nguyên: $SAVE"
  fi
  echo "-- Trước khi chuẩn bị"; status

  # 1. Dừng app bên thứ ba và các tiến trình nền có thể dừng (app tự mở lại khi bạn dùng).
  sh_ 'for p in $(pm list packages -3 | sed s/package://); do am force-stop $p; done; am kill-all'
  # 2. Tắt mạng di động (giữ Wi-Fi cho adb).
  sh_ 'svc data disable'
  # 3. Màn hình: độ sáng thủ công, mức thấp cố định; luôn giữ máy thức (kể cả khi chạy pin) để CPU không ngủ giữa chừng.
  sh_ 'settings put system screen_brightness_mode 0; settings put system screen_brightness 20; settings put system screen_off_timeout 1800000; svc power stayon true'
  # 4. Về màn hình chính để không app nào ở tiền cảnh.
  sh_ 'input keyevent KEYCODE_HOME'
  sleep 5
  echo "-- Sau khi chuẩn bị"; status
}

restore() {
  [ -f "$SAVE" ] || { echo "Không có bản lưu $SAVE, không khôi phục gì."; exit 1; }
  while read -r ns key val; do
    case "$key" in
      mobile_data) [ "$val" = "0" ] && sh_ 'svc data disable' || sh_ 'svc data enable' ;;
      stay_on_while_plugged_in) [ "$val" = "0" ] && sh_ 'svc power stayon false' || sh_ "settings put global stay_on_while_plugged_in $val" ;;
      *) if [ "$val" = "null" ]; then sh_ "settings delete $ns $key" >/dev/null; else sh_ "settings put $ns $key $val"; fi ;;
    esac
  done < "$SAVE"
  rm -f "$SAVE"
  echo "Đã khôi phục cài đặt gốc:"
  sh_ 'for k in "global mobile_data" "system screen_off_timeout" "system screen_brightness_mode" "global stay_on_while_plugged_in"; do set -- $k; echo "  $2=$(settings get $1 $2)"; done'
}

wait_cool() {  # chờ Thermal Status 0, chip <= $2 °C và trần xung A73 không bị hạ; đo 10 giây một lần, tối đa $1 giây
  local max=${1:-1200} lim=${2:-40} t=0 s a c hw
  hw=$(sh_ 'cat /sys/devices/system/cpu/cpufreq/policy4/cpuinfo_max_freq')
  while :; do
    s=$(sh_ 'dumpsys thermalservice | grep "^Thermal Status" | tr -dc 0-9')
    a=$(ap_temp)
    c=$(sh_ 'cat /sys/devices/system/cpu/cpufreq/policy4/scaling_max_freq')
    if [ "$s" = "0" ] && [ "${c:-0}" = "${hw:-1}" ] && awk -v a="$a" -v l="$lim" 'BEGIN{exit !(a<=l)}'; then
      echo "Máy đã nguội: Thermal Status 0, chip ${a} °C, trần xung A73 $((c/1000)) MHz (sau ${t}s)."; return 0
    fi
    [ $t -ge $max ] && { echo "CẢNH BÁO: hết ${max}s chờ, Thermal Status $s, chip ${a} °C, trần xung A73 $((${c:-0}/1000)) MHz."; return 1; }
    echo "Thermal Status $s, chip ${a} °C, trần xung A73 $((${c:-0}/1000)) MHz, chờ nguội... (${t}s)"; sleep 10; t=$((t+10))
  done
}

case "${1:-}" in
  prepare) prepare ;;
  restore) restore ;;
  status) status ;;
  wait_cool) wait_cool "${2:-1200}" "${3:-40}" ;;
  *) echo "Dùng: $0 prepare|restore|status|wait_cool [giây] [°C]"; exit 1 ;;
esac
