# Dựng lại công cụ đo trên Android

Ghi lại cách build `llama-bench` (đo qua adb shell, Lần 1–3) và app `llama.android` (đo trong app ở tiền cảnh, Lần 4–5) đúng như đã dùng để lấy số liệu trong `bench/results/`.

## Phiên bản đã dùng

| Thành phần | Phiên bản |
| --- | --- |
| llama.cpp | commit `a105b192467c08611c1a00aec4f322bb947275ee` (05/12/2026), https://github.com/ggml-org/llama.cpp |
| llama.cpp cho Windows (chấm VMLU trên máy tính) | bản build sẵn chính thức `b13004`, `llama-b13004-bin-win-cpu-x64.zip` (cùng commit trên) |
| Android NDK | r29 (`29.0.14206865`) |
| CMake / Ninja (build llama-bench) | CMake 4.5.1, Ninja 1.13.2 |
| JDK (build app) | Temurin 17.0.21.1 |
| Android SDK (build app) | platform 36, build-tools 36.0.0, CMake 3.31.6 |
| Máy đo | Samsung Galaxy A51 (SM-A515F), CPU ARMv8.0, không có lệnh dot product |

Mã băm SHA256 của mô hình và các tệp tải về: `bench/models-sha256.txt`.

## 1. llama-bench cho Android (arm64-v8a, ARMv8.0)

A51 không có `sdot/udot`, `smmla` hay FP16 số học, nên phải tắt build theo CPU máy tính và ép kiến trúc `armv8-a`.

```bash
git clone https://github.com/ggml-org/llama.cpp.git
cd llama.cpp
git checkout a105b192467c08611c1a00aec4f322bb947275ee

cmake -B build-android -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE=$NDK/build/cmake/android.toolchain.cmake \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-28 \
  -DCMAKE_BUILD_TYPE=Release \
  -DGGML_NATIVE=OFF \
  -DGGML_CPU_ARM_ARCH=armv8-a \
  -DGGML_OPENMP=OFF \
  -DGGML_LLAMAFILE=OFF \
  -DLLAMA_OPENSSL=OFF
cmake --build build-android --target llama-bench
```

`$NDK` là thư mục NDK r29. Sau khi build, nên quét mã máy để chắc không có lệnh A51 không chạy được:

```bash
$NDK/toolchains/llvm/prebuilt/*/bin/llvm-objdump -d build-android/bin/*.so | grep -cE '\b(sdot|udot|smmla|fmla\.8h)\b'   # phải ra 0
```

Đẩy lên máy theo cấu trúc trong `README.md`:

```bash
adb shell mkdir -p /data/local/tmp/llama/bin /data/local/tmp/llama/models
adb push build-android/bin/llama-bench build-android/bin/*.so /data/local/tmp/llama/bin/
adb push <thư mục mô hình>/*.gguf /data/local/tmp/llama/models/
```

## 2. App llama.android (đo trong app ở tiền cảnh)

Dùng app mẫu `examples/llama.android` của llama.cpp, áp bản sửa `llama-android.patch` trong thư mục này. Bản sửa gồm:

- `MainActivity.kt`: thêm chế độ đo tự động (dùng cho Lần 4–5). Khi app được mở bằng `adb shell am start ... --es bench_model <tệp.gguf>`, app nạp mô hình trong thư mục files của app, chạy `bench(pp, tg, nr)` và ghi kết quả vào logcat với tag `ThesisBench` (dòng `START`, `RESULT`, `DONE`).
- `app/build.gradle.kts`: ký bản release bằng khoá debug để cài được qua adb.
- `lib/build.gradle.kts`: dùng NDK r29 `29.0.14206865` đã cài; chỉ build ABI `arm64-v8a`.
- App benchmark RQ2/RQ3 (thêm ngày 07/12/2026, đặc tả `dac-ta-app-benchmark.md`):
  - `lib/src/main/cpp/ai_chat.cpp`: `prepareBench(n_ctx)` tạo context với n_ctx do phép đo đặt; `benchRequest0` đo một lượt (đọc prompt, sinh đúng n token greedy, mốc `CLOCK_BOOTTIME`); `benchPhase0` cho biết đang đọc prompt hay sinh; `benchInfo0` mô tả mô hình, context, biến thể CPU.
  - `InferenceEngine.kt`, `InferenceEngineImpl.kt`: đưa các hàm trên ra Kotlin.
  - `app/.../BenchSession.kt` (mới): đọc tham số từ `am start`, luồng lấy mẫu định kỳ, chạy các lượt theo chế độ `rq2`, `rq2nghi` (trước mỗi lượt nghỉ tới khi hết nóng: mức nhiệt 0, trần xung A73 không bị hạ, headroom về gần mức đầu), `rq3`, `nen`, ghi `luot.csv`, `mau-*.csv`, `meta-*.json` vào `files/results/<phiên>/`.
  - `MainActivity.kt`: mở phiên đo khi có `--es mode`, giữ màn hình sáng, theo dõi `onPause` và `onTrimMemory`.
  - `app/src/main/assets/prompts/vi-128.txt`, `vi-512.txt`: prompt cố định (bản sao và nguồn ở `prompts/` trong thư mục này).

```bash
cd llama.cpp
git apply <đường dẫn kho này>/bench/android/llama-android.patch
cd examples/llama.android
./gradlew assembleRelease          # Windows: gradlew.bat assembleRelease
adb install -r app/build/outputs/apk/release/app-release.apk
```

App có package `com.example.llama.aichat`. Mô hình phải nằm trong thư mục do chính app tạo (thư mục do adb shell tạo thì app không đọc được):

```bash
adb shell am start -n com.example.llama.aichat/com.example.llama.MainActivity   # mở một lần để app tạo thư mục
adb push <tệp.gguf> /sdcard/Android/data/com.example.llama.aichat/files/
```

Sau đó chạy đo bằng `bench/app_bench.sh` (một mô hình) hoặc `bench/app_bench_all.sh` (cả 5 mô hình) cho kiểu đo thử Lần 4–5, hoặc `bench/app_rq.sh` cho phiên đo RQ2/RQ3 (cách dùng ở đầu script); tổng hợp bảng A/B của RQ2 bằng `bench/tong_hop_rq2.py`. Phiên RQ3 (3 cấu hình × 20 phút liên tục) chạy bằng `bench/rq3.sh` (gọi `app_rq.sh … rq3 pin 1`, kiểm pin ≥ 60% lúc đầu, xong tự tổng hợp bằng `bench/tong_hop_rq3.py`). Bản build app trong `bench/models-sha256.txt` ghi theo ngày.

## 3. Chấm VMLU trên máy tính

`bench/vmlu_mqa.py` chạy qua `llama-server` của bản build sẵn `b13004` (CPU x64). Dữ liệu Vi-MQA v1.5 tải từ vmlu.ai (cần đăng nhập) và không đưa vào kho này; kết quả trong `bench/results/` chỉ chứa mã câu, đáp án và câu trả lời của mô hình.

VIMQA (đọc hiểu) chạy bằng `bench/vimqa_eval.py`; thêm `--backend cuda` để chạy trên GPU NVIDIA bằng bản build sẵn chính thức `llama-b13004-bin-win-cuda-13.5-x64.zip` cùng `cudart-llama-bin-win-cuda-13.5-x64.zip` (cùng commit, SHA256 trong `bench/models-sha256.txt`).

## 4. llama-server cho Android (kiểm tra câu trả lời trên điện thoại)

Dùng để chấm lại 50 câu Vi-MQA ngay trên A51 và so với máy tính (`bench/a51_vmlu_subset.sh`). Cùng commit và cùng cờ với mục 1, chỉ thêm `-DLLAMA_BUILD_SERVER=ON`, build trong thư mục riêng để không đụng bản llama-bench:

```bash
cmake -B build-android-server -G Ninja \
  -DCMAKE_TOOLCHAIN_FILE=$NDK/build/cmake/android.toolchain.cmake \
  -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 -DCMAKE_BUILD_TYPE=Release \
  -DGGML_NATIVE=OFF -DGGML_CPU_ARM_ARCH=armv8-a -DGGML_OPENMP=OFF -DGGML_LLAMAFILE=OFF \
  -DLLAMA_OPENSSL=OFF -DLLAMA_BUILD_SERVER=ON
cmake --build build-android-server --target llama-server
adb shell mkdir -p /data/local/tmp/llama/srv
adb push build-android-server/bin/llama-server build-android-server/bin/*.so /data/local/tmp/llama/srv/
```

Quét `llvm-objdump` như mục 1 cũng ra 0 lệnh `sdot/udot/smmla/fmla.8h`. Server chạy trên điện thoại (`-t 4`, `-c 4096`), máy tính gọi qua `adb forward tcp:8095 tcp:8095` và `bench/vmlu_mqa.py --server-url http://127.0.0.1:8095 --tag a51`. Việc này chỉ để so câu trả lời, không dùng để đo tốc độ.
