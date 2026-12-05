# Các bước bắt đầu khảo sát tài liệu

Dec 5, 2026 · @AkioCkist

Bắt đầu bằng khảo sát tài liệu, chưa cần code. Thứ tự theo ý giáo viên: người ta đang làm gì → còn thiếu gì → giải quyết gì, bằng cách nào → đánh giá ra sao. Đề tài đã phác thảo trước đó nên xem là giả thuyết, có thể đổi sau khảo sát.

## Bước 1: Tìm bài (2–3 ngày)

Tìm trên Google Scholar và arXiv, ưu tiên bài từ 2024 trở lại:

- `on-device LLM Android measurement`
- `LLM quantization mobile devices`
- `small language models smartphone energy latency`
- `Vietnamese small language model benchmark`

Gom khoảng 30 bài, đọc lướt phần tóm tắt và kết luận, giữ lại 12–15 bài sát nhất.

## Bước 2: Đọc và ghi vào bảng (1–2 tuần)

Cột Hạn chế quan trọng nhất, vì mục tiêu đề tài sẽ rút ra từ đó.

| Bài | Vấn đề | Phương pháp | Thiết bị, mô hình | Cách đánh giá | Hạn chế |
| --- | --- | --- | --- | --- | --- |
|  |  |  |  |  |  |
|  |  |  |  |  |  |
|  |  |  |  |  |  |

## Bước 3: Nhóm thành các hướng

Đây là khung ban đầu, cần chỉnh lại sau khi đọc. Mỗi hướng viết một đoạn: họ làm thế nào, đạt được gì, còn thiếu gì.

1. **Đo đạc:** mô hình chạy nhanh, tốn pin, nóng ra sao
2. **Nén mô hình:** quantization, pruning, distillation
3. **Tối ưu thực thi:** llama.cpp, MLC, tận dụng CPU/GPU/NPU
4. **Mô hình nhỏ cho ngôn ngữ hoặc tác vụ cụ thể:** ví dụ tiếng Việt

## Bước 4: Chốt mục tiêu theo mẫu

- **Vấn đề:** Chưa rõ \[điều gì\] trong \[bối cảnh nào\].
- **Mục tiêu:** Xác định hoặc cải thiện \[điều gì\].
- **Phương pháp:** \[đo thực nghiệm / so sánh / đề xuất kỹ thuật\].

Ví dụ nháp, chưa được kiểm chứng là khoảng trống thật: *Chưa rõ mô hình nhỏ nào phù hợp cho tóm tắt tiếng Việt trên Android tầm trung. Đề tài so sánh vài mô hình ở các mức nén bằng thực nghiệm trên máy thật.*

## Việc làm hôm nay

- [ ] Tạo bảng ghi chép ở bước 2
- [ ] Đọc [bài đo năng lượng trên Galaxy S25 Ultra](https://arxiv.org/pdf/2603.26603), xem kỹ mục Limitations và Future Work
- [ ] Điền dòng đầu tiên vào bảng
