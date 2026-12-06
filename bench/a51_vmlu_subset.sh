#!/usr/bin/env bash
# Chấm lại 50 câu Vi-MQA (bench/vmlu/valid-subset-50-seed2026.txt) NGAY TRÊN Galaxy A51 để kiểm tra
# câu trả lời trên điện thoại (CPU ARMv8.0) có khớp máy tính (CPU x64) không, với cùng tệp GGUF,
# cùng prompt, cùng cách ép khuôn "Đáp án đúng là: X", nhiệt độ 0.
#
# llama-server cho Android build từ llama.cpp commit a105b19 (cùng cờ với llama-bench, thêm
# -DLLAMA_BUILD_SERVER=ON; xem bench/android/BUILD.md), đẩy vào /data/local/tmp/llama/srv.
# Server chạy trên điện thoại, máy tính gọi qua adb forward; bench/vmlu_mqa.py --server-url --tag a51.
# Mục đích là so câu trả lời, KHÔNG đo tốc độ (máy cắm USB, chạy qua adb shell).
#
# Ví dụ (Git Bash, từ thư mục gốc dự án):
#   bash bench/a51_vmlu_subset.sh
#   bash bench/a51_vmlu_subset.sh qwen2.5-1.5b-instruct-q4_0
#
# Dừng giữa chừng / tắt máy tính rồi chạy tiếp: cứ Ctrl+C (hoặc tắt máy), sau đó chạy lại ĐÚNG lệnh cũ.
#   - mô hình đã xong (summary.json complete=true) bị bỏ qua, không bật server trên điện thoại;
#   - mô hình đang dở chạy tiếp từ câu chưa có (vmlu_mqa.py --resume auto ghi từng câu ngay khi xong,
#     dòng ghi dở lúc tắt ngang được bỏ và hỏi lại);
#   - server cũ còn sót trên điện thoại (máy tính tắt ngang nên không kịp tắt) bị dừng trước khi chạy.
set -u
export MSYS_NO_PATHCONV=1
DATA=${DATA:-C:/Users/doubl/dev/data/vmlu/vi-mqa-v1.5/valid.jsonl}
PORT=${PORT:-8095}
THREADS=${THREADS:-4}
DIR=/data/local/tmp/llama
MODELS=("$@")
if [ ${#MODELS[@]} -eq 0 ]; then
  MODELS=(qwen2.5-1.5b-instruct-q4_0 qwen2.5-0.5b-instruct-q4_k_m qwen2.5-1.5b-instruct-q4_k_m
          qwen2.5-1.5b-instruct-q8_0 qwen2.5-3b-instruct-q4_k_m)
fi

# Trên máy tiến trình hiện tên "llama-server -m models/...", nên dò theo chuỗi đó; chờ tới khi tắt hẳn
stop_server() {
  adb shell "pkill -f 'llama-server -m models/'" >/dev/null 2>&1
  for _ in $(seq 1 15); do
    adb shell "pgrep -f 'llama-server -m models/'" >/dev/null 2>&1 || break
    sleep 1
  done
}

if ! adb get-state >/dev/null 2>&1; then echo "Không thấy điện thoại qua adb (cắm USB, bật gỡ lỗi USB)"; exit 1; fi
# Ctrl+C: tắt server trên điện thoại rồi mới thoát
trap 'echo; echo "Dừng; chạy lại cùng lệnh để làm tiếp"; stop_server; adb forward --remove tcp:$PORT >/dev/null 2>&1; exit 130' INT TERM
adb forward tcp:$PORT tcp:$PORT >/dev/null
for m in "${MODELS[@]}"; do
  last=$(ls -d bench/results/vmlu-mqa-$(basename "$DATA" .jsonl)-format-a51-$m-2* 2>/dev/null | tail -1)
  if [ -n "$last" ] && grep -q '"complete": true' "$last/summary.json" 2>/dev/null; then
    echo "=== $m: đã xong ($(basename "$last")), bỏ qua"
    continue
  fi
  echo "=== $m  $(date +%H:%M:%S)"
  stop_server
  # Nền là MỘT lệnh đơn có chuyển hướng (không ghép "cd && ..."): nếu ghép, shell con chạy nền vẫn giữ
  # stdout của adb và adb shell treo tới khi server tắt. timeout để không bao giờ kẹt ở đây.
  timeout 30 adb shell "cd $DIR || exit 1; LD_LIBRARY_PATH=srv nohup ./srv/llama-server -m models/$m.gguf \
    --port $PORT --host 127.0.0.1 -c 4096 -t $THREADS -np 1 --temp 0 --seed 2026 --no-webui \
    > srv/server-$m.log 2>&1 < /dev/null &"
  # chờ server nạp xong mô hình (tối đa 5 phút)
  ok=0
  for _ in $(seq 1 150); do
    if curl -s -m 2 "http://127.0.0.1:$PORT/health" | grep -q '"ok"'; then ok=1; break; fi
    sleep 2
  done
  if [ $ok -ne 1 ]; then echo "Server trên máy không lên, xem $DIR/srv/server-$m.log"; stop_server; continue; fi
  python -I -X utf8 bench/vmlu_mqa.py --data "$DATA" --n 50 --model "C:/Users/doubl/dev/models/$m.gguf" \
    --server-url "http://127.0.0.1:$PORT" --tag a51 --threads $THREADS --resume auto
  stop_server
done
adb forward --remove tcp:$PORT >/dev/null 2>&1
echo "=== Xong  $(date +%H:%M:%S)"
