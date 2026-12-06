# Mô hình ngôn ngữ nhỏ tiếng Việt trên điện thoại Android cấu hình thấp

Kho mã nguồn và dữ liệu đo của khoá luận tốt nghiệp:

> **Đánh giá mô hình ngôn ngữ nhỏ đã lượng tử hoá chạy trên điện thoại Android cấu hình thấp với tác vụ tiếng Việt** (tên tạm)

| Mục | Nội dung |
| --- | --- |
| Sinh viên | Trần Ngọc Quân |
| Giảng viên hướng dẫn | Đàm Minh Tùng, Trần Thế Vũ, Lê Đình Dũng |
| Thời gian | 12/2026 – 5/2027 |
| Đề cương | [`de-cuong-khoa-luan.md`](de-cuong-khoa-luan.md) |

Đề tài tìm xem mô hình ngôn ngữ nhỏ nào, ở mức nén nào, chạy được trợ lý tiếng Việt offline trên điện thoại Android cấu hình thấp mà vẫn giữ được chất lượng, đủ nhanh và không quá tốn pin. Kho này chứa các script đo tốc độ trên điện thoại, script chấm chất lượng tiếng Việt trên tập VMLU, và toàn bộ kết quả thô của các lần đo.

## Mục lục

- [Trạng thái](#trạng-thái)
- [Cấu trúc kho](#cấu-trúc-kho)
- [Thiết bị và phần mềm](#thiết-bị-và-phần-mềm)
- [Kết quả đo thử ban đầu](#kết-quả-đo-thử-ban-đầu)
- [Chạy lại các phép đo](#chạy-lại-các-phép-đo)
- [Thư mục kết quả](#thư-mục-kết-quả)
- [Dữ liệu và giấy phép](#dữ-liệu-và-giấy-phép)
- [Giới hạn của số liệu hiện có](#giới-hạn-của-số-liệu-hiện-có)

## Trạng thái

- [x] Khảo sát tài liệu, tóm tắt các hướng nghiên cứu, xác định khoảng trống và câu hỏi nghiên cứu (RQ1–RQ3).
- [x] Chuẩn bị máy thử nghiệm Samsung Galaxy A51; build llama.cpp cho CPU ARMv8.0.
- [x] Đo thử tốc độ 5 tệp GGUF qua `adb shell` (`llama-bench`) và trong app ở tiền cảnh (`llama.android`).
- [x] Kiểm chứng ảnh hưởng của trạng thái sạc và tiền cảnh/nền lên xung CPU.
- [x] Viết script chấm Vi-MQA (VMLU); chạy thử trên 50 câu tập valid; chọn cách lấy đáp án.
- [x] Viết đề cương; cập nhật kết quả chất lượng sơ bộ ngày 06/12/2026.
- [x] Chấm Vi-MQA trên dev + valid (1.047 câu) cho 13 tệp GGUF của Qwen2.5 (FP16 và Q2_K–Q8_0), so từng câu với FP16.
- [x] Chấm đọc hiểu VIMQA (test 1.003 câu) cho 13 tệp GGUF trên GPU, thay cho Vi-SQuAD; kiểm tra câu có/không bằng AUC.
- [x] Kiểm tra câu trả lời trên A51 so với máy tính (50 câu Vi-MQA, 5 tệp GGUF).
- [x] Vẽ hình kết quả chất lượng (`bench/thesis_figures.py`).
- [ ] Nộp tập test Vi-MQA lên vmlu.ai khi trang dùng lại được (tệp nộp của 1,5B Q4_0 đã có).
- [ ] Xây dựng app benchmark Android riêng (Kotlin + llama.cpp JNI) sau khi giảng viên góp ý đề cương.
- [ ] Đo năng lượng, nhiệt độ và ảnh hưởng của việc chạy liên tục.

## Cấu trúc kho

```text
llm_android/
├── README.md
├── de-cuong-khoa-luan.md          # Đề cương khoá luận (bản Markdown)
├── khao-sat-tai-lieu.md           # Kế hoạch khảo sát tài liệu
├── Tóm tắt dự án khoá luận LLM trên Android.docx
└── bench/
    ├── device.sh                  # Chuẩn bị / khôi phục / kiểm tra máy trước và sau khi đo
    ├── run_bench.sh               # Đo llama-bench qua adb shell cho nhiều mô hình
    ├── cpufreq_run.sh             # Đo một mô hình và ghi xung CPU mỗi 0,5 giây
    ├── cpufreq_summary.py         # Tóm tắt kết quả của cpufreq_run.sh
    ├── cpu_diag.sh                # Chẩn đoán: nhân nào chạy, nhân nào bị tắt, xung bao nhiêu
    ├── app_bench.sh               # Đo trong app llama.android ở tiền cảnh (một mô hình)
    ├── app_bench_all.sh           # Đo trong app cho cả 5 mô hình, gom vào một CSV
    ├── vmlu_mqa.py                # Chấm Vi-MQA (VMLU) bằng llama-server trên máy tính
    ├── vmlu_mqa_all.ps1           # Chấm Vi-MQA lần lượt nhiều tệp GGUF, chạy tiếp được
    ├── vmlu_compare.py            # So từng câu với FP16: bootstrap ghép cặp, McNemar, Holm
    ├── vimqa_eval.py              # Chấm đọc hiểu VIMQA (EM/F1), CPU hoặc GPU, chạy tiếp được
    ├── vimqa_all.ps1              # Chấm VIMQA lần lượt 13 tệp GGUF
    ├── vimqa_yesno_probe.py       # AUC câu có/không từ xác suất token đầu
    ├── a51_vmlu_subset.sh         # Chạy 50 câu Vi-MQA ngay trên A51
    ├── a51_compare.py             # So câu trả lời A51 với máy tính
    ├── thesis_figures.py          # Vẽ hình cho đề cương (matplotlib; PNG và SVG trong results/figures)
    ├── quality_figures.py         # Bản vẽ hình cũ, chỉ dùng thư viện chuẩn (SVG)
    ├── models-sha256.txt          # SHA256 của mô hình, công cụ và dữ liệu đã dùng
    ├── android/
    │   ├── BUILD.md               # Cách build llama-bench và app llama.android
    │   └── llama-android.patch    # Bản sửa app mẫu llama.android để đo tự động
    ├── vmlu/
    │   └── valid-subset-50-seed2026.txt   # 50 câu valid dùng chạy thử (cố định bằng seed)
    └── results/                   # Kết quả thô của mọi lần đo (xem mục Thư mục kết quả)
```

## Thiết bị và phần mềm

**Máy thử nghiệm:** Samsung Galaxy A51 (SM-A515F, 2019), Exynos 9611, 4 nhân Cortex-A73 + 4 nhân Cortex-A53, RAM 6 GB (trống khoảng 3 GB khi đo), Android 13 / One UI 5.1, build `TP1A.220624.014.A515FXXU8HWI1`. CPU là ARMv8.0, không có lệnh dot product (`sdot/udot`), nên llama.cpp phải build bản cơ bản `armv8-a`. Máy báo dòng điện theo mA thay vì µA.

**Phần mềm:**

| Thành phần | Phiên bản |
| --- | --- |
| llama.cpp | commit `a105b19` (05/12/2026); bản Windows build sẵn `b13004` cùng commit |
| Android NDK | r29 (`29.0.14206865`) |
| App đo trong tiền cảnh | `examples/llama.android` của llama.cpp, áp [`bench/android/llama-android.patch`](bench/android/llama-android.patch) |
| Mô hình | Qwen2.5-Instruct GGUF chính thức: 0,5B Q4_K_M; 1,5B Q4_0, Q4_K_M, Q8_0; 3B Q4_K_M |

Cách build chi tiết: [`bench/android/BUILD.md`](bench/android/BUILD.md). Mã băm để kiểm tra đúng tệp: [`bench/models-sha256.txt`](bench/models-sha256.txt).

## Kết quả đo thử ban đầu

Đây là số liệu đo thử khả thi, chưa phải kết quả chính thức của khoá luận.

### Tốc độ trong app ở tiền cảnh (Lần 5, số liệu chính)

App ở tiền cảnh, màn hình bật, máy chạy pin (không cắm sạc), 4 luồng, prompt 128 token, sinh 64 token, lặp 5 lần, thứ tự mô hình ngẫu nhiên, chờ chip nguội về 33–37 °C trước mỗi mô hình. Nguồn: [`bench/results/app-all-pin-20261205-211542.csv`](bench/results/app-all-pin-20261205-211542.csv).

| Mô hình | Đọc prompt (token/s) | Sinh token (token/s) |
| --- | ---: | ---: |
| Qwen2.5-0.5B Q4_K_M | 30,2 ± 1,2 | 17,3 ± 0,4 |
| Qwen2.5-1.5B Q4_0 | 23,1 ± 0,8 | 7,9 ± 0,1 |
| Qwen2.5-1.5B Q4_K_M | 10,5 ± 0,3 | 6,7 ± 0,1 |
| Qwen2.5-1.5B Q8_0 | 17,3 ± 0,3 | 5,3 ± 0,1 |
| Qwen2.5-3B Q4_K_M | 5,0 ± 0,1 | 3,5 ± 0,0 |

### Các phát hiện về điều kiện đo

- Khi chạy `llama-bench` qua `adb shell` và máy dùng pin, xung các nhân A73 bị giữ ở 936 MHz – 1,46 GHz, nên tốc độ sinh chỉ khoảng một nửa so với lúc cắm sạc (4,3–4,4 so với 8,4–8,9 token/s với 1,5B Q4_0). Xem `bench/results/cpufreq-*`.
- Khi chạy trong app ở tiền cảnh, máy dùng pin vẫn đạt 7,9–8,3 token/s, ngang lúc cắm sạc. Vì vậy số liệu chính được đo trong app ở tiền cảnh, và mọi số đo đều ghi rõ trạng thái sạc.
- Q4_0 đọc prompt nhanh gấp khoảng 2,2 lần Q4_K_M ở cùng cỡ 1,5B trên CPU này, nên Q4_0 là cấu hình chính cần so chất lượng với Q4_K_M.

### Chất lượng tiếng Việt (chạy thử)

Vi-MQA (VMLU v1.5), 0-shot, không CoT, prompt theo Bảng 10 của bài báo VMLU (ACL 2025), chạy trên máy tính bằng `llama-server`:

| Mô hình | Tập | Số câu | Đúng | Ghi chú |
| --- | --- | ---: | ---: | --- |
| Qwen2.5-1.5B Q4_0 | valid | 50 | 25 (50%) | Chỉ để kiểm tra quy trình, sai số khoảng ±14 điểm |

Tập test (9.833 câu) không công bố đáp án, nên kết quả chính thức sẽ được nộp lên vmlu.ai. Phần so sánh 3 cách lấy đáp án nằm trong `bench/results/vmlu-mqa-thu-cach-lay-dap-an-20261205/`.

## Chạy lại các phép đo

### Yêu cầu

- Máy tính Windows (Git Bash) hoặc Linux; Python 3 cho `vmlu_mqa.py` và `cpufreq_summary.py`.
- Android SDK Platform Tools, có `adb` trong `PATH`.
- Điện thoại đã bật Developer Options và USB debugging.
- `llama-bench` và mô hình đã đẩy lên máy theo cấu trúc:

```text
/data/local/tmp/llama/
├── bin/        # llama-bench và các thư viện .so
└── models/     # các tệp .gguf
```

### Kết nối adb qua Wi-Fi

Nên đo khi đã rút cáp để máy không sạc:

```bash
adb tcpip 5555
adb connect <ip-điện-thoại>:5555
export ANDROID_SERIAL=<ip-điện-thoại>:5555
```

### Chuẩn bị và khôi phục máy

```bash
bash bench/device.sh prepare     # lưu cài đặt, dừng app nền, tắt mạng di động, độ sáng thấp, giữ màn hình sáng
bash bench/device.sh status      # RAM trống, pin, nhiệt độ, trạng thái nhiệt
bash bench/device.sh restore     # trả lại cài đặt đã lưu
```

Script chỉ dùng thao tác đảo ngược được, không cần root, không gỡ hay vô hiệu hoá gói hệ thống. Các script đo bên dưới tự gọi `prepare` trước khi đo và `restore` khi kết thúc, kể cả khi bị lỗi.

### Đo tốc độ qua adb shell

```bash
bash bench/run_bench.sh
```

Xáo ngẫu nhiên thứ tự mô hình, chờ máy nguội (Thermal Status 0 và chip ≤ 40 °C, tối đa 20 phút) trước mỗi mô hình, đo 4 và 8 luồng, dừng nếu pin dưới 30%.

| Tham số | Mặc định | Ý nghĩa |
| --- | ---: | --- |
| `THREADS` | `4,8` | Số luồng CPU |
| `N_PROMPT` | `128` | Số token prompt |
| `N_GEN` | `64` | Số token sinh |
| `REPS` | `5` | Số lần lặp |
| `DELAY` | `30` giây | Nghỉ giữa hai lần đo |
| `COOL_C` | `40` °C | Ngưỡng nhiệt trước mỗi mô hình |
| `COOL_MAX` | `1200` giây | Thời gian chờ nguội tối đa |
| `MIN_BATT` | `30`% | Ngưỡng pin dừng đo |

### Đo xung CPU theo trạng thái sạc

```bash
bash bench/cpufreq_run.sh pin    # máy chạy pin
bash bench/cpufreq_run.sh sac    # máy cắm sạc
python bench/cpufreq_summary.py bench/results/cpufreq-pin-* bench/results/cpufreq-sac-*
bash bench/cpu_diag.sh pin       # chẩn đoán nhân đang chạy và xung
```

### Đo trong app ở tiền cảnh

Cần cài app `llama.android` đã sửa và chép mô hình vào thư mục của app (xem [`BUILD.md`](bench/android/BUILD.md)). Màn hình phải bật và không bị khoá.

```bash
NR=5 bash bench/app_bench.sh pin qwen2.5-1.5b-instruct-q4_0.gguf   # một mô hình
NR=5 bash bench/app_bench_all.sh pin                                # cả 5 mô hình, thứ tự ngẫu nhiên
```

### Chấm Vi-MQA (VMLU)

Chạy trên máy tính, cần `llama-server` (bản `b13004`) và dữ liệu Vi-MQA v1.5 tải từ vmlu.ai.

```bash
# Chạy thử 50 câu valid (có đáp án)
python -I bench/vmlu_mqa.py --data <thư mục dữ liệu>/valid.jsonl --model <thư mục mô hình>/qwen2.5-1.5b-instruct-q4_0.gguf --n 50

# Tập test đầy đủ: sinh submission.csv để nộp lên vmlu.ai
python -I bench/vmlu_mqa.py --data <thư mục dữ liệu>/test.jsonl --model <tệp.gguf> --n 0

# Chạy tiếp khi bị ngắt
python -I bench/vmlu_mqa.py --data <...>/test.jsonl --model <tệp.gguf> --n 0 --resume bench/results/<thư mục kết quả>
```

Mặc định: chat template của tệp GGUF, nhiệt độ 0, tối đa 16 token, `--answer-mode format` (grammar ép khuôn "Đáp án đúng là: X"). Lý do chọn cách này ghi ở đầu `vmlu_mqa.py`.

## Thư mục kết quả

| Mẫu tên trong `bench/results/` | Sinh bởi | Nội dung |
| --- | --- | --- |
| `bench-<thời gian>.csv`, `.log` | `run_bench.sh` | CSV của `llama-bench`; log trạng thái máy trước/sau mỗi mô hình |
| `prepare-<thời gian>.log` | `device.sh` | Cài đặt máy lúc chuẩn bị |
| `cpufreq-<nhãn>-<thời gian>/` | `cpufreq_run.sh` | CSV, mẫu xung CPU, `time_in_state` trước/sau |
| `diag-<nhãn>-<thời gian>.txt` | `cpu_diag.sh` | Thời gian bận từng nhân, nhân được phép chạy, xung trung bình |
| `app-<nhãn>-<thời gian>/` | `app_bench.sh` | Log, logcat, vòng đời app, mẫu xung CPU |
| `app-all-<nhãn>-<thời gian>.csv` | `app_bench_all.sh` | Bảng tổng hợp tốc độ của 5 mô hình |
| `vmlu-mqa-<…>/` | `vmlu_mqa.py` | `answers.jsonl`, `summary.json`, `submission.csv` (tập test); `llama-server.log` chỉ giữ trên máy (đã gitignore) |
| `vmlu-mqa-summary.csv` | `vmlu_mqa.py` | Một dòng tổng hợp cho mỗi lượt chấm |

Thời gian trong tên thư mục là giờ máy tính lúc bắt đầu chạy (`YYYYMMDD-HHMMSS`, giờ Việt Nam).

## Dữ liệu và giấy phép

- **Mô hình:** không đưa vào kho vì dung lượng lớn; tải từ repo chính thức của Qwen trên Hugging Face và kiểm tra bằng `bench/models-sha256.txt`.
- **VMLU:** dữ liệu tải từ vmlu.ai (cần đăng nhập). Điều khoản dữ liệu chưa ghi rõ, nên kho này chỉ dùng dữ liệu để chấm điểm, không phân phối lại, và trích dẫn bài báo VMLU (ACL 2025). Kết quả lưu trong kho chỉ có mã câu, đáp án và câu trả lời của mô hình, không có nội dung câu hỏi.
- **llama.cpp:** giấy phép MIT. `bench/android/llama-android.patch` là bản sửa trên mã nguồn llama.cpp, theo cùng giấy phép.

## Giới hạn của số liệu hiện có

- Mới đo trên một máy (Galaxy A51); kết quả phụ thuộc mạnh vào nhiệt độ, mức pin, trạng thái sạc và việc app ở tiền cảnh hay nền.
- Trên điện thoại, suy luận chỉ chạy trên CPU bằng llama.cpp; chưa thử GPU hay NPU. Trên máy tính, VIMQA chạy GPU còn Vi-MQA chạy CPU; mỗi bộ chỉ so các mô hình chạy cùng phần cứng.
- Đo năng lượng và nhiệt khi chạy liên tục chưa làm.
- Chất lượng mới đo cho Qwen2.5. Vi-MQA chấm trên dev + valid (1.047 câu), chưa phải tập test của bài VMLU; với khoảng 1.000 câu, chênh lệch dưới khoảng 2 điểm không phát hiện được. Câu có/không của VIMQA phụ thuộc cách dặn mô hình, nên số chính là F1 câu cụm từ.
- Không khoá được xung CPU hay tắt giảm xung do nhiệt vì máy không root; điều kiện đo được kiểm soát bằng cách chờ nguội, rút sạc và giữ app ở tiền cảnh.
