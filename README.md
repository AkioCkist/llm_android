# Đo hiệu năng LLM trên Android

Kho lưu trữ hỗ trợ khảo sát và đánh giá mô hình ngôn ngữ nhỏ (LLM) chạy trên thiết bị Android, phục vụ khoá luận tốt nghiệp về LLM trên Android.

Mục tiêu nghiên cứu là so sánh sự đánh đổi giữa chất lượng tiếng Việt, tốc độ, bộ nhớ, năng lượng và nhiệt độ của các mô hình GGUF ở nhiều mức nén trên điện thoại Android phổ thông. Hiện tại, kho lưu trữ có pipeline benchmark qua `adb` và tài liệu nghiên cứu; ứng dụng Android bằng Kotlin chưa được triển khai trong trạng thái này.

## Trạng thái dự án

- [x] Khảo sát tài liệu và ghi lại các hướng nghiên cứu.
- [x] Ghi nháp vấn đề, mục tiêu và câu hỏi nghiên cứu.
- [x] Chuẩn bị thiết bị Samsung Galaxy A51 để đo.
- [x] Chạy benchmark llama.cpp trên thiết bị qua `adb`.
- [ ] Xây dựng ứng dụng Android bằng Kotlin và llama.cpp JNI.
- [ ] Đo chất lượng với tập câu hỏi tiếng Việt.
- [ ] Phân tích năng lượng, nhiệt độ và ảnh hưởng của việc chạy liên tục.

## Cấu trúc thư mục

```text
llm_android/
├── bench/
│   ├── device.sh       # Chuẩn bị, kiểm tra và khôi phục thiết bị Android
│   ├── run_bench.sh    # Chạy benchmark llama-bench trên thiết bị
│   └── results/        # Log, CSV kết quả và bản lưu cài đặt thiết bị
├── khao-sat-tai-lieu.md
├── Tóm tắt dự án khoá luận LLM trên Android.docx
└── README.md
```

## Thiết bị thử nghiệm ban đầu

Kết quả hiện có được ghi trên Samsung Galaxy A51:

- Android build: `TP1A.220624.014.A515FXXU8HWI1`
- Mô hình benchmark: CPU, llama.cpp
- Context prompt: 128 token
- Token sinh: 64 token
- Số lần lặp: 5 lần cho mỗi cấu hình
- Số luồng: 4 và 8

Các kết quả có thể phụ thuộc mạnh vào nhiệt độ, mức pin, tình trạng sạc và cấu hình thiết bị.

## Yêu cầu

- Máy tính Windows hoặc Linux với Git Bash hoặc Bash tương thích.
- Android SDK Platform Tools, có `adb` trong `PATH`.
- Thiết bị Android đã bật Developer Options và USB debugging.
- Cấu trúc llama.cpp trên thiết bị:

```text
/data/local/tmp/llama/
├── bin/
│   └── llama-bench
└── models/
    ├── qwen2.5-0.5b-instruct-q4_k_m.gguf
    ├── qwen2.5-1.5b-instruct-q4_0.gguf
    ├── qwen2.5-1.5b-instruct-q4_k_m.gguf
    ├── qwen2.5-1.5b-instruct-q8_0.gguf
    └── qwen2.5-3b-instruct-q4_k_m.gguf
```

Khuyến nghị kết nối qua adb Wi-Fi và rút cáp sạc để tránh ảnh hưởng của trạng thái sạc và nhiệt.

## Thiết lập adb

Trên máy tính:

```bash
adb devices
adb tcpip 5555
adb connect <dia-chi-ip-dien-thoai>:5555
```

Kiểm tra kết nối:

```bash
ANDROID_SERIAL=<dia-chi-ip-dien-thoai>:5555 adb devices
```

Thay `<dia-chi-ip-dien-thoai>` bằng địa chỉ IP LAN của thiết bị Android.

## Chuẩn bị thiết bị

Từ thư mục gốc của kho lưu trữ:

```bash
bash bench/device.sh prepare
bash bench/device.sh status
```

Lệnh `prepare`:

- Lưu các cài đặt có thể khôi phục.
- Dừng ứng dụng bên thứ ba.
- Tắt dữ liệu di động nhưng giữ Wi-Fi cho adb.
- Giảm độ sáng màn hình.
- Tăng thời gian tắt màn hình.
- Đưa thiết bị về màn hình chính.
- Không xóa ứng dụng, không tắt gói hệ thống hoặc yêu cầu root.

Khi kết thúc, khôi phục thiết bị bằng:

```bash
bash bench/device.sh restore
```

Bản lưu cài đặt nằm trong `bench/results/device-settings-saved.txt` và sẽ được xóa sau khi khôi phục thành công.

## Chạy benchmark

Chạy toàn bộ danh sách mô hình với adb Wi-Fi:

```bash
ANDROID_SERIAL=<dia-chi-ip-dien-thoai>:5555 bash bench/run_bench.sh
```

Script sẽ:

1. Chuẩn bị thiết bị và lưu cài đặt gốc.
2. Xáo ngẫu nhiên thứ tự mô hình.
3. Chờ thiết bị nguội trước khi chạy từng mô hình.
4. Chạy llama.cpp với 4 và 8 luồng.
5. Ghi kết quả CSV và log.
6. Khôi phục cài đặt thiết bị bằng trap, ngay cả khi script gặp lỗi.

Trước khi kiểm tra pin, script dừng nếu mức pin dưới 30%. Trước mỗi mô hình, script chờ nhiệt chip đạt tối đa 40 °C và `Thermal Status: 0`, tối đa 20 phút.

Các tham số đo mặc định nằm trong `bench/run_bench.sh`:

| Tham số | Giá trị mặc định | Ý nghĩa |
| --- | ---: | --- |
| `THREADS` | `4,8` | Số luồng CPU |
| `N_PROMPT` | `128` | Số token prompt |
| `N_GEN` | `64` | Số token sinh |
| `REPS` | `5` | Số lần lặp |
| `DELAY` | `30 giây` | Nghỉ giữa hai lần đo |
| `COOL_C` | `40 °C` | Ngưỡng nhiệt trước mỗi mô hình |
| `COOL_MAX` | `1200 giây` | Thời gian chờ nguội tối đa |
| `MIN_BATT` | `30%` | Ngưỡng pin dừng benchmark |

## Kết quả

Mỗi lần chạy tạo hai tệp trong `bench/results/`:

```text
bench-YYYYMMDD-HHMMSS.csv
bench-YYYYMMDD-HHMMSS.log
```

CSV chứa các cột do `llama-bench -o csv` cung cấp, chủ yếu gồm:

- Tên và kích thước mô hình.
- Số tham số.
- Số luồng CPU.
- Số token prompt và token sinh.
- Thời gian thực thi trung bình.
- Độ lệch chuẩn.
- Tốc độ trung bình theo token/giây.

Log ghi trạng thái thiết bị trước/sau mỗi mô hình: pin, nhiệt pin, trạng thái sạc, thermal status, nhiệt chip và RAM khả dụng.

## Dùng kết quả thận trọng

- Kết quả hiện tại chủ yếu phản ánh suy luận CPU bằng llama.cpp.
- Một lần đo không đại diện cho hiệu năng trung bình dài hạn.
- Nhiệt độ có thể làm giảm tốc độ và thay đổi tiêu thụ pin.
- Cần lặp lại ở nhiệt độ, mức pin và thứ tự mô hình khác nhau.
- Phiên bản llama.cpp và thiết bị nên được ghi rõ trong báo cáo.
- Cài đặt adb được khôi phục sau benchmark, nhưng script không thay đổi phần mềm hệ thống hay gỡ bỏ ứng dụng.

## Tài liệu nghiên cứu

- [Các bước bắt đầu khảo sát tài liệu](khao-sat-tai-lieu.md)
- [Tóm tắt dự án khoá luận](<Tóm tắt dự án khoá luận LLM trên Android.docx>)

Khoảng trống ban đầu cần kiểm chứng: các nghiên cứu đo LLM trên điện thoại chủ yếu tập trung máy cao cấp hoặc tác vụ tiếng Anh, trong khi benchmark tiếng Việt hiện có chưa được ghép trực tiếp với đo đạc trên điện thoại.
