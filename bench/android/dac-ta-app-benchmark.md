# Đặc tả app benchmark (bước 8 của Lộ trình)

Bản đặc tả cho app đo RQ2 (hiệu năng, năng lượng) và RQ3 (nhiệt) trên Galaxy A51. App viết ở bước 9, kiểm tra ở bước 10.

**Trạng thái (07/12/2026): bản tạm.** Các bước 5–7 của Lộ trình (gửi đề cương, nhận góp ý, chốt đề cương) chưa xong. Danh sách cấu hình và ngưỡng ở đây lấy theo đề xuất trong tab Nhận định chung (phần 3 và 5) của sheet, chưa được giảng viên duyệt. Nếu bước 7 đổi các điểm 1, 4, 6, 7 ở bảng 2 tab Lộ trình thì sửa mục 2 và mục 5 của bản này trước khi đo.

## 1. Mục đích và nguyên tắc

- Đo trong app ở tiền cảnh, màn hình bật, máy chạy pin (điều khiển qua adb Wi-Fi), vì đo thử cho thấy tiến trình nền bị hạ xung còn khoảng một nửa tốc độ khi chạy pin.
- Dựng tiếp trên app mẫu `llama.android` đã sửa (`llama-android.patch`), cùng commit llama.cpp `a105b19` với mọi phép đo trước, để số mới so được với đo thử Lần 5 và với điểm chất lượng đo trên máy tính.
- Không cần root. Mọi chỉ số lấy từ API Android hoặc tệp hệ thống app đọc được; chỉ số app không đọc được thì máy tính đọc qua adb và ghi cùng mốc thời gian.
- App chỉ đo và ghi số thô. Tính trung bình, KTC, so ngưỡng làm trên máy tính khi phân tích (bước 14).
- Ghi xong lượt nào thì ghi ngay vào tệp lượt đó, để dừng giữa chừng không mất số đã đo.

## 2. Cấu hình đo (tạm, theo tab Nhận định chung phần 5)

| Cấu hình | Tệp GGUF | RQ2 | RQ3 |
| --- | --- | --- | --- |
| 0,5B Q4_K_M | `qwen2.5-0.5b-instruct-q4_k_m.gguf` | Có | |
| 1,5B Q4_0 | `qwen2.5-1.5b-instruct-q4_0.gguf` | Có | Có |
| 1,5B Q4_K_M | `qwen2.5-1.5b-instruct-q4_k_m.gguf` | Có | |
| 1,5B Q5_K_M | `qwen2.5-1.5b-instruct-q5_k_m.gguf` | Có | |
| 1,5B Q8_0 | `qwen2.5-1.5b-instruct-q8_0.gguf` | Có | Có |
| 3B Q4_0 | `qwen2.5-3b-instruct-q4_0.gguf` | Có | Có |

Tệp lấy từ repo chính thức của Qwen, SHA256 trong `bench/models-sha256.txt`. App tính SHA256 của tệp trước lượt đầu của mỗi phiên và ghi vào `meta.json`; sai thì dừng.

Tham số cố định cho mọi cấu hình (ghi vào `meta.json`):

| Tham số | Giá trị | Lý do |
| --- | --- | --- |
| Số luồng | 4 | Đúng 4 nhân A73; app mẫu tự chọn 4 trên máy 8 nhân; khớp Lần 5. |
| n_ctx | 2048 | Đủ cho prompt 512 + 128 token sinh + chat template. KV cache tăng tuyến tính theo n_ctx nên tính lại được cho n_ctx khác. |
| n_batch, n_ubatch | 512 | Giữ như app mẫu; prompt 512 token đọc trong một lô. |
| Lấy mẫu token | greedy (nhiệt độ 0) | Câu trả lời lặp lại được giữa các lượt. App mẫu mặc định 0,3, phải đổi. |
| Độ dài sinh | 128 token, bỏ qua token kết thúc | Mọi lượt sinh đúng 128 token để token/giây và J/token so được với nhau. |
| mmap | bật (mặc định llama.cpp) | Như app thật; trọng số tính vào RAM dạng tệp ánh xạ (xem mục 3). |
| Bản build CPU | như app mẫu (`GGML_CPU_ALL_VARIANTS`, OpenMP bật) | Giữ như Lần 5. App ghi biến thể CPU llama.cpp chọn (`llama_print_system_info`) vào `meta.json`; phải không có `DOTPROD`. |

## 3. Chỉ số

Mọi mốc thời gian dùng một đồng hồ: `CLOCK_BOOTTIME` tính bằng nano giây (trong Kotlin là `SystemClock.elapsedRealtimeNanos()`, trong C++ là `clock_gettime(CLOCK_BOOTTIME)`), để khớp mốc pha của lượt đo với chuỗi mẫu 100 ms và với bản ghi từ adb.

| Chỉ số | Định nghĩa | Cách lấy |
| --- | --- | --- |
| Thời gian ra token đầu (TTFT, ms) | Từ lúc gọi hàm đo một lượt (đã có prompt dạng chữ) đến lúc lấy mẫu xong token đầu tiên: tách token + đọc prompt + sinh token đầu. | Đo trong C++ (hàm JNI mới, mục 4). |
| Tốc độ đọc prompt (token/giây) | Số token prompt / thời gian `llama_decode` của prompt. | Như trên. |
| Tốc độ sinh (token/giây) | 127 / thời gian từ token đầu đến token thứ 128 (không tính token đầu, đã nằm trong TTFT). | Như trên. |
| RAM đỉnh (MB) | Giá trị lớn nhất của `VmRSS` trong lượt, tách `RssAnon` (KV cache, bộ đệm tính toán) và `RssFile` (trọng số ánh xạ từ tệp). Thêm `VmHWM` cuối mỗi lần mở app. | Đọc `/proc/self/status` mỗi 100 ms. |
| RAM trống thấp nhất (MB) | `MemAvailable` nhỏ nhất trong lượt; số lần nhận `onTrimMemory` và mức. | `/proc/meminfo` mỗi 100 ms; callback của Activity. |
| Dòng điện, điện áp, công suất | Mẫu mỗi 100 ms: dòng (`BATTERY_PROPERTY_CURRENT_NOW`, A51 báo theo mA), điện áp (`EXTRA_VOLTAGE` của `ACTION_BATTERY_CHANGED`, mV; dùng `/sys/class/power_supply/battery/voltage_now` nếu app đọc được). P = \|I\| × V. | BatteryManager, luồng lấy mẫu riêng. |
| Công suất nền (W) | Công suất trung bình 60 giây ngay trước lượt khởi động, app ở tiền cảnh, đã nạp mô hình, không tính toán, cùng độ sáng màn hình. | Như trên. |
| Năng lượng (J) | Tích phân hình thang của P theo thời gian trong từng pha. Báo cả năng lượng thô và năng lượng ròng (trừ công suất nền × thời gian pha). | Tính khi phân tích từ `mau.csv`; app cũng ghi sẵn giá trị thô từng lượt. |
| J/token | Sinh: năng lượng ròng pha sinh / 127. Đọc prompt: năng lượng ròng pha đọc / số token prompt. Cả lượt: năng lượng ròng cả lượt / 128 token sinh. | Khi phân tích. |
| Nhiệt | Trạng thái nhiệt (`PowerManager.getCurrentThermalStatus`), dự báo khoảng nhiệt (`getThermalHeadroom(10)`), nhiệt pin (`EXTRA_TEMPERATURE`). Nhiệt chip (AP) không đọc được từ app nên lấy qua adb (`dumpsys thermalservice`), mỗi 5 giây. | Mẫu 100 ms (nhiệt pin, trạng thái); adb (AP). |
| Xung CPU (MHz) | `scaling_cur_freq` của policy0 (A53) và policy4 (A73). | Đọc trong app nếu đọc được, không thì bộ ghi qua adb như `app_bench.sh` (0,5 giây). |
| Mức pin, trạng thái sạc | `BATTERY_PROPERTY_CAPACITY`, `EXTRA_PLUGGED` đầu và cuối mỗi lượt. | BatteryManager. |
| Thời gian nạp mô hình (ms) | Từ `loadModel` đến khi sẵn sàng. Chỉ ghi để tham khảo vì phụ thuộc bộ đệm tệp của hệ thống. | Kotlin. |

Lượt đo được đánh dấu không hợp lệ (`hop_le = 0`, kèm lý do) nếu trong lượt: app rời tiền cảnh (`onPause`), màn hình tắt, máy đang sạc ở chế độ `pin`, số token prompt khác mục tiêu, hoặc có `onTrimMemory` mức `RUNNING_CRITICAL` trở lên. Lượt không hợp lệ vẫn ghi lại, không xoá.

## 4. Thay đổi cần làm trong app (cho bước 9)

1. **Hàm JNI đo một lượt** trong `ai_chat.cpp`, ví dụ `benchRequest(prompt: String, nGen: Int): LongArray`: xoá KV cache (`llama_memory_clear`), tách token prompt đã định dạng sẵn, đọc prompt theo lô 512, sinh `nGen` token greedy bỏ qua token kết thúc. Trả về số token prompt, các mốc `CLOCK_BOOTTIME` (bắt đầu, xong đọc prompt, token đầu, token cuối) và số token đã sinh. Không đi qua `sendUserPrompt` (luồng chuỗi Flow của Kotlin làm lệch mốc thời gian và giữ lịch sử hội thoại).
2. **Khởi tạo context** với n_ctx 2048 và sampler greedy cho chế độ đo, không đổi hành vi của chế độ chat.
3. **Luồng lấy mẫu** (Kotlin, ưu tiên thấp, ngoài 4 luồng tính toán): mỗi 100 ms ghi một dòng vào `mau.csv`: mốc thời gian, pha hiện tại, dòng, điện áp, RSS, RssAnon, RssFile, MemAvailable, trạng thái nhiệt, nhiệt pin, xung CPU (nếu đọc được). Ghi thời gian thật giữa hai mẫu để biết bộ đếm dòng của máy cập nhật nhanh tới đâu.
4. **Bộ điều khiển phiên đo** nhận tham số từ `adb shell am start` (mục 6), chạy theo quy trình mục 5, ghi `meta.json`, `luot.csv`, `mau.csv` vào `files/results/<mã phiên>/` trong thư mục ngoài của app, `flush` sau mỗi lượt.
5. **Giữ điều kiện tiền cảnh:** `FLAG_KEEP_SCREEN_ON`, theo dõi `onPause`/`onStop`, ghi dòng logcat `ThesisBench` (`START`, `LUOT`, `DONE`, `LOI`) để script trên máy tính biết tiến độ như `app_bench.sh`.
6. **Prompt cố định** trong `assets/prompts/`: `vi-128.txt` và `vi-512.txt`, mỗi tệp là toàn bộ prompt đã áp chat template của Qwen2.5 (lời dặn hệ thống + yêu cầu tóm tắt một đoạn Wikipedia tiếng Việt). Soạn trên máy tính bằng `llama-tokenize` để ra đúng 128 và 512 token với tokenizer Qwen2.5 (chung cho 0,5B, 1,5B, 3B). App kiểm lại số token mỗi lượt. Đoạn văn lấy từ Wikipedia tiếng Việt (CC BY-SA 4.0), ghi nguồn bài và ngày lấy trong `assets/prompts/NGUON.md`.

Giữ nguyên chế độ `bench_model` cũ để chạy lại được Lần 5.

## 5. Quy trình một lần mở app (một cấu hình)

Máy tính (script mới `bench/app_rq.sh`, dựa trên `app_bench.sh`) làm trước khi mở app: `device.sh prepare`, chờ trạng thái nhiệt 0 và chip ≤ 40 °C (`wait_cool`), đánh thức và mở khoá màn hình, bật bộ ghi xung và nhiệt AP qua adb, kiểm tra không sạc (chế độ `pin`) và pin ≥ 50%.

**Chế độ `rq2`** (mỗi lần mở app khoảng 5–12 phút tuỳ cấu hình):

1. Mở app, nạp mô hình, ghi thời gian nạp, kiểm SHA256 (lần đầu trong phiên).
2. Đo công suất nền 60 giây.
3. Một lượt khởi động: prompt 128, sinh 128. Ghi lại nhưng không dùng khi phân tích (`khoi_dong = 1`).
4. 5 lượt prompt 128 và 5 lượt prompt 512 xen kẽ (128, 512, 128, …), mỗi lượt sinh 128 token, không nghỉ giữa các lượt.
5. Ghi `VmHWM`, dòng `DONE`, đóng app (`am force-stop`) để lần mở sau bắt đầu từ tiến trình mới (RAM đỉnh tính riêng từng cấu hình).

Một **vòng** là 6 cấu hình RQ2 theo thứ tự xáo ngẫu nhiên (ghi seed vào tệp tổng hợp). Chạy **2 vòng**, mỗi vòng xáo lại, nên mỗi cấu hình có 10 lượt cho mỗi độ dài prompt như đề cương. Được cắm sạc giữa hai vòng; sau khi sạc phải chờ nguội lại.

**Chế độ `rq3`** (chạy liên tục): sau công suất nền và lượt khởi động, lặp prompt 128 + sinh 128 không nghỉ trong 20 phút (cố định thời gian để các cấu hình chịu nhiệt như nhau; số lượt khác nhau giữa cấu hình). Mỗi cấu hình RQ3 chạy riêng, máy nguội hoàn toàn trước mỗi lần, pin ≥ 50%. Phân tích: tốc độ sinh mỗi lượt so với trung bình 3 lượt đầu; "bắt đầu giảm" là lượt đầu tiên mà 2 lượt liên tiếp thấp hơn 90% mức đó.

**Chế độ `nen`**: chỉ đo công suất nền 5 phút với app mở, không nạp mô hình, để kiểm tra bộ đo (bước 10).

**Lặp khi cắm sạc** (vế "trạng thái sạc" của RQ2): chạy lại chế độ `rq2` một vòng cho 1,5B Q4_0 và 1,5B Q8_0 với nhãn `sac`; bỏ các cột năng lượng.

Dừng giữa chừng: chạy lại cùng lệnh thì script bỏ qua các lần mở app đã có dòng `DONE` trong cùng phiên, lần mở dở thì xoá và chạy lại cả lần đó.

## 6. Tham số khởi động

```bash
adb shell am start -n com.example.llama.aichat/com.example.llama.MainActivity \
  --es mode rq2 --es model qwen2.5-1.5b-instruct-q4_0.gguf \
  --es session 20270115-pin-v1 --ei round 1 --ei reps 5 --ei warmup 1 \
  --ei gen 128 --es prompts 128,512 --ei baseline_s 60 --ei sample_ms 100 --es label pin
```

`mode`: `rq2` | `rq3` | `nen`; với `rq3` thêm `--ei minutes 20`. Thiếu tham số thì dùng giá trị ở trên.

## 7. Tệp kết quả

Mỗi phiên một thư mục `files/results/<session>/` trên máy, script kéo về `bench/results/app-<session>/`.

**`meta.json`** (một tệp mỗi lần mở app, đặt tên `meta-<round>-<model>.json`): thông tin máy (`Build.MODEL`, phiên bản Android, bản vá bảo mật), commit llama.cpp, `llama_print_system_info`, phiên bản app, tên tệp và SHA256 mô hình, kích thước tệp, mọi tham số mục 2 và mục 6, nguồn đọc điện áp và xung CPU (app hay adb), công suất nền đo được, chu kỳ cập nhật thực tế của bộ đếm dòng.

**`luot.csv`** (một dòng mỗi lượt, cộng dồn cho cả phiên):

| Cột | Ý nghĩa |
| --- | --- |
| `phien, vong, thu_tu, mo_hinh, nhan` | Mã phiên, số vòng, thứ tự cấu hình trong vòng, tệp GGUF, `pin`/`sac` |
| `che_do, luot, khoi_dong, hop_le, ly_do` | `rq2`/`rq3`; số lượt; 1 nếu là lượt khởi động; 1/0 và lý do nếu không hợp lệ |
| `t_bat_dau_ns, t_doc_xong_ns, t_token_dau_ns, t_ket_thuc_ns` | Mốc `CLOCK_BOOTTIME` |
| `n_prompt, n_sinh` | Số token prompt thực tế, số token sinh |
| `ttft_ms, doc_tps, sinh_tps` | Tính sẵn theo mục 3 |
| `rss_dinh_mb, rss_anon_dinh_mb, rss_file_dinh_mb, memavail_min_mb, trim_max` | RAM trong lượt |
| `nang_luong_tho_j, cong_suat_tb_w, cong_suat_nen_w` | Năng lượng thô cả lượt, công suất trung bình, công suất nền của lần mở app |
| `pin_dau, pin_cuoi, sac` | Mức pin (%), trạng thái sạc |
| `nhiet_tt_dau, nhiet_tt_cuoi, headroom_dau, headroom_cuoi, nhiet_pin_dau, nhiet_pin_cuoi` | Nhiệt |
| `xung_a73_tb_mhz, xung_a73_min_mhz` | Xung nhân lớn trong pha sinh (để trống nếu xung chỉ có qua adb) |

**`mau.csv`** (mẫu 100 ms): `t_ns, pha, dong_ma, dien_ap_mv, cong_suat_w, rss_mb, rss_anon_mb, rss_file_mb, memavail_mb, nhiet_tt, nhiet_pin, xung_a53_mhz, xung_a73_mhz`. `pha` là `nap`, `nen`, `doc`, `sinh`, `nghi`.

Trên máy tính thêm `freq.txt` và `ap.txt` (bộ ghi qua adb) và `run.log` như các lần đo thử.

## 8. Tiêu chí app đạt (kiểm ở bước 10)

| Kiểm tra | Đạt khi |
| --- | --- |
| Tốc độ khớp đo thử | 1,5B Q4_0, 1,5B Q4_K_M, 1,5B Q8_0, 0,5B Q4_K_M: tốc độ sinh lệch không quá 5% so với Lần 5; tốc độ đọc prompt 128 lệch không quá 10% (Lần 5 dùng token ngẫu nhiên, nay là văn bản thật). |
| Bộ lấy mẫu không làm chậm | Tốc độ sinh của 1,5B Q4_0 khi bật lấy mẫu 100 ms chậm không quá 2% so với khi tắt. |
| Chu kỳ cập nhật dòng điện | Ghi được bộ đếm dòng của A51 thực sự đổi giá trị sau bao lâu. Nếu chậm hơn 1 giây: chỉ báo năng lượng gộp theo cấu hình (cộng 10 lượt), không báo theo từng lượt, và ghi vào giới hạn. |
| Dấu và đơn vị dòng điện | Chế độ `nen` khi chạy pin cho dòng ổn định, cùng dấu, đúng mA (so với `dumpsys battery` và mức tụt pin sau 5 phút). |
| Công suất nền | Có số công suất nền ổn định (độ lệch chuẩn của trung bình 10 giây nhỏ hơn 10%). |
| Dừng rồi chạy tiếp | Tắt app giữa một lần mở; chạy lại lệnh thì phiên tiếp tục đúng chỗ, không trùng hay mất lượt đã có `DONE`. |
| Đọc được từ app | Ghi rõ app đọc được hay không: `scaling_cur_freq`, `voltage_now`, `/proc/self/status`. Cái nào không đọc được thì dùng nguồn dự phòng ở mục 3. |

## 9. Ngoài phạm vi

- App không chấm chất lượng câu trả lời; điểm chất lượng lấy từ đo trên máy tính (đã kiểm 50 câu trên A51 trùng 94,8%).
- Không đo GPU/NPU của Exynos 9611; llama.cpp chỉ dùng CPU trên máy này.
- Không áp các ngưỡng "dùng được" (5,6 token/giây, chờ ≤ 10 giây, ±3 điểm) trong app; ngưỡng dùng khi phân tích ở bước 14.
