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

stop_server() { adb shell "pkill -f $DIR/srv/llama-server" >/dev/null 2>&1; sleep 2; }

adb forward tcp:$PORT tcp:$PORT >/dev/null
for m in "${MODELS[@]}"; do
  echo "=== $m  $(date +%H:%M:%S)"
  stop_server
  adb shell "cd $DIR && LD_LIBRARY_PATH=srv nohup ./srv/llama-server -m models/$m.gguf --port $PORT \
    --host 127.0.0.1 -c 4096 -t $THREADS -np 1 --temp 0 --seed 2026 --no-webui > srv/server-$m.log 2>&1 &"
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
