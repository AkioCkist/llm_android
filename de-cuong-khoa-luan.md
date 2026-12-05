# Đề cương khoá luận: Mô hình ngôn ngữ nhỏ tiếng Việt trên điện thoại Android cấu hình thấp

05/12/2026 · Trần Ngọc Quân

Đề tài đo xem mô hình ngôn ngữ nhỏ nào, ở mức nén nào, chạy được trợ lý tiếng Việt offline trên điện thoại Android cấu hình thấp mà vẫn giữ được chất lượng, đủ nhanh và không quá tốn pin. Đo thử trên Galaxy A51 cho thấy mô hình 1,5B Q4_0 sinh khoảng 8 token/giây khi chạy trong app, máy dùng pin.

## Thông tin chung

| Mục | Nội dung |
| --- | --- |
| Tên đề tài (tạm) | Đánh giá mô hình ngôn ngữ nhỏ đã lượng tử hoá chạy trên điện thoại Android cấu hình thấp với tác vụ tiếng Việt |
| Sinh viên | Trần Ngọc Quân |
| Giảng viên hướng dẫn | Đàm Minh Tùng, Trần Thế Vũ, Lê Đình Dũng |
| Thời gian | 12/2026 – 5/2027 |
| Tài liệu kèm theo | Bảng tổng hợp tài liệu (Google Sheets): 13 bài đã đọc, tóm tắt hướng, khoảng trống, thông số máy, kết quả đo thử, nhật ký làm việc |

## Tổng quan tài liệu

13 bài đã đọc chia thành 4 hướng. Ba hướng đầu chủ yếu đo trên máy cao cấp với tác vụ tiếng Anh; hướng thứ tư có benchmark tiếng Việt nhưng không chạy trên điện thoại. Số trong ngoặc là số thứ tự bài ở mục Tài liệu tham khảo.

| Hướng | Họ làm gì | Kết quả chính | Còn thiếu |
| --- | --- | --- | --- |
| Đo LLM trên điện thoại thật (1, 2, 3, 5, 6, 8, 9) | Chạy mô hình nén trên máy thật, đo token/giây, thời gian ra token đầu, RAM, năng lượng, nhiệt. Năng lượng đo bằng máy đo ngoài, máy đã root, hoặc BatteryManager không root (1). | Sinh token bị giới hạn bởi băng thông bộ nhớ (2, 3). Mô hình khoảng 3B đủ nhanh để dùng tương tác trên máy cao cấp (1). Chạy liên tục làm máy nóng và chậm: Snapdragon 8 Gen 3 giảm xung CPU gần một nửa ở lượt thứ 9 (2). | Phần lớn đo trên máy cao cấp; bài 1 và 8 tự nêu đây là hạn chế. Máy tầm trung trong bài 2, 3, 4 đều có nhân Cortex-A76 trở lên. Chất lượng đo bằng benchmark tiếng Anh. |
| Nén mô hình (2, 4, 5, 8, 10) | Giảm trọng số xuống 2–8 bit, so sánh chất lượng, ảo giác, tốc độ, năng lượng; hoặc đề xuất cách nén mới (10). | Nén 4-bit giữ chất lượng gần bản gốc; từ 3-bit giảm rõ, ảo giác của Llama3-8B tăng từ 9,1% lên 27,5% (4). Q4_0 tốn ít năng lượng nhất trên cả hai điện thoại trong bài 8. | Chưa bài nào đo ảnh hưởng của nén lên chất lượng tiếng Việt. |
| Tối ưu thực thi và triển khai (7, 11) | Thiết kế lại cách chạy mô hình (chia việc CPU và NPU, đọc trọng số từ flash), hoặc so sánh chạy trên máy, edge và cloud. | PowerInfer-2 sinh token nhanh hơn llama.cpp trung bình 24,6 lần trên OnePlus 12 (11). | Cần root và máy 16–24 GB RAM; nặng về lập trình hệ thống, khó làm trong một khoá luận. |
| Mô hình và benchmark tiếng Việt (12, 13) | Xây mô hình và bộ đánh giá tiếng Việt. | VMLU có điểm của mô hình 0,5B–3B: Qwen2.5-3B đạt 52,9 trên Vi-MQA, GPT-4o đạt 74,0 (12). | Không đo trên điện thoại, không xét ảnh hưởng của nén. |

## Khoảng trống và vấn đề nghiên cứu

Chưa thấy nghiên cứu nào đo mô hình nhỏ đã nén chạy trên điện thoại Android cấu hình thấp với tác vụ tiếng Việt. Hai phần đã có nhưng tách rời: số đo trên điện thoại thì dùng máy mạnh và tiếng Anh, còn điểm tiếng Việt thì đo trên máy chủ, không nén.

Hai nghiên cứu gần nhất vẫn chưa lấp khoảng trống này:

- Hà Hoàng Phúc (2025, bài 14) chạy mô hình nén trên Samsung A52s, nhưng tác vụ là lập trình C++, không đo năng lượng và nhiệt.
- Mobile AI Factory (11/2026, bài 15) đo năng lượng trên máy giá rẻ Redmi 9A, nhưng không có tiếng Việt và chỉ đo lúc máy nguội.

Kết quả tìm trên web ngày 05/12/2026; tìm không thấy chưa chứng minh là không có, nên cần thêm phần kiểm tra luận văn và hội nghị trong nước.

**Vấn đề cần giải quyết:** người dùng và nhà phát triển muốn chạy trợ lý tiếng Việt ngay trên điện thoại (không cần mạng, dữ liệu không rời máy, không tốn phí API) nhưng không có số liệu để chọn mô hình và mức nén. Với máy cấu hình thấp, chưa biết cấu hình nào vừa giữ được chất lượng tiếng Việt, vừa đủ nhanh, không quá tốn pin và nóng máy.

**Vì sao chọn máy cấu hình thấp:** máy thử Galaxy A51 (12/2019, Exynos 9611, 6 GB RAM) có CPU ARMv8.0, không có lệnh dot product mà llama.cpp dùng để tăng tốc. Các máy tầm trung trong bài 2, 3, 4 và phần lớn máy giá rẻ bán từ khoảng 2021 đều có lệnh này. Số đo trên A51 vì vậy là mức cận dưới cho máy Android đang được dùng.

## Mục tiêu và câu hỏi nghiên cứu

Mục tiêu: đo và so sánh sự đánh đổi giữa chất lượng tiếng Việt, tốc độ, bộ nhớ, năng lượng và nhiệt của một số mô hình nhỏ (0,5B–3B) ở các mức nén trên một điện thoại Android cấu hình thấp, rồi đưa ra khuyến nghị chọn mô hình và mức nén.

1. **RQ1, chất lượng:** nén Q8, Q4 và Q3 làm điểm tiếng Việt (Vi-MQA, Vi-SQuAD) giảm bao nhiêu so với bản không nén (FP16) của cùng mô hình? Với cùng dung lượng RAM, mô hình lớn nén mạnh (ví dụ 3B Q3) có hơn mô hình nhỏ nén nhẹ (ví dụ 1,5B Q8) không?
2. **RQ2, hiệu năng:** trên máy cấu hình thấp, mỗi cấu hình đạt thời gian ra token đầu, token/giây, RAM và năng lượng (J/token) bao nhiêu? Cấu hình nào đủ nhanh để dùng tương tác? Kết quả thay đổi thế nào theo trạng thái sạc và theo việc app có ở tiền cảnh hay không?
3. **RQ3, nhiệt:** khi chạy liên tục, nhiệt làm tốc độ giảm bao nhiêu và sau bao nhiêu lượt?

Vế cuối của RQ2 được thêm sau lần đo thử ngày 05/12/2026: khi máy chạy pin, hệ thống giữ xung CPU thấp với tiến trình chạy nền nên tốc độ chỉ còn khoảng một nửa, nhưng không làm vậy với app ở tiền cảnh.

## Phương pháp

Đề tài dùng thực nghiệm có kiểm soát: chạy nhiều cấu hình trên cùng một máy, trong cùng điều kiện, rồi so sánh.

| Thành phần | Lựa chọn | Lý do |
| --- | --- | --- |
| Thiết bị | Samsung Galaxy A51 (SM-A515F), Android 13, Exynos 9611, 6 GB RAM, pin còn 86% | Đại diện máy cấu hình thấp: CPU ARMv8.0, không có lệnh dot product |
| Công cụ chạy | llama.cpp, gọi từ app benchmark Android viết bằng Kotlin, dựng trên app mẫu llama.android (đã build và chạy được trên A51) | Chạy được trên CPU ARMv8.0, không cần root, đọc tệp GGUF, được dùng trong bài 1, 2, 3, 4, 5, 9 |
| Mô hình | Qwen2.5 0,5B, 1,5B, 3B; Llama-3.2 1B, 3B; PhoGPT-4B nếu đủ RAM | Đã có điểm VMLU của bản không nén (bài 12) để đối chiếu |
| Mức nén | Q8_0, Q4_K_M, Q4_0, Q3_K_M; FP16 chạy trên máy tính làm mốc chất lượng | Q4_0 tốn ít năng lượng nhất trong bài 8 và nhanh nhất trong đo thử, nên là cấu hình chính cần so chất lượng với Q4_K_M; Q3 để thấy ngưỡng giảm chất lượng |
| Năng lượng | BatteryManager, lấy mẫu dòng điện và điện áp mỗi 100 ms, trừ công suất nền lúc máy rảnh | Không cần root, theo quy trình bài 1 |
| Nhiệt và xung CPU | Thermal API của Android, đọc xung CPU từ hệ thống | Đo thử cho thấy xung CPU quyết định tốc độ trên máy này |

Quy trình đo mỗi cấu hình:

1. Dừng app nền, cố định độ sáng màn hình, điều khiển qua adb Wi-Fi để máy không được sạc; app benchmark chạy ở tiền cảnh, màn hình bật.
2. Chờ máy nguội về trạng thái nhiệt 0 và chip dưới 40 °C.
3. Chạy một lượt khởi động (bỏ qua), sau đó lặp 10 lần; ghi tốc độ, RAM, năng lượng, nhiệt, xung CPU.
4. Xáo thứ tự các cấu hình giữa các lần chạy để nhiệt và mức pin không thiên về một cấu hình.
5. Chạy thêm chế độ liên tục (không nghỉ) để đo ảnh hưởng của nhiệt (RQ3).

Đo thử cho thấy khi máy chạy pin, tiến trình chạy nền chỉ đạt khoảng một nửa tốc độ của app ở tiền cảnh. Vì vậy số liệu chính đo trong app ở tiền cảnh, màn hình bật, máy chạy pin, đúng điều kiện người dùng thật; mọi lần đo đều ghi trạng thái sạc.

## Kết quả đo thử ban đầu

Trong app ở tiền cảnh, máy chạy pin, mô hình 1,5B Q4_0 sinh khoảng 7,9 token/giây và đọc 128 token prompt trong khoảng 5,5 giây, đủ cho trợ lý tương tác; 3B phải chờ khoảng 26 giây mới ra chữ đầu tiên. Đo ngày 05/12/2026 bằng app mẫu llama.android của llama.cpp (commit a105b19), 4 luồng CPU, lặp 5 lần, nghỉ cho máy nguội giữa các mô hình; chưa đo chất lượng, RAM và năng lượng.

| Mô hình | Mức nén | Tệp (MB) | Đọc prompt (token/s) | Sinh token (token/s) | Chờ đọc 128 token (s) |
| --- | --- | --- | --- | --- | --- |
| Qwen2.5-0.5B | Q4_K_M | 485 | 30,2 | 17,3 | 4,2 |
| Qwen2.5-1.5B | Q4_0 | 1.060 | 23,1 | 7,9 | 5,5 |
| Qwen2.5-1.5B | Q4_K_M | 1.111 | 10,5 | 6,7 | 12,2 |
| Qwen2.5-1.5B | Q8_0 | 1.889 | 17,3 | 5,3 | 7,4 |
| Qwen2.5-3B | Q4_K_M | 2.099 | 5,0 | 3,5 | 25,8 |

Ba điểm ảnh hưởng tới thiết kế thí nghiệm:

- **Tiền cảnh và trạng thái sạc:** khi máy chạy pin, tiến trình chạy nền (llama-bench qua adb shell) bị giữ xung nhân A73 ở 936 MHz–1,46 GHz và chỉ đạt khoảng một nửa tốc độ: 1,5B Q4_0 sinh 4,3 token/s. App ở tiền cảnh không bị hạ xung (1,90–2,08 GHz) và đạt 8,25 token/s, ngang lúc cắm sạc (8,4). Vì vậy phải đo trong app ở tiền cảnh.
- **Mức nén:** Q4_0 đọc prompt nhanh gấp 2,2 lần Q4_K_M; Q8_0 cũng nhanh hơn Q4_K_M dù tệp lớn hơn 1,7 lần. Có thể vì giải nén Q4_K_M tốn phép tính hơn trên CPU không có lệnh dot product; đây là giả thuyết, cần kiểm chứng. Khi sinh token, tốc độ giảm theo dung lượng tệp, phù hợp với giới hạn băng thông bộ nhớ.
- **Độ ổn định:** độ lệch chuẩn dưới 4% giá trị trung bình ở mọi cấu hình; lần đo chính thức vẫn lặp 10 lần và thêm lượt khởi động.

## Cách đánh giá kết quả

Mỗi câu hỏi nghiên cứu có chỉ số và mốc so sánh riêng.

| Câu hỏi | Chỉ số | Cách đo | Mốc so sánh |
| --- | --- | --- | --- |
| RQ1, chất lượng | Điểm Vi-MQA và Vi-SQuAD | Chạy tập con của VMLU cho từng tệp GGUF bằng llama.cpp trên máy tính, cùng prompt và cách chấm như bài 12. Chạy lại khoảng 50 câu trên điện thoại để kiểm tra kết quả trùng nhau. | Bản FP16 của cùng mô hình; điểm công bố trong bài 12 |
| RQ2, hiệu năng | Thời gian ra token đầu, token/giây, RAM đỉnh, J/token | App benchmark ở tiền cảnh, màn hình bật, máy chạy pin; lặp lại một phần khi cắm sạc | Giữa các cấu hình; số công bố trên máy cao cấp (bài 1, 2, 8) |
| RQ3, nhiệt | Mức giảm token/giây và số lượt trước khi giảm | Chạy liên tục không nghỉ, ghi nhiệt và xung CPU | Lượt đầu tiên khi máy nguội; kết quả bài 2 và 6 |

Kết quả được trình bày bằng biểu đồ đánh đổi giữa chất lượng, tốc độ và năng lượng, rồi rút ra khuyến nghị chọn cấu hình. Một cấu hình được coi là dùng được cho trợ lý tương tác khi tốc độ sinh token đạt ngưỡng đọc theo được; ngưỡng cụ thể sẽ lấy từ tài liệu và cần giảng viên góp ý.

## Kế hoạch thực hiện

Code app benchmark bắt đầu sau khi giảng viên góp ý đề cương, để đặc tả không phải làm lại.

| Thời gian | Việc | Kết quả cần có |
| --- | --- | --- |
| 12/2026 | Hoàn thiện tổng quan tài liệu, đo thử khả thi, gửi đề cương | Đề cương gửi giảng viên trước 31/12/2026 (đo thử đã xong) |
| 1/2027 | Viết app benchmark từ app mẫu llama.android (đã chạy được trên A51): nạp mô hình, đo tốc độ và RAM, ghi pin và nhiệt, chạy hàng loạt, xuất CSV | App chạy được một cấu hình trọn vẹn trên A51 |
| 2/2027 | Đo chất lượng tiếng Việt (VMLU) trên máy tính cho mọi tệp GGUF | Điểm Vi-MQA, Vi-SQuAD của từng cấu hình (RQ1) |
| 2–3/2027 | Đo đầy đủ trên điện thoại: hiệu năng, năng lượng, chạy liên tục | Bộ số liệu RQ2, RQ3 |
| 4/2027 | Phân tích, vẽ biểu đồ, viết khoá luận | Bản thảo khoá luận |
| 5/2027 | Bảo vệ, rút gọn thành bài báo | Khoá luận hoàn chỉnh, bản thảo bài báo |

## Đóng góp dự kiến và điểm cần góp ý

Đóng góp dự kiến:

- App benchmark mã nguồn mở, đo được tốc độ, RAM, năng lượng và nhiệt trên máy Android không root.
- Bộ số liệu đo trên máy cấu hình thấp (CPU không có lệnh dot product) với tác vụ tiếng Việt, có ghi trạng thái sạc và đo trong app ở tiền cảnh.
- Khuyến nghị chọn mô hình và mức nén cho loại máy này.

Cần giảng viên góp ý:

1. Phạm vi (một máy Galaxy A51, mô hình 0,5B–3B, tác vụ trắc nghiệm và đọc hiểu tiếng Việt) có phù hợp với một khoá luận không.
2. Có nên thêm một máy giá rẻ đời mới (có lệnh dot product) để so sánh không.
3. Có cần so sánh thêm với gọi API cloud không; hiện chưa nằm trong câu hỏi nghiên cứu nào.
4. Ngưỡng tốc độ nào thì coi là dùng được cho trợ lý tương tác.
5. Điều khoản dùng dữ liệu VMLU: kho GitHub có tệp giấy phép MIT nhưng mục Licenses trong README ghi "TBU", chưa nói rõ cho dữ liệu.

## Tài liệu tham khảo chính

Tên bài ghi gọn theo bảng tổng hợp; sẽ đối chiếu lại tên đầy đủ và số trang tại bản gốc trước khi đưa vào khoá luận. Bài chỉ có trên arXiv là bản thảo chưa qua bình duyệt.

1. Ehsani và cộng sự (2026). [Sustainability Is Not Linear](https://arxiv.org/pdf/2603.26603). arXiv, bản thảo.
2. Xiao và cộng sự (2024). [Understanding LLMs in Your Pockets](https://arxiv.org/pdf/2410.03613). arXiv.
3. Laskaridis và cộng sự (2024). [MELTing Point](https://arxiv.org/abs/2403.12844). MobiCom 2024.
4. Li và cộng sự (2025). [PalmBench](https://arxiv.org/abs/2410.05315). ICLR 2025.
5. Murthy và cộng sự (2024). [MobileAIBench](https://arxiv.org/abs/2406.10290). arXiv.
6. Tummalapalli và cộng sự (2026). [LLM Inference at the Edge](https://arxiv.org/html/2603.23640v1). arXiv.
7. Yan và cộng sự (2025). [Are We There Yet?](https://arxiv.org/html/2504.00002v1). arXiv.
8. Guégain và cộng sự (2026). [The Battery Price of Edge AI](https://arxiv.org/pdf/2609.11940). arXiv, bản thảo.
9. Çöplü và cộng sự (2023). [A Performance Evaluation of a Quantized LLM on Various Smartphones](https://arxiv.org/pdf/2312.12472). arXiv.
10. Lin và cộng sự (2024). [AWQ](https://arxiv.org/abs/2306.00978). MLSys 2024.
11. Xue và cộng sự (2024). [PowerInfer-2](https://arxiv.org/pdf/2406.06282v3). arXiv.
12. Bui và cộng sự (2025). [VMLU Benchmarks](https://aclanthology.org/2025.acl-long.563/). ACL 2025.
13. Nguyen và cộng sự (2023). [PhoGPT](https://arxiv.org/pdf/2311.02945). arXiv, báo cáo kỹ thuật.
14. Hà Hoàng Phúc và cộng sự (2025). [Nghiên cứu khả thi và hiệu năng LLM trên thiết bị di động cho hỗ trợ học lập trình C++](https://vjol.info.vn/jslhu/article/view/120007). Tạp chí Khoa học Lạc Hồng, số 22, tr. 7–12.
15. Li và cộng sự (2026). [Mobile AI Factory: Building Specialized Language Models for Your Mobile Device](https://arxiv.org/abs/2611.13509). arXiv, bản thảo.
16. Song và cộng sự (2025). [A Systematic Evaluation of On-Device LLMs: Quantization, Performance, and Resources](https://arxiv.org/abs/2505.15030). arXiv, bản thảo.
