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

Tệp lấy từ repo chính thức của Qwen, SHA256 trong `bench/models-sha256.txt`. Script trên máy tính (`bench/app_rq.sh`) kiểm SHA256 của các tệp trên điện thoại một lần đầu phiên, trước khi chờ nguội, sai thì dừng. (Bản đầu của đặc tả để app tự tính; đổi vì băm tệp 2 GB làm máy nóng lên ngay trước lúc đo.)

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
| Dòng điện, điện áp, công suất | Mẫu mỗi 100 ms: dòng (`BATTERY_PROPERTY_CURRENT_NOW`, A51 báo theo mA), điện áp (`EXTRA_VOLTAGE` của `ACTION_BATTERY_CHANGED`, mV). P = \|I\| × V; khi chạy pin dòng âm (mục 10), nên lấy trị tuyệt đối. Bộ đếm dòng của A51 đổi giá trị mỗi khoảng 0,25–0,31 giây (mục 10), nên mẫu 100 ms lặp lại giá trị cũ; vẫn lấy 100 ms để bắt kịp lúc giá trị đổi. Điện áp của máy chỉ cập nhật 30 giây một lần trong khi thực tế tụt khoảng 3,5% lúc CPU chạy nặng (mục 10), nên công suất có thể lệch tới khoảng 4% trong 30 giây đầu mỗi lần đổi tải; khi phân tích tính thêm năng lượng với điện áp cố định bằng trung bình của lần mở app để xem kết luận có đổi không. Bộ đếm điện lượng (`BATTERY_PROPERTY_CHARGE_COUNTER`) chỉ đổi theo bước khoảng 7,6 mAh, chỉ dùng để đối chiếu tổng của cả lần mở app. | BatteryManager, luồng lấy mẫu riêng. App không đọc được các tệp pin trong `/sys` (mục 10). |
| Công suất nền (W) | Công suất trung bình 60 giây ngay trước lượt khởi động, app ở tiền cảnh, đã nạp mô hình, không tính toán, cùng độ sáng màn hình. Đo thêm 30 giây "nền sau" ngay sau lượt cuối: kiểm tra qua adb cho thấy dòng lúc rảnh sau khi chạy nặng cao hơn trước khoảng 70% (mục 10). Số chính trừ nền trước; nền sau dùng để xem năng lượng ròng nhạy tới đâu. | Như trên. |
| Năng lượng (J) | Tích phân hình thang của P theo thời gian trong từng pha. Báo cả năng lượng thô và năng lượng ròng (trừ công suất nền × thời gian pha). | Tính khi phân tích từ `mau.csv`; app cũng ghi sẵn giá trị thô từng lượt. |
| J/token | Sinh: năng lượng ròng pha sinh / 127. Đọc prompt: năng lượng ròng pha đọc / số token prompt. Cả lượt: năng lượng ròng cả lượt / 128 token sinh. | Khi phân tích. |
| Nhiệt | Trạng thái nhiệt (`PowerManager.getCurrentThermalStatus`), dự báo khoảng nhiệt (`getThermalHeadroom(10)`), nhiệt pin (`EXTRA_TEMPERATURE`). Nhiệt chip (AP) không đọc được từ app (`/sys/class/thermal` bị chặn, mục 10) nên lấy qua adb (`dumpsys thermalservice`), mỗi 5 giây. | Mẫu 100 ms (nhiệt pin, trạng thái); adb (AP). |
| Xung CPU (MHz) | `scaling_cur_freq` của policy0 (A53) và policy4 (A73). | Đọc trong app (app đọc được, mục 10), cùng mẫu 100 ms. Bộ ghi qua adb như `app_bench.sh` chỉ giữ làm dự phòng. |
| Mức pin, trạng thái sạc | `BATTERY_PROPERTY_CAPACITY`, `EXTRA_PLUGGED` đầu và cuối mỗi lượt. | BatteryManager. |
| Thời gian nạp mô hình (ms) | Từ `loadModel` đến khi sẵn sàng. Chỉ ghi để tham khảo vì phụ thuộc bộ đệm tệp của hệ thống. | Kotlin. |

Lượt đo được đánh dấu không hợp lệ (`hop_le = 0`, kèm lý do) nếu trong lượt: app rời tiền cảnh (`onPause`), màn hình tắt, máy đang sạc ở chế độ `pin`, số token prompt khác mục tiêu, hoặc có `onTrimMemory` mức `RUNNING_CRITICAL` trở lên. Lượt không hợp lệ vẫn ghi lại, không xoá.

## 4. Thay đổi trong app (đã làm ở bước 9, 07/12/2026)

1. **Hàm JNI đo một lượt** trong `ai_chat.cpp`, ví dụ `benchRequest(prompt: String, nGen: Int): LongArray`: xoá KV cache (`llama_memory_clear`), tách token prompt đã định dạng sẵn, đọc prompt theo lô 512, sinh `nGen` token greedy bỏ qua token kết thúc. Trả về số token prompt, các mốc `CLOCK_BOOTTIME` (bắt đầu, xong đọc prompt, token đầu, token cuối) và số token đã sinh. Không đi qua `sendUserPrompt` (luồng chuỗi Flow của Kotlin làm lệch mốc thời gian và giữ lịch sử hội thoại).
2. **Khởi tạo context** với n_ctx 2048 và sampler greedy cho chế độ đo, không đổi hành vi của chế độ chat.
3. **Luồng lấy mẫu** (Kotlin, ưu tiên thấp, ngoài 4 luồng tính toán): mỗi 100 ms ghi một dòng vào `mau.csv`: mốc thời gian, pha hiện tại, dòng, điện áp, RSS, RssAnon, RssFile, MemAvailable, trạng thái nhiệt, nhiệt pin, xung CPU. Ghi thời gian thật của từng mẫu để kiểm lại chu kỳ cập nhật của bộ đếm dòng.
4. **Bộ điều khiển phiên đo** nhận tham số từ `adb shell am start` (mục 6), chạy theo quy trình mục 5, ghi `meta.json`, `luot.csv`, `mau.csv` vào `files/results/<mã phiên>/` trong thư mục ngoài của app, `flush` sau mỗi lượt.
5. **Giữ điều kiện tiền cảnh:** `FLAG_KEEP_SCREEN_ON`, theo dõi `onPause`/`onStop`, ghi dòng logcat `ThesisBench` (`START`, `LUOT`, `DONE`, `LOI`) để script trên máy tính biết tiến độ như `app_bench.sh`.
6. **Prompt cố định** trong `assets/prompts/`: `vi-128.txt` và `vi-512.txt`, mỗi tệp là toàn bộ prompt đã áp chat template của Qwen2.5 (lời dặn hệ thống + yêu cầu tóm tắt một đoạn Wikipedia tiếng Việt). Soạn trên máy tính bằng `llama-tokenize` để ra đúng 128 và 512 token với tokenizer Qwen2.5 (chung cho 0,5B, 1,5B, 3B). App kiểm lại số token mỗi lượt. Đoạn văn lấy từ Wikipedia tiếng Việt (CC BY-SA 4.0), ghi nguồn bài và ngày lấy trong `assets/prompts/NGUON.md`.

Giữ nguyên chế độ `bench_model` cũ để chạy lại được Lần 5.

## 5. Quy trình một lần mở app (một cấu hình)

Máy tính (script mới `bench/app_rq.sh`, dựa trên `app_bench.sh`) làm trước khi mở app: `device.sh prepare`, chờ trạng thái nhiệt 0, chip ≤ 40 °C và trần xung A73 không bị hạ (`wait_cool`, đo 10 giây một lần), đánh thức và mở khoá màn hình, bật bộ ghi xung và nhiệt AP qua adb, kiểm tra không sạc (chế độ `pin`) và pin ≥ 30% (`MIN_PIN`; hạ từ 50% ngày 07/12/2026 để một lần sạc đầy chạy trọn một vòng; mức pin đầu và cuối mỗi lượt đã ghi trong `luot.csv` nên khi phân tích kiểm được tốc độ có phụ thuộc mức pin không).

**Chế độ `rq2`** (mỗi lần mở app khoảng 5–12 phút tuỳ cấu hình):

1. Mở app, nạp mô hình, ghi thời gian nạp, kiểm SHA256 (lần đầu trong phiên).
2. Đo công suất nền 60 giây.
3. Một lượt khởi động: prompt 128, sinh 128. Ghi lại nhưng không dùng khi phân tích (`khoi_dong = 1`).
4. 5 lượt prompt 128 và 5 lượt prompt 512 xen kẽ (128, 512, 128, …), mỗi lượt sinh 128 token, không nghỉ giữa các lượt.
5. Đo công suất nền sau 30 giây (pha `nen_sau`).
6. Ghi `VmHWM`, dòng `DONE`, đóng app (`am force-stop`) để lần mở sau bắt đầu từ tiến trình mới (RAM đỉnh tính riêng từng cấu hình).

Một **vòng** là 6 cấu hình RQ2 theo thứ tự xáo ngẫu nhiên (ghi seed vào tệp tổng hợp). Chạy **2 vòng**, mỗi vòng xáo lại, nên mỗi cấu hình có 10 lượt cho mỗi độ dài prompt như đề cương. Seed là chuỗi `<phiên>-<vòng>`; `app_rq.sh` biến nó thành dòng số ngẫu nhiên bằng AES-CTR (`openssl enc`) rồi đưa cho `shuf`, nên chạy lại ra đúng thứ tự cũ và thứ tự được in ra `run.log`. Lỗi đã sửa 08/12/2026: bản trước đưa thẳng chuỗi lặp `yes "<phiên>-<vòng>"` cho `shuf`, mà `shuf` chỉ đọc vài byte đầu giống nhau, nên vòng 1 của bảng A (`rq2a`) và bảng B (`rq2b`) cùng chạy theo một thứ tự: 0,5B Q4_K_M, 3B Q4_0, 1,5B Q4_0, Q4_K_M, Q5_K_M, Q8_0. Vòng 2 (bản đã sửa) xáo thật, nên mỗi cấu hình không còn luôn đứng cùng một chỗ. Được cắm sạc giữa hai vòng; sau khi sạc phải chờ nguội lại.

**Chế độ `rq2nghi`** (bảng B, thêm ngày 07/12/2026 sau bước 10): như `rq2`, nhưng trước mỗi lượt đo app chờ máy nguội về mức lúc bắt đầu. Mức tham chiếu là `getThermalHeadroom(10)` đọc ngay sau pha nền (ghi `headroom_ref` vào `meta.json`). Từ bảng B vòng 1 (phiên `rq2b`, 07/12/2026) app không nghỉ cố định: đo 2 giây một lần và chạy lượt kế ngay khi trạng thái nhiệt bằng 0, trần xung A73 (`policy4/scaling_max_freq`) bằng xung tối đa phần cứng (`cpuinfo_max_freq`, 2314 MHz) ở 2 lần đo liên tiếp (không còn bị hạ xung), và thêm một trong hai: (1) headroom không quá mức tham chiếu + 0,03 (`nghi_tol`), ghi `nghi_dat = 1`; (2) máy không nguội thêm: headroom giảm ít hơn 0,005 (`nghi_phang`) trong 20 giây gần nhất (`nghi_cua_so_s`) và không quá mức tham chiếu + 0,05 (`nghi_tran`), ghi `nghi_dat = 2`. Nghỉ ít nhất 0 giây (`nghi_min_s`), nhiều nhất 600 giây; lượt hết 600 giây mà chưa đạt vẫn đo, ghi `nghi_dat = 0`. Điều kiện (2) thêm sau khi xem đường nguội của 0,5B ở lần chạy đầu phiên `rq2b`: headroom giảm nhanh trong 60–90 giây đầu (0,82 xuống 0,73) rồi gần như đứng yên ở 0,722–0,726, ngay trên ngưỡng 0,720, khiến một lượt nghỉ tới 184 giây chỉ để giảm thêm 0,005 (khoảng 0,2% tốc độ). Lần chạy đó dừng khi 0,5B còn dở và chạy lại từ đầu để mọi cấu hình đo cùng một cách. Mỗi lần đo lúc nghỉ ghi một dòng `NGHI_MAU` vào logcat (headroom, trạng thái nhiệt, trần xung) để xem đường nguội. Bản chạy thử trước đó (bước 10) dùng nghỉ ít nhất 20 giây và ngưỡng + 0,02, nghỉ 100–128 giây mỗi lượt.
Lý do chọn ngưỡng: app không đọc được nhiệt độ chip (`/sys/class/thermal` bị chặn cả với adb shell), chỉ có trạng thái nhiệt, headroom (Android tính từ cảm biến nhiệt vỏ máy) và nhiệt pin. Trần xung đọc được nhưng chỉ phản ánh nhiệt tức thời: thử chạy 4 vòng lặp bận trên A73, trần nhảy giữa 1768 và 2314 MHz mỗi vài giây và về 2314 MHz gần như ngay khi hết tải, nên một mình nó không cho biết máy đã nguội. Headroom mới là thước đo độ nóng còn tích lại trong máy. Số liệu bảng A cho thấy với 1,5B Q4_0 tốc độ sinh giảm khoảng 0,4% mỗi 0,01 headroom, nên ngưỡng + 0,03 làm lượt chậm hơn máy nguội hẳn khoảng 1%, đổi lại nghỉ ngắn hơn ngưỡng + 0,02. Pha nghỉ ghi trong `mau.csv` là `nghi_cho`. Lý do: bước 10 cho thấy máy giảm xung vì nhiệt chỉ sau khoảng 1 phút, nên tốc độ ở `rq2` tụt 5–9% qua các lượt (mục 12).

**Báo kết quả RQ2 thành 2 bảng** (chốt 07/12/2026): bảng A từ `rq2` (dùng liên tục, máy nóng dần, giống người dùng chat liên tục) và bảng B từ `rq2nghi` (mỗi lượt bắt đầu từ máy nguội, là giới hạn trên). Cùng 6 cấu hình, 2 vòng, cùng prompt. Kết luận "dùng được" lấy theo bảng A; bảng B để so với các bài báo đo ngắn lúc máy nguội và để biết nhiệt làm mất bao nhiêu tốc độ. Bảng tổng hợp do `bench/tong_hop_rq2.py` tính (J/token theo mục 3, tích phân hình thang từ `mau.csv`), đưa vào tab "Kết quả RQ2" của sheet.

**Chế độ `rq3`** (chạy liên tục): sau công suất nền và lượt khởi động, lặp prompt 128 + sinh 128 không nghỉ trong 20 phút (cố định thời gian để các cấu hình chịu nhiệt như nhau; số lượt khác nhau giữa cấu hình). Mỗi cấu hình RQ3 chạy riêng, máy nguội hoàn toàn trước mỗi lần, pin ≥ 30%. Phân tích: tốc độ sinh mỗi lượt so với trung bình 3 lượt đầu; "bắt đầu giảm" là lượt đầu tiên mà 2 lượt liên tiếp thấp hơn 90% mức đó.

**Chế độ `nen`**: chỉ đo công suất nền 5 phút với app mở, không nạp mô hình, để kiểm tra bộ đo (bước 10).

**Lặp khi cắm sạc** (vế "trạng thái sạc" của RQ2): chạy lại chế độ `rq2` một vòng cho 1,5B Q4_0 và 1,5B Q8_0 với nhãn `sac`; bỏ các cột năng lượng.

Dừng giữa chừng, máy tính hoặc điện thoại bị sập: chạy lại đúng lệnh cũ (cùng mã phiên).
- Lần mở app đã xong (`meta` có `"done": true`) thì bỏ qua.
- Máy tính sập nhưng app trên điện thoại vẫn đang đo đúng cấu hình đó thì script nối vào và chờ app xong, không mở lại. Đã thử ngày 07/12/2026: `kill -9` script giữa lúc đo 0,5B, chạy lại thì script nối vào đúng lần mở app đang chạy.
- Lần mở dở (app bị tắt, điện thoại khởi động lại) thì app xoá dòng cũ và đo lại trọn lần đó. Đơn vị chạy lại là một lần mở app, không phải từng lượt: ở bảng A các lượt nối nhau và nóng dần, ghép lượt của hai lần mở app sẽ làm sai điều kiện nhiệt.
- Kết quả được kéo về máy tính sau mỗi lần mở app.
- Script luôn tự dừng: mọi lệnh adb có giới hạn thời gian (`ADB_TIMEOUT_S`, 300 giây), chờ nguội tối đa 30 phút, chờ một lần mở app tối đa 45 phút (`rq3`: số phút + 20; `rq2nghi`: thêm thời gian nghỉ tối đa), chờ adb nối lại tối đa 30 phút; xong phiên ghi `XONG PHIÊN` vào `run.log`. Áp dụng cho mọi chế độ (`rq2`, `rq2nghi`, `rq3`, `nen`) vì cùng một script.
- Mất adb: script thử nối lại mỗi 30 giây, tối đa 30 phút (`ADB_WAIT_S`), rồi dừng và nhắc chạy lại. Điện thoại khởi động lại thì phải bật lại adb qua Wi-Fi bằng USB (`adb tcpip 5555`).

## 6. Tham số khởi động

```bash
adb shell am start -n com.example.llama.aichat/com.example.llama.MainActivity \
  --es mode rq2 --es model qwen2.5-1.5b-instruct-q4_0.gguf \
  --es session 20270115-pin-v1 --ei round 1 --ei reps 5 --ei warmup 1 \
  --ei gen 128 --es prompts 128,512 --ei baseline_s 60 --ei sample_ms 100 --es label pin
```

`mode`: `rq2` | `rq2nghi` | `rq3` | `nen`; với `rq3` thêm `--ei minutes 20`; với `rq2nghi` có thể đổi `--ei nghi_min_s 0 --ei nghi_max_s 600 --ef nghi_tol 0.03` (script `app_rq.sh` luôn truyền `nghi_tol`, mặc định 0.03); thêm `--ef nghi_phang 0.005 --ei nghi_cua_so_s 20 --ef nghi_tran 0.05`. Thiếu tham số thì dùng giá trị ở trên.

## 7. Tệp kết quả

Mỗi phiên một thư mục `files/results/<session>/` trên máy, script kéo về `bench/results/app-<session>/`.

**`meta-<vòng>-<mô hình>-<chế độ>-<nhãn>.json`** (một tệp mỗi lần mở app): thông tin máy (`Build.MODEL`, phiên bản Android, bản vá bảo mật), commit llama.cpp, `llama_print_system_info`, phiên bản app, tên tệp và SHA256 mô hình, kích thước tệp, mọi tham số mục 2 và mục 6, nguồn đọc điện áp và xung CPU (app hay adb), công suất nền đo được, chu kỳ cập nhật thực tế của bộ đếm dòng.

**`luot.csv`** (một dòng mỗi lượt, cộng dồn cho cả phiên):

| Cột | Ý nghĩa |
| --- | --- |
| `phien, vong, thu_tu, mo_hinh, nhan, che_do` | Mã phiên, số vòng, thứ tự cấu hình trong vòng, tệp GGUF, `pin`/`sac`, `rq2`/`rq2nghi`/`rq3` |
| `luot, khoi_dong, prompt_muc_tieu, hop_le, ly_do` | Số lượt; 1 nếu là lượt khởi động; 128 hoặc 512; 1/0 và lý do nếu không hợp lệ |
| `t_bat_dau_ns, t_tach_xong_ns, t_doc_xong_ns, t_token_dau_ns, t_ket_thuc_ns` | Mốc `CLOCK_BOOTTIME` |
| `n_prompt, n_sinh, n_eog, bam_token` | Số token prompt thực tế, số token sinh, số lần greedy chọn token kết thúc (vẫn sinh tiếp), mã băm FNV-1a của dãy token sinh ra (cùng prompt phải ra cùng mã) |
| `ttft_ms, doc_tps, sinh_tps` | Tính sẵn theo mục 3 |
| `rss_dinh_mb, rss_anon_dinh_mb, rss_file_dinh_mb, memavail_min_mb, trim_max` | RAM trong lượt |
| `nang_luong_tho_j, cong_suat_tb_w, cong_suat_nen_w, so_mau` | Năng lượng thô cả lượt, công suất trung bình, công suất nền của lần mở app, số mẫu trong lượt |
| `pin_dau, pin_cuoi, sac_dau, sac_cuoi` | Mức pin (%), trạng thái sạc (`EXTRA_PLUGGED`, 0 là không sạc) |
| `nhiet_tt_dau, nhiet_tt_cuoi, headroom_dau, headroom_cuoi, nhiet_pin_dau, nhiet_pin_cuoi` | Nhiệt. `headroom_dau` lấy giá trị cuối lượt trước vì Android trả NaN nếu gọi lại trong khoảng 1 giây |
| `xung_a73_tb_mhz, xung_a73_min_mhz` | Xung nhân lớn trong pha sinh (để trống nếu xung chỉ có qua adb) |
| `nghi_s, nghi_dat` | Chỉ ở `rq2nghi`: số giây đã nghỉ trước lượt; `nghi_dat` 1 nếu đã nguội về mức tham chiếu + `nghi_tol`, 2 nếu máy không nguội thêm (trong mức tham chiếu + `nghi_tran`), 0 nếu hết thời gian nghỉ tối đa |

**`mau-<vòng>-<mô hình>-<chế độ>-<nhãn>.csv`** (mẫu 100 ms, một tệp mỗi lần mở app): `t_ns, pha, dong_ma, dien_ap_mv, cong_suat_w, rss_mb, rss_anon_mb, rss_file_mb, memavail_mb, nhiet_tt, nhiet_pin, xung_a53_mhz, xung_a73_mhz, tran_a73_mhz` (cột cuối có từ phiên `rq2b`: trần xung A73 do bộ điều nhiệt đặt). `pha` là `nap`, `nen`, `doc`, `sinh`, `nghi`, `nghi_cho` (chờ nguội ở `rq2nghi`), `nen_sau`.

Trên máy tính thêm `ap.txt` (nhiệt chip qua adb), `freq.txt` nếu bật bộ ghi xung dự phòng, và `run.log` như các lần đo thử.

## 8. Tiêu chí app đạt (kiểm ở bước 10)

| Kiểm tra | Đạt khi |
| --- | --- |
| Tốc độ khớp đo thử | 1,5B Q4_0, 1,5B Q4_K_M, 1,5B Q8_0, 0,5B Q4_K_M: tốc độ sinh lệch không quá 5% so với Lần 5; tốc độ đọc prompt 128 lệch không quá 10% (Lần 5 dùng token ngẫu nhiên, nay là văn bản thật). |
| Bộ lấy mẫu không làm chậm | Tốc độ sinh của 1,5B Q4_0 khi bật lấy mẫu 100 ms chậm không quá 2% so với khi tắt. |
| Chu kỳ cập nhật dòng điện | Đã đo qua adb: khoảng 0,25–0,31 giây cả lúc rảnh và lúc CPU chạy nặng (mục 10), nhanh hơn ngưỡng 1 giây nên báo được năng lượng theo từng lượt. Kiểm lại trong app bằng `mau.csv`; nếu qua BatteryManager chậm hơn 1 giây thì chỉ báo năng lượng gộp theo cấu hình và ghi vào giới hạn. |
| Dấu và đơn vị dòng điện | Đã kiểm qua adb (mục 10): sạc thì dương, chạy pin thì âm, đơn vị mA. Kiểm lại trong app: chế độ `nen` khi chạy pin cho dòng âm ổn định, cùng độ lớn với số đọc qua adb. |
| Công suất nền | Có số công suất nền ổn định (độ lệch chuẩn của trung bình 10 giây nhỏ hơn 10%). |
| Dừng rồi chạy tiếp | Tắt app giữa một lần mở; chạy lại lệnh thì phiên tiếp tục đúng chỗ, không trùng hay mất lượt đã có `DONE`. |
| Đọc được từ app | Đã kiểm bằng `run-as` (mục 10). Kiểm lại trong app thật: đọc được `scaling_cur_freq`, `/proc/self/status`, `/proc/meminfo` và `meta.json` ghi rõ nguồn của từng chỉ số. |

## 9. Ngoài phạm vi

- App không chấm chất lượng câu trả lời; điểm chất lượng lấy từ đo trên máy tính (đã kiểm 50 câu trên A51 trùng 94,8%).
- Không đo GPU/NPU của Exynos 9611; llama.cpp chỉ dùng CPU trên máy này.
- Không áp các ngưỡng "dùng được" (5,6 token/giây, chờ ≤ 10 giây, ±3 điểm) trong app; ngưỡng dùng khi phân tích ở bước 14.

## 10. Kiểm tra trên A51 (07/12/2026)

Làm sau khi viết bản đặc tả, máy nối USB (đang sạc, pin 97%), Android 13, SELinux Enforcing.

**Quyền đọc của app.** Build bản debug của app mẫu (cùng mã nguồn, cùng khoá ký), cài đè, chạy lệnh bằng `run-as com.example.llama.aichat` (ngữ cảnh SELinux `runas_app`, quyền đọc tệp gần như app thường), rồi cài lại bản release (SHA256 khớp `bench/models-sha256.txt`; 5 tệp mô hình trong thư mục app vẫn còn).

| Tệp | App đọc được |
| --- | --- |
| `/sys/devices/system/cpu/cpufreq/policy0/scaling_cur_freq`, `policy4/scaling_cur_freq`, `policy4/scaling_max_freq` | Có |
| `/proc/self/status`, `/proc/meminfo` | Có |
| `/sys/class/power_supply/battery/current_now`, `voltage_now`, `charge_counter`, `temp` | Không (Permission denied) |
| `/sys/class/thermal/thermal_zone0/temp` | Không (Permission denied) |

Hệ quả: xung CPU và RAM lấy trong app; dòng, điện áp, nhiệt pin lấy qua BatteryManager và `ACTION_BATTERY_CHANGED`; nhiệt chip lấy qua adb. `runas_app` không hoàn toàn trùng ngữ cảnh của app thường (`untrusted_app`), nên app ở bước 9 phải ghi lại nguồn thật của từng chỉ số.

**Bộ đếm pin.** Đọc liên tục `current_now`, `voltage_now`, `charge_counter` qua adb shell trong 19,4 giây (12.321 lần đọc, mỗi lần cách khoảng 1,5 ms):

- Dòng điện đổi giá trị đều mỗi 0,309 giây (các khoảng dài hơn là bội 2 hoặc 3 lần, lúc giá trị không đổi). Khi sạc USB: 623–681 mA, dương. BatteryManager lấy từ cùng nguồn nên dự kiến cùng chu kỳ; kiểm lại trong app.
- Điện áp đổi 1 lần (4,245 → 4,244 V), bước 1 mV: đổi chậm, đọc thưa không làm sai công suất đáng kể.
- Bộ đếm điện lượng đổi 2 lần, cách 10,2 giây, bước khoảng 7,6 mAh: quá thô cho từng lượt.

**Khi chạy pin.** Chuyển adb sang Wi-Fi, rút cáp (pin 100%, màn hình bật), chờ 60 giây rồi đọc `current_now`, `voltage_now` và xung A73 khoảng 65 ms một lần: 60 giây rảnh, 60 giây có 4 vòng lặp bận chạy trong adb shell, 30 giây rảnh lại.

| Pha | Dòng (mA, trung vị; p10–p90) | Điện áp (V) | Chu kỳ đổi giá trị của dòng | Xung A73 (trung vị) |
| --- | --- | --- | --- | --- |
| Rảnh | −110 (−133 đến −81) | 4,167 → 4,156 | 0,24–0,25 giây | 936 MHz |
| 4 nhân chạy nặng | −807 (−894 đến −714) | 4,156 → 4,010 | 0,25 giây | 1.976 MHz |
| Rảnh lại | −185 (−265 đến −147) | 4,125 | 0,25 giây | 936 MHz |

- Dòng âm khi chạy pin, dương khi sạc. Công suất lúc rảnh khoảng 0,46 W, lúc chạy nặng khoảng 3,3 W.
- Chu kỳ cập nhật của dòng không chậm đi khi CPU chạy nặng.
- Điện áp chỉ cập nhật 30 giây một lần (đổi ở giây 26,8 và 56,8 của mỗi pha) và tụt khoảng 150 mV (3,5%) khi chạy nặng. Mục 3 ghi cách xử lý.
- Sau khi chạy nặng, dòng lúc rảnh cao hơn trước khoảng 70% (−185 so với −110 mA), nên đặc tả thêm pha nền sau.
- Ngoài lề: vòng lặp bận trong adb shell được chạy ở 1,98 GHz dù máy chạy pin, khác Lần 3 (llama-bench qua adb shell bị giữ ở 0,94–1,46 GHz). Lần này pin 100% và tải là vòng lặp đơn giản, nên chưa rõ nguyên nhân; không ảnh hưởng đặc tả vì số liệu chính đo trong app.

Sau khi đo, máy vẫn được điều khiển qua adb Wi-Fi (192.168.2.61:5555).

## 11. Chạy thử app (07/12/2026)

APK SHA256 `adf9e612…043a8` (bản trước khi sửa lỗi NaN ở mục 12; nay `bench/models-sha256.txt` ghi bản mới). Chạy `REPS=1 BASELINE_S=10 bash bench/app_rq.sh thu-app-20261207b rq2 pin 1 qwen2.5-1.5b-instruct-q4_0.gguf` qua adb Wi-Fi, máy chạy pin (100%), nguội (34 °C). Trọn một lần mở app mất 105 giây. Kết quả trong `bench/results/app-thu-app-20261207*` (lần `…07` là lần đầu với nền 20 giây; lần `…07b` sau khi sửa lỗi headroom).

| Lượt | Prompt | Chờ chữ đầu (s) | Đọc prompt (token/s) | Sinh (token/s) | RAM đỉnh (MB): tổng / ẩn danh / tệp |
| --- | --- | --- | --- | --- | --- |
| Khởi động | 128 | 5,1 | 25,0 | 7,77 | 1.945 / 876 / 1.068 |
| 1 | 128 | 5,5 | 23,2 | 7,56 | 1.945 / 876 / 1.069 |
| 1 | 512 | 23,0 | 22,3 | 6,69 | 1.996 / 927 / 1.069 |

Tốc độ lấy từ lần `…07b`; lần `…07` ra gần như cùng số (sinh 7,82 / 7,55 / 6,70 token/s). Số về bộ lấy mẫu và công suất bên dưới lấy từ lần `…07`.

- Khớp đo thử Lần 5 (đọc 23,1, sinh 7,88 token/s): đọc prompt 128 gần như bằng; sinh chậm hơn 4,0–4,2%, trong ngưỡng 5% của mục 8. Lần 5 sinh từ context trống, nay sinh sau 128 token prompt nên chậm hơn một chút là hợp lý. Prompt 512 sinh chậm hơn nữa (6,7 token/s) vì KV cache dài hơn.
- Lặp lại được: lượt khởi động và lượt 1 cùng prompt 128 ra cùng mã băm token.
- Bộ lấy mẫu: 1.175 mẫu, khoảng cách trung vị 100,0 ms, lớn nhất 228 ms. Công suất trung vị: nền 0,48 W, đọc prompt 3,6 W, sinh 3,6 W, nền sau 0,53 W. Năng lượng thô lượt prompt 128 khoảng 81–85 J, prompt 512 khoảng 145 J. Dòng điện trong app đổi giá trị trung bình mỗi 0,42 giây.
- RAM: phần ẩn danh khoảng 880 MB với Q4_0 lớn hơn nhiều so với KV cache (khoảng 60 MB ở n_ctx 2048). `system_info` báo `REPACK = 1`: llama.cpp chép lại trọng số Q4_0 sang dạng xếp xen kẽ cho NEON, nên trọng số nằm hai lần (ánh xạ tệp + bản chép). Đây có thể là một lý do Q4_0 đọc prompt nhanh; khi phân tích RAM cần báo cả hai phần. Chưa kiểm chứng.
- Đã sửa sau lần đầu: script không nhận dòng DONE (bộ lọc logcat ghi tag hai lần), `headroom_dau` trống.
- Các phép kiểm còn lại làm ở bước 10 (mục 12).

## 12. Kiểm tra app, bước 10 (07/12/2026)

APK SHA256 `0eb4adf4…c45d9` (sau đó thêm chế độ `rq2nghi`, bản mới `3fd32e89…dedd7` ghi trong `bench/models-sha256.txt`). Máy chạy pin (88% xuống 73%), adb Wi-Fi, chờ nguội trước mỗi lần mở app. Kết quả trong `bench/results/app-kiem-*-20261207`.

| Kiểm tra (mục 8) | Kết quả |
| --- | --- |
| Dừng rồi chạy tiếp | **Đạt.** `am force-stop` sau lượt 2; script báo `APP_DA_TAT`; chạy lại đúng lệnh thì app xoá 2 dòng dở, đo lại trọn lần mở app, ra đúng 5 lượt, không trùng (`app-kiem-dung2`). |
| Công suất nền | **Đạt.** Chế độ `nen` 5 phút: 0,51 W, độ lệch chuẩn của 30 trung bình 10 giây 9,0% (< 10%) (`app-kiem-nen`). |
| Dấu, đơn vị, chu kỳ dòng điện | **Đạt.** Dòng âm ở cả 3.001 mẫu khi chạy pin (trung vị −121 mA); đổi giá trị mỗi 0,30 giây trong app. |
| Bộ lấy mẫu không làm chậm | **Đạt.** 1,5B Q4_0, prompt 128, 1 khởi động + 5 lượt, thứ tự tắt → bật → bật → tắt (`app-kiem-mau3-*`): sinh trung bình tắt 7,35, bật 7,31 token/s, chậm hơn 0,6% (< 2%). |
| Tốc độ khớp Lần 5 | **Đạt một phần** (bảng dưới). Đọc prompt đạt ở cả 4. Sinh ở lượt khởi động (máy nguội) đạt ở cả 4; trung bình 5 lượt chỉ Q8_0 đạt. |
| Đọc được từ app | **Đạt.** `xung_a73_*`, `rss_*`, `memavail_*` có số khi bật bộ lấy mẫu; `meta.json` ghi nguồn. |

Tốc độ so với Lần 5 (prompt 128, sinh 128; Lần 5 sinh 64 từ context trống), token/s:

| Cấu hình | Đọc Lần 5 | Đọc khởi động / TB 5 lượt | Sinh Lần 5 | Sinh khởi động | Sinh TB 5 lượt | Xung A73 TB (MHz), lượt đầu → cuối | RAM đỉnh (MB): tổng / ẩn danh |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0,5B Q4_K_M | 30,2 | 32,5 / 29,3 | 17,3 | 16,49 (−4,7%) | 15,73 (−9,1%) | 1.961 → 1.846 | 629 / 248 |
| 1,5B Q4_0 | 23,1 | 24,8 / 22,3 | 7,88 | 7,71 (−2,2%) | 7,33 (−7,0%) | 1.962 → 1.823 | ≈1.950 / 876 |
| 1,5B Q4_K_M | 10,5 | 11,0 / 10,2 | 6,71 | 6,48 (−3,5%) | 6,25 (−6,9%) | 1.852 → 1.749 | 1.265 / 149 |
| 1,5B Q8_0 | 17,3 | 18,4 / 16,6 | 5,25 | 5,16 (−1,8%) | 5,01 (−4,6%) | 2.034 → 1.923 | 3.286 / 1.676 |

1,5B Q4_0 lấy trung bình 4 lần mở app của phép kiểm bộ lấy mẫu; xung chỉ từ 2 lần bật.

- **Máy giảm xung vì nhiệt ngay trong một lần mở app.** Mọi cấu hình, kể cả khi tắt bộ lấy mẫu, sinh chậm dần đều qua 6 lượt (khoảng 6% với 1,5B Q4_0). Mức nhiệt lên 2 (moderate) sau 1–2 lượt (khoảng 1 phút), Q8_0 lên 3; xung A73 trung bình tụt 100–150 MHz. App không tự làm chậm: lượt đầu khớp Lần 5, bộ lấy mẫu tốn 0,6%. Phần còn lại của độ lệch là do nay sinh 128 token sau 128 token prompt (0,5B bị nhiều nhất vì attention chiếm tỉ lệ lớn hơn).
- **Đã chốt (07/12/2026):** coi giảm tốc do nhiệt là hiện tượng thật, không phải lỗi app, và báo RQ2 thành 2 bảng: A dùng liên tục (`rq2`), B nghỉ cho nguội trước mỗi lượt (`rq2nghi`), mục 5.
- **RAM:** Q4_0 và Q8_0 có phần ẩn danh gần bằng dung lượng tệp, Q4_K_M thì không (149 MB, cỡ KV cache và bộ đệm). Điều này củng cố giả thuyết REPACK ở mục 11 (llama.cpp chép lại trọng số Q4_0, Q8_0 sang dạng xếp xen kẽ).
- **3B Q4_0 chạy được** (`app-kiem-3b`, 1 lượt mỗi độ dài prompt): nạp 7,6 giây; RAM đỉnh 3.626 MB (1.686 ẩn danh + 1.939 tệp), RAM trống thấp nhất 2.393 MB, không có `onTrimMemory`. Prompt 128: chờ chữ đầu 12,2 s, đọc 10,5, sinh 3,87 token/s; prompt 512: chờ 50,4 s, sinh 3,44 token/s.
- **Đã sửa:** khi `sample_ms=0`, app ghi NaN vào `meta.json` (JSONException), dừng ngay sau pha nền. Nay ghi `null`. Hai lần chạy `app-kiem-mau-tat-*` (không số `3`) hỏng vì lỗi này; hai lần `app-kiem-mau-bat-*` chạy với APK cũ, giữ để tham khảo.
