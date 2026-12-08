# Đề cương khoá luận: Mô hình ngôn ngữ nhỏ tiếng Việt trên điện thoại Android cấu hình thấp

05/12/2026, cập nhật 08/12/2026 · Trần Ngọc Quân

Đề tài đo xem mô hình ngôn ngữ nhỏ nào, ở mức nén nào, chạy được trợ lý tiếng Việt offline trên điện thoại Android cấu hình thấp mà vẫn giữ được chất lượng, đủ nhanh và không quá tốn pin. Cả ba câu hỏi nghiên cứu đã có số đo theo đề xuất tạm, chờ giảng viên góp ý:

- **Chất lượng (RQ1, 13 tệp GGUF của Qwen2.5, đo trên máy tính):** nén từ 5 bit trở lên không làm giảm điểm tiếng Việt, 4 bit giảm nhẹ ở bài đọc hiểu, 2 bit thì không dùng được.
- **Hiệu năng (RQ2, 6 cấu hình, đo bằng app benchmark trên Galaxy A51, máy chạy pin):** theo ngưỡng dùng được đề xuất (sinh ít nhất 5,6 token/giây, chờ chữ đầu không quá 10 giây), chỉ 0,5B Q4_K_M và 1,5B Q4_0 đạt. 1,5B Q4_0 sinh 7,2 token/giây, chờ 5,8 giây, dùng khoảng 2 GB RAM và 0,39 J mỗi token, đổi lại mất khoảng 3 điểm đọc hiểu.
- **Nhiệt (RQ3, 3 cấu hình, chạy liên tục 20 phút):** máy nóng lên ngay trong vài phút đầu nhưng tốc độ chỉ giảm 2–6%, nên kết luận trên không đổi.

## Thông tin chung

| Mục | Nội dung |
| --- | --- |
| Tên đề tài (tạm) | Đánh giá mô hình ngôn ngữ nhỏ đã lượng tử hoá chạy trên điện thoại Android cấu hình thấp với tác vụ tiếng Việt |
| Sinh viên | Trần Ngọc Quân |
| Giảng viên hướng dẫn | Đàm Minh Tùng, Trần Thế Vũ, Lê Đình Dũng |
| Thời gian | 12/2026 – 5/2027 |
| Tài liệu kèm theo | Bảng tổng hợp tài liệu (Google Sheets): 13 bài đã đọc, tóm tắt hướng, khoảng trống, thông số máy, kết quả đo thử, kết quả RQ1, RQ2, RQ3 (mỗi câu hỏi một tab), nhận định chung, lộ trình, nhật ký làm việc. Kho mã nguồn (git): script đo, kết quả từng câu, mã băm SHA256 của mô hình và công cụ |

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

1. **RQ1, chất lượng:** nén từ 8 bit xuống 2 bit làm điểm tiếng Việt (trắc nghiệm kiến thức Vi-MQA, đọc hiểu) giảm bao nhiêu so với bản không nén (FP16) của cùng mô hình, và bắt đầu giảm từ mức nào? Với cùng dung lượng RAM, mô hình lớn nén mạnh (ví dụ 3B Q4) có hơn mô hình nhỏ nén nhẹ (ví dụ 1,5B Q8) không?
2. **RQ2, hiệu năng:** trên máy cấu hình thấp, mỗi cấu hình đạt thời gian ra token đầu, token/giây, RAM và năng lượng (J/token) bao nhiêu? Cấu hình nào đủ nhanh để dùng tương tác? Kết quả thay đổi thế nào theo trạng thái sạc và theo việc app có ở tiền cảnh hay không?
3. **RQ3, nhiệt:** khi chạy liên tục, nhiệt làm tốc độ giảm bao nhiêu và sau bao lâu?

Vế cuối của RQ2 được thêm sau lần đo thử ngày 05/12/2026: khi máy chạy pin, hệ thống giữ xung CPU thấp với tiến trình chạy nền nên tốc độ chỉ còn khoảng một nửa, nhưng không làm vậy với app ở tiền cảnh. RQ1 được sửa ngày 06/12/2026: đo thêm các mức nén Q2_K, Q5_K_M, Q6_K để tìm mức bắt đầu giảm; phần đọc hiểu dùng VIMQA thay Vi-SQuAD (xem mục Kết quả chất lượng). Khi đo RQ2 ngày 07/12/2026, máy nóng và giảm xung chỉ sau khoảng 1 phút, nên RQ2 báo thêm bảng cho máy nghỉ nguội trước mỗi lượt, bên cạnh bảng dùng liên tục.

## Phương pháp

Đề tài dùng thực nghiệm có kiểm soát: chạy nhiều cấu hình trên cùng một máy, trong cùng điều kiện, rồi so sánh.

| Thành phần | Lựa chọn | Lý do |
| --- | --- | --- |
| Thiết bị | Samsung Galaxy A51 (SM-A515F), Android 13, Exynos 9611, 6 GB RAM, pin còn 86% | Đại diện máy cấu hình thấp: CPU ARMv8.0, không có lệnh dot product |
| Công cụ chạy | llama.cpp (commit a105b19), gọi từ app benchmark Android viết bằng Kotlin, dựng trên app mẫu llama.android; app đã viết xong và dùng để đo RQ2, RQ3 (07–08/12/2026) | Chạy được trên CPU ARMv8.0, không cần root, đọc tệp GGUF, được dùng trong bài 1, 2, 3, 4, 5, 9 |
| Mô hình | Qwen2.5-Instruct 0,5B, 1,5B, 3B (đã đo chất lượng); Llama-3.2 1B, 3B và PhoGPT-4B chưa đo, cần giảng viên góp ý có giữ không | Qwen2.5 đã có điểm VMLU của bản không nén (bài 12) để đối chiếu; tệp GGUF lấy từ repo chính thức của Qwen, khớp SHA256 |
| Mức nén | Đo chất lượng: 1,5B đủ dải FP16, Q8_0, Q6_K, Q5_K_M, Q4_K_M, Q4_0, Q3_K_M, Q2_K; 0,5B FP16 và Q4_K_M; 3B FP16, Q4_K_M, Q4_0. Đo trên điện thoại (đã đo theo đề xuất, chờ giảng viên duyệt): RQ2 cho 0,5B Q4_K_M; 1,5B Q4_0, Q4_K_M, Q5_K_M, Q8_0; 3B Q4_0. RQ3 cho 1,5B Q4_0, Q8_0 và 3B Q4_0. Bỏ Q2_K, Q3_K_M, Q6_K và FP16 | Q4_0 tốn ít năng lượng nhất trong bài 8 và nhanh nhất trong đo thử; Q5_K_M là mức thấp nhất không giảm chất lượng ở cả hai bộ đo; Q8_0 giữ chất lượng như FP16 và cùng dung lượng với 3B Q4_0 nên dùng để so mô hình lớn nén mạnh với mô hình nhỏ nén nhẹ; Q2_K và Q3_K_M giảm chất lượng; Q6_K nằm giữa Q5_K_M và Q8_0; bản FP16 1,5B (3,56 GB) lớn hơn khoảng 3 GB RAM trống |
| Đo chất lượng | llama-server của llama.cpp b13004 (cùng commit với bản trên điện thoại) trên máy tính: Vi-MQA chạy CPU, đọc hiểu VIMQA chạy GPU; nhiệt độ 0, chạy tuần tự từng câu. Chạy lại 50 câu Vi-MQA ngay trên A51 để kiểm tra | Chạy hơn 1.000 câu cho mỗi tệp trên điện thoại mất quá lâu; kiểm tra cho thấy câu trả lời trên A51 trùng máy tính ở 94,8% số câu |
| Năng lượng | BatteryManager, lấy mẫu dòng điện và điện áp mỗi 100 ms, tích phân theo thời gian, trừ công suất nền lúc máy rảnh (đo 60 giây trước mỗi cấu hình, khoảng 0,5 W) | Không cần root, theo quy trình bài 1. Bộ đếm dòng của A51 cập nhật khoảng 0,3 giây một lần; điện áp 30 giây mới cập nhật nên năng lượng có thể lệch tới khoảng 4% |
| Nhiệt và xung CPU | Thermal API của Android (mức nhiệt 0–3, headroom), nhiệt độ chip, xung nhân lớn A73 đọc từ hệ thống | Đo thử cho thấy xung CPU quyết định tốc độ trên máy này |

Quy trình đo mỗi cấu hình (script bench/app_rq.sh điều khiển app qua adb):

1. Dừng app nền, cố định độ sáng màn hình, điều khiển qua adb Wi-Fi để máy không được sạc; app benchmark chạy ở tiền cảnh, màn hình bật; kiểm tra mã SHA256 của tệp mô hình đầu mỗi phiên.
2. Chờ máy nguội: mức nhiệt về 0, xung nhân lớn hết bị hạ trần, chip dưới 40 °C.
3. Đo công suất nền 60 giây, chạy một lượt khởi động (bỏ qua), rồi các lượt đo với prompt 128 và 512 token, mỗi lượt sinh 128 token; ghi tốc độ, RAM, năng lượng, nhiệt, xung CPU.
4. RQ2: mỗi cấu hình 10 lượt cho mỗi độ dài prompt, chia 2 vòng × 5 lượt, thứ tự cấu hình xáo lại mỗi vòng để nhiệt và mức pin không thiên về một cấu hình. Đo theo hai cách: bảng A các lượt nối nhau (dùng liên tục, máy nóng dần), bảng B chờ máy nguội trước mỗi lượt (tốc độ tốt nhất máy đạt được). Lặp một phần khi cắm sạc (bảng C).
5. RQ3: với 1,5B Q4_0, 1,5B Q8_0 và 3B Q4_0, lặp prompt 128 và sinh 128 token không nghỉ trong 20 phút, bắt đầu từ lúc máy nguội.

Đo thử cho thấy khi máy chạy pin, tiến trình chạy nền chỉ đạt khoảng một nửa tốc độ của app ở tiền cảnh. Vì vậy số liệu chính đo trong app ở tiền cảnh, màn hình bật, máy chạy pin, đúng điều kiện người dùng thật; mọi lần đo đều ghi trạng thái sạc.

## Kết quả đo thử ban đầu (05/12/2026)

Phần này là lần đo thử khả thi trước khi có app benchmark; số chính thức ở mục Kết quả đo trên điện thoại. Trong app ở tiền cảnh, máy chạy pin, mô hình 1,5B Q4_0 sinh khoảng 7,9 token/giây và đọc 128 token prompt trong khoảng 5,5 giây, đủ cho trợ lý tương tác; 3B phải chờ khoảng 26 giây mới ra chữ đầu tiên. Đo ngày 05/12/2026 bằng app mẫu llama.android của llama.cpp (commit a105b19), 4 luồng CPU, lặp 5 lần, nghỉ cho máy nguội giữa các mô hình; chưa đo RAM và năng lượng. Chất lượng của các cấu hình này ở mục sau.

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

## Kết quả chất lượng (RQ1)

Phần chất lượng đã đo trên máy tính ngày 06/12/2026 cho 13 tệp GGUF của Qwen2.5-Instruct. Từ Q5_K_M trở lên không thấy giảm điểm so với FP16 ở cả hai bộ đo. Ở 4 bit, trắc nghiệm không giảm nhưng đọc hiểu giảm khoảng 3 điểm F1 với 1,5B Q4_0 và 0,5B Q4_K_M. Q2_K giảm mạnh ở cả hai bộ. Các kết luận này còn chờ giảng viên góp ý về cách đo.

Hai bộ đo:

- **Vi-MQA v1.5 (VMLU, bài 12):** trắc nghiệm kiến thức 58 môn, prompt theo Bảng 10 của bài 12, 0-shot. Câu trả lời được ép theo khuôn "Đáp án đúng là: X" bằng grammar của llama.cpp, vì khi sinh tự do mô hình 3B tự giải từng bước ở 18/100 câu và không đưa ra chữ cái. Tập test 9.833 câu ẩn đáp án và trang nộp bài vmlu.ai chưa dùng được, nên tạm chấm trên dev + valid (1.047 câu có đáp án). Tệp nộp cho tập test của 1,5B Q4_0 đã sẵn sàng.
- **VIMQA (Le và cộng sự, LREC 2022, bài 17):** đọc hiểu nhiều bước trên Wikipedia tiếng Việt, tập test 1.003 câu (701 câu trả lời bằng cụm từ, 302 câu có/không), chấm EM và F1 như SQuAD. Dùng thay Vi-SQuAD vì bài 12 chấm Vi-SQuAD bằng Qwen2.5-72B làm giám khảo, máy tính không chạy nổi. Điểm VIMQA vì vậy không so được với bài 12.

| Mô hình | Mức nén | Tệp (GB) | Vi-MQA (%) | So với FP16 | VIMQA F1 cụm từ | So với FP16 |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen2.5-0.5B | FP16 | 1,27 | 35,7 | mốc | 49,3 | mốc |
| Qwen2.5-0.5B | Q4_K_M | 0,49 | 35,5 | −0,2 | 46,1 | −3,1* |
| Qwen2.5-1.5B | FP16 | 3,56 | 48,4 | mốc | 60,5 | mốc |
| Qwen2.5-1.5B | Q8_0 | 1,90 | 48,7 | +0,3 | 60,4 | −0,1 |
| Qwen2.5-1.5B | Q6_K | 1,46 | 47,9 | −0,6 | 60,1 | −0,4 |
| Qwen2.5-1.5B | Q5_K_M | 1,29 | 47,6 | −0,9 | 59,7 | −0,8 |
| Qwen2.5-1.5B | Q4_K_M | 1,12 | 48,2 | −0,2 | 61,5 | +1,1 |
| Qwen2.5-1.5B | Q4_0 | 1,07 | 48,1 | −0,3 | 57,2 | −3,3* |
| Qwen2.5-1.5B | Q3_K_M | 0,92 | 45,3 | −3,2* | 54,5 | −6,0* |
| Qwen2.5-1.5B | Q2_K | 0,75 | 36,7 | −11,7* | 27,7 | −32,8* |
| Qwen2.5-3B | FP16 | 6,80 | 56,4 | mốc | 66,6 | mốc |
| Qwen2.5-3B | Q4_K_M | 2,11 | 55,9 | −0,5 | 65,2 | −1,4 |
| Qwen2.5-3B | Q4_0 | 2,00 | 55,3 | −1,1 | 65,6 | −1,0 |

"So với FP16" là chênh lệch tính bằng điểm phần trăm, so từng câu với bản FP16 cùng cỡ. Dấu * nghĩa là khoảng tin cậy 95% (bootstrap ghép cặp 10.000 lần) không chứa 0. Riêng Q3_K_M trên Vi-MQA không còn ý nghĩa sau khi hiệu chỉnh Holm cho 7 mức nén của 1,5B (p = 0,107). Điểm FP16 trên Vi-MQA gần với bài 12 ở 1,5B (48,4 so với 48,7), thấp hơn ở 0,5B (35,7 so với 39,1) và cao hơn ở 3B (56,4 so với 52,9), do khác tập câu và cách chạy.

![Hình 1. Chất lượng tiếng Việt theo dung lượng tệp và mức nén](bench/results/figures/hinh1-chat-luong-theo-dung-luong.png)

*Hình 1. Điểm theo dung lượng tệp GGUF: a) Vi-MQA, b) VIMQA câu cụm từ. Thanh sai số là khoảng tin cậy 95%; điểm rỗng là bản FP16.*

![Hình 2. Chênh lệch so với bản FP16 cùng cỡ](bench/results/figures/hinh2-chenh-lech-so-voi-fp16.png)

*Hình 2. Chênh lệch của từng bản nén so với FP16 cùng cỡ, so từng câu. Điểm đặc là khoảng tin cậy 95% không chứa 0.*

Nhận xét chính:

- **Ngưỡng nén:** với 1,5B, Q8_0, Q6_K và Q5_K_M không khác FP16 ở cả hai bộ. Ở 4 bit, Q4_K_M không giảm còn Q4_0 giảm 3,3 điểm F1 ở đọc hiểu. Q3_K_M giảm rõ ở đọc hiểu (−6,0), còn ở trắc nghiệm mới có dấu hiệu giảm. Q2_K không dùng được.
- **Cùng dung lượng, mô hình lớn hơn tốt hơn:** 3B Q4_0 (2,00 GB) hơn 1,5B Q8_0 (1,90 GB) 6,6 điểm Vi-MQA (KTC 95% từ +3,2 đến +10,0) và 5,2 điểm F1 đọc hiểu. Lợi thế này mất khi nén xuống 2 bit: 1,5B Q2_K chỉ ngang 0,5B Q4_K_M.
- **Đánh đổi của Q4_0 (Hình 4):** trên A51, Q4_0 đọc prompt nhanh gấp 2,2 lần Q4_K_M (chờ chữ đầu 5,8 so với 12,7 giây ở RQ2) nhưng mất khoảng 3 điểm F1 đọc hiểu.
- **Câu có/không của VIMQA không dùng làm số chính (Hình 3):** 82% câu có/không có đáp án "đúng". Mô hình 0,5B trả lời "đúng" cho mọi câu nên vẫn đạt 82%, còn 3B nghiêng về "không" nên chỉ đạt 31%. Đổi lời dặn từ "đúng/không" sang "có/không" hoặc "đúng/sai" làm điểm thay đổi tới 30 điểm. Đo bằng xác suất (AUC, không phụ thuộc mô hình nghiêng về phía nào), 3B phân biệt câu đúng với câu sai ngang 1,5B (0,71 so với 0,77, khoảng tin cậy chồng nhau). Vì vậy số chính của VIMQA là F1 của 701 câu cụm từ, còn câu có/không chỉ báo AUC. Đọc thử vài câu cũng thấy bộ dữ liệu có đáp án sai.

![Hình 3. Câu có/không của VIMQA](bench/results/figures/hinh3-cau-co-khong.png)

*Hình 3. Câu có/không của VIMQA: a) độ chính xác với 3 cách dặn, b) tỉ lệ mô hình trả lời "đúng", c) AUC tính từ xác suất token đầu.*

- **Kiểm tra phần cứng:** chạy lại 50 câu Vi-MQA ngay trên A51 cho 5 tệp GGUF, câu trả lời trùng máy tính ở 237/250 câu; số câu đúng không khác có ý nghĩa (104 so với 107, McNemar p = 0,51). Đổi CPU sang GPU trên máy tính đổi 41/1.003 câu trả lời VIMQA, F1 lệch 0,2 điểm. Vì vậy điểm đo trên máy tính dùng được cho mô hình chạy trên A51.

## Kết quả đo trên điện thoại (RQ2, RQ3)

Đo ngày 07–08/12/2026 bằng app benchmark trên Galaxy A51, theo quy trình ở mục Phương pháp, với 6 cấu hình đề xuất. Các kết luận dưới đây còn chờ giảng viên duyệt cấu hình và ngưỡng.

**RQ2, hiệu năng.** Bảng dưới là bảng A (dùng liên tục, máy nóng dần), 10 lượt mỗi ô, máy chạy pin. "Chờ" là trung vị thời gian từ lúc gửi câu hỏi tới khi có chữ đầu tiên; J/token là năng lượng pin của pha sinh, đã trừ công suất nền.

| Mô hình | Mức nén | Sinh (token/giây) | Chờ, prompt 128 (s) | Chờ, prompt 512 (s) | RAM đỉnh (MB) | J/token khi sinh | Dùng được? |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen2.5-0.5B | Q4_K_M | 15,95 | 4,4 | 17,7 | 680 | 0,19 | Có |
| Qwen2.5-1.5B | Q4_0 | 7,25 | 5,8 | 24,0 | 1.973 | 0,39 | Có |
| Qwen2.5-1.5B | Q4_K_M | 6,19 | 12,7 | 51,2 | 1.316 | 0,46 | Không (chờ lâu) |
| Qwen2.5-1.5B | Q5_K_M | 5,31 | 16,7 | 67,3 | 1.501 | 0,54 | Không |
| Qwen2.5-1.5B | Q8_0 | 5,06 | 7,7 | 31,6 | 3.350 | 0,55 | Không (sinh chậm) |
| Qwen2.5-3B | Q4_0 | 3,84 | 12,3 | 50,4 | 3.573 | 0,71 | Không |

- **Chỉ 0,5B Q4_K_M và 1,5B Q4_0 dùng được.** 1,5B Q8_0 giữ chất lượng như FP16 nhưng sinh 5,1 token/giây, dưới ngưỡng 5,6, chiếm RAM nhiều hơn Q4_0 khoảng 70% và tốn pin hơn khoảng 40% mỗi token. Với prompt 512 token, mọi cấu hình đều phải chờ từ 17 giây trở lên.
- **Cho máy nghỉ nguội trước mỗi lượt (bảng B)** thì sinh nhanh hơn 2–8% và chờ ngắn hơn 9–12%, nhưng mỗi token tốn pin hơn 5–15%. Kết luận dùng được không đổi: Q8_0 (5,2) và Q5_K_M (5,5) vẫn dưới ngưỡng dù máy nguội.
- **Cắm sạc (bảng C, sạc qua cổng USB máy tính, 1,5B Q4_0 và Q8_0)** không đổi tốc độ: lệch dưới 2,3% so với chạy pin.
- **RAM:** bản Q4_0 và Q8_0 chiếm RAM gần gấp đôi dung lượng tệp; với Q8_0 và 3B Q4_0, máy còn khoảng 2,2 GB RAM trống. Mức pin lúc đo (từ 85% xuống 59%) không làm đổi năng lượng mỗi token.

![Hình 4. Tốc độ trên A51 và chất lượng](bench/results/figures/hinh4-a51-toc-do-va-chat-luong.png)

*Hình 4. Tốc độ sinh token trên Galaxy A51 (RQ2, bảng A) so với chất lượng tiếng Việt của 6 cấu hình. Vùng xám là dưới ngưỡng 5,6 token/giây; điểm đặc là cấu hình đạt cả hai ngưỡng tốc độ.*

**RQ3, nhiệt.** Mỗi cấu hình chạy liên tục 20 phút (prompt 128 + sinh 128, không nghỉ), bắt đầu từ lúc máy nguội, máy chạy pin; mỗi cấu hình chạy 1 lần.

| Mô hình | Mức nén | Sinh 3 lượt đầu → 3 lượt cuối (token/giây) | Còn lại | Mức nhiệt cao nhất | Chip cao nhất (°C) | Pin tốn trong 20 phút |
| --- | --- | --- | --- | --- | --- | --- |
| Qwen2.5-1.5B | Q4_0 | 7,55 → 7,08 | 94% | 2 | 51,6 | 9% |
| Qwen2.5-1.5B | Q8_0 | 5,06 → 4,95 | 98% | 3 | 52,1 | 9% |
| Qwen2.5-3B | Q4_0 | 3,86 → 3,74 | 97% | 3 | 53,7 | 9% |

- **Máy nóng nhanh nhưng chậm đi ít:** chỉ sau 0,5–1,5 phút Android đã báo máy nóng (mức 2 là vừa, 3 là nặng), nhưng tốc độ chỉ giảm trong khoảng 5 phút đầu rồi gần như đứng yên; không cấu hình nào có hai lượt liền nhau dưới 90% tốc độ lúc đầu. Xung nhân lớn chỉ giảm 3–6%.
- **Khác điện thoại cao cấp:** bài 2 ghi nhận Snapdragon 8 Gen 3 giảm xung gần một nửa khi chạy liên tục; A51 chỉ chậm đi 2–6%. Có thể vì chip của A51 toả ít nhiệt hơn (giả thuyết, chưa kiểm chứng).
- **Pin:** mỗi 20 phút chạy liên tục tốn khoảng 9% pin (kể cả màn hình). Công suất giảm từ khoảng 3,7 W xuống 3,2 W khi máy nóng, giảm nhiều hơn tốc độ, nên năng lượng mỗi token cuối phiên còn thấp hơn đầu phiên một chút.
- **Giới hạn:** mỗi cấu hình mới chạy 1 lần; ba cấu hình chạy cùng buổi theo thứ tự Q4_0, Q8_0, 3B nên cấu hình sau bắt đầu với pin thấp hơn (79%, 69%, 59%).

Các hình vẽ bằng `bench/thesis_figures.py` từ bảng kết quả trong kho; số RQ2 do `bench/tong_hop_rq2.py`, số RQ3 do `bench/tong_hop_rq3.py` tính.

## Cách đánh giá kết quả

Mỗi câu hỏi nghiên cứu có chỉ số và mốc so sánh riêng.

| Câu hỏi | Chỉ số | Cách đo | Mốc so sánh |
| --- | --- | --- | --- |
| RQ1, chất lượng | Độ chính xác Vi-MQA; F1 câu cụm từ của VIMQA (câu có/không báo AUC) | Chạy từng tệp GGUF bằng llama.cpp trên máy tính, prompt Vi-MQA như bài 12; so từng câu với FP16 cùng cỡ bằng bootstrap ghép cặp và kiểm định McNemar, hiệu chỉnh Holm khi so nhiều mức nén. Chạy lại 50 câu trên điện thoại để kiểm tra kết quả trùng nhau (đã làm) | Bản FP16 của cùng mô hình; điểm Vi-MQA công bố trong bài 12 |
| RQ2, hiệu năng | Thời gian ra token đầu, token/giây, RAM đỉnh, J/token | App benchmark ở tiền cảnh, màn hình bật, máy chạy pin, prompt 128 và 512 token; hai bảng: dùng liên tục và cho máy nghỉ nguội trước mỗi lượt; lặp lại một phần khi cắm sạc (đã làm) | Ngưỡng dùng được (tốc độ đọc, bài 18; giới hạn chờ 10 giây, bài 19); giữa các cấu hình; số công bố trên máy cao cấp (bài 1, 2, 8) |
| RQ3, nhiệt | Tốc độ sinh cuối so với đầu; thời điểm bắt đầu giảm (hai lượt liền nhau dưới 90% tốc độ 3 lượt đầu); mức nhiệt, nhiệt độ chip, xung CPU | Chạy liên tục 20 phút không nghỉ từ lúc máy nguội, ghi nhiệt và xung CPU (đã làm) | 3 lượt đầu tiên khi máy nguội; kết quả bài 2 và 6 |

Kết quả được trình bày bằng biểu đồ đánh đổi giữa chất lượng, tốc độ và năng lượng, rồi rút ra khuyến nghị chọn cấu hình. Ngưỡng đề xuất để coi một cấu hình là dùng được cho trợ lý tương tác (cần giảng viên góp ý):

- **Tốc độ sinh token ít nhất 5,6 token/giây,** để chữ hiện ra không chậm hơn tốc độ đọc. Người lớn đọc thầm trung bình 238 từ/phút với văn bản phi hư cấu (bài 18). Tokenizer của Qwen2.5 cần 1,40–1,45 token cho một tiếng Việt (đếm trên 36.350 tiếng Wikipedia của VIMQA và 19.785 tiếng của đề Vi-MQA), nên 238 tiếng/phút tương ứng khoảng 5,6 token/giây. Ngưỡng này giả định đọc một tiếng Việt nhanh ngang một từ tiếng Anh.
- **Chờ chữ đầu không quá 10 giây với prompt 128 token:** 10 giây là giới hạn người dùng còn giữ được chú ý khi chờ máy phản hồi (bài 19); bài 1 cũng coi mô hình mất hơn 10 giây mỗi câu hỏi là chậm.
- **Chất lượng không kém FP16 cùng cỡ quá 3 điểm** ở cả Vi-MQA và F1 câu cụm từ của VIMQA, xét theo khoảng tin cậy 95%.

Một cấu hình dùng được khi đạt cả hai ngưỡng tốc độ; trong các cấu hình dùng được, chọn cấu hình giữ chất lượng tốt nhất. Áp vào số đo RQ2 (bảng A): 0,5B Q4_K_M và 1,5B Q4_0 đạt; 1,5B Q8_0 sinh 5,1 token/giây (dưới ngưỡng); 1,5B Q4_K_M chờ 12,7 giây; 1,5B Q5_K_M chậm và chờ 16,7 giây; 3B Q4_0 sinh 3,8 token/giây. Khuyến nghị tạm:

- **Cấu hình mặc định: 1,5B Q4_0.** Trắc nghiệm ngang FP16, đọc hiểu kém 3,3 điểm F1; tốn pin ít nhất trong các bản 1,5B (0,39 J mỗi token sinh), RAM đỉnh khoảng 2 GB; sau 20 phút chạy liên tục vẫn sinh 7,1 token/giây.
- **Nếu ưu tiên câu trả lời đúng hơn tốc độ: 1,5B Q8_0** (chất lượng như FP16, chờ 7,7 giây), chấp nhận chữ ra chậm hơn tốc độ đọc, RAM 3,35 GB và tốn pin hơn Q4_0 khoảng 40% mỗi token.
- **Không khuyên 3B** (quá chậm, chiếm 3,6 GB RAM) và **0,5B** (nhanh nhưng Vi-MQA kém 1,5B khoảng 13 điểm) trên máy này.

## Kế hoạch thực hiện

App benchmark và phép đo RQ2, RQ3 đã làm trước (07–08/12/2026) theo đề xuất ở mục Phương pháp, để có số liệu trao đổi với giảng viên. Nếu giảng viên đổi cấu hình hoặc ngưỡng thì chỉ đo lại phần bị đổi; app không phải viết lại.

| Thời gian | Việc | Kết quả cần có |
| --- | --- | --- |
| 12/2026 | Tổng quan tài liệu, đo thử khả thi, đo chất lượng 13 tệp GGUF trên máy tính, viết app benchmark, đo RQ2 và RQ3 theo đề xuất tạm, gửi đề cương | Đề cương gửi giảng viên trước 31/12/2026 (các phần trên đã xong) |
| 1/2027 | Trao đổi với giảng viên, sửa đề cương theo góp ý; đo lại hoặc đo thêm phần bị đổi (cấu hình, ngưỡng, lặp lại RQ3) | Đề cương bản chốt |
| 2/2027 | Đo chất lượng bổ sung theo góp ý của giảng viên: mô hình khác nếu giữ (Llama-3.2, PhoGPT), nộp tập test Vi-MQA khi trang vmlu.ai dùng lại được | Bảng chất lượng RQ1 hoàn chỉnh |
| 2–3/2027 | Đo bổ sung trên điện thoại nếu cần (mô hình mới ở RQ1, cắm củ sạc nhanh, máy thứ hai nếu giảng viên yêu cầu) | Bộ số liệu RQ2, RQ3 hoàn chỉnh |
| 4/2027 | Phân tích, vẽ biểu đồ, viết khoá luận | Bản thảo khoá luận |
| 5/2027 | Bảo vệ, rút gọn thành bài báo | Khoá luận hoàn chỉnh, bản thảo bài báo |

## Đóng góp dự kiến và điểm cần góp ý

Đóng góp dự kiến:

- App benchmark mã nguồn mở, đo được tốc độ, RAM, năng lượng và nhiệt trên máy Android không root (đã viết và dùng để đo RQ2, RQ3).
- Bộ số liệu đo trên máy cấu hình thấp (CPU không có lệnh dot product) với tác vụ tiếng Việt, có ghi trạng thái sạc và đo trong app ở tiền cảnh.
- Số liệu ảnh hưởng của từng mức nén (2–8 bit) lên chất lượng tiếng Việt, so từng câu với bản không nén.
- Khuyến nghị chọn mô hình và mức nén cho loại máy này.

Cần giảng viên góp ý:

1. Phạm vi (một máy Galaxy A51, mô hình 0,5B–3B, tác vụ trắc nghiệm và đọc hiểu tiếng Việt) có phù hợp với một khoá luận không. Hiện chỉ đo Qwen2.5; có cần thêm Llama-3.2 1B, 3B hoặc PhoGPT-4B không.
2. Có nên thêm một máy giá rẻ đời mới (có lệnh dot product) để so sánh không.
3. Có cần so sánh thêm với gọi API cloud không; hiện chưa nằm trong câu hỏi nghiên cứu nào.
4. Ngưỡng dùng được cho trợ lý tương tác: đề xuất sinh ít nhất 5,6 token/giây và chờ chữ đầu không quá 10 giây với prompt 128 token (mục Cách đánh giá kết quả). Ngưỡng tốc độ giả định đọc một tiếng Việt nhanh ngang một từ tiếng Anh; cách đặt ngưỡng này có phù hợp không.
5. Dùng VIMQA thay Vi-SQuAD cho phần đọc hiểu, với F1 câu cụm từ làm số chính, có được không.
6. Với khoảng 1.000 câu mỗi bộ, chênh lệch dưới khoảng 2 điểm không phát hiện được. Nên viết "không phát hiện giảm" hay đặt trước một ngưỡng chấp nhận (ví dụ ±3 điểm) để kết luận hai bản tương đương.
7. Mức nén đo trên điện thoại: đã đo theo đề xuất RQ2 cho 0,5B Q4_K_M; 1,5B Q4_0, Q4_K_M, Q5_K_M, Q8_0; 3B Q4_0, và RQ3 cho 1,5B Q4_0, Q8_0, 3B Q4_0; bỏ Q3_K_M vì giảm chất lượng mà khó nhanh hơn Q4_0. Có cần đổi hoặc thêm cấu hình nào không.
8. Dữ liệu VMLU: điều khoản chưa ghi rõ (mục Licenses trong README ghi "TBU"); hiện chỉ dùng để chấm điểm, không phân phối lại, có trích dẫn bài 12. Vi-MQA đang chấm trên dev + valid vì chưa nộp được tập test.
9. Vi-MQA chạy trên CPU, VIMQA chạy trên GPU của máy tính cho nhanh; mỗi bộ chỉ so các mô hình chạy cùng phần cứng. Cách làm này có chấp nhận được không.
10. RQ2 báo hai bảng (dùng liên tục và cho máy nghỉ), kết luận lấy theo bảng dùng liên tục; RQ3 mỗi cấu hình mới chạy 1 lần 20 phút. Cách báo này có ổn không, và có cần lặp lại RQ3 hoặc chạy lâu hơn không. Năng lượng lấy từ bộ đếm dòng của máy, không có máy đo điện ngoài.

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
17. Le và cộng sự (2022). VIMQA: A Vietnamese Dataset for Advanced Reasoning and Explainable Multi-hop Question Answering. LREC 2022. Dữ liệu: [nguyenlab/vimqa](https://huggingface.co/datasets/nguyenlab/vimqa) trên Hugging Face, giấy phép CC BY-NC-SA 4.0.
18. Brysbaert (2019). [How many words do we read per minute? A review and meta-analysis of reading rate](https://doi.org/10.1016/j.jml.2019.104047). Journal of Memory and Language, 109, 104047.
19. Nielsen (1993). Usability Engineering, chương 5: giới hạn thời gian phản hồi 0,1, 1 và 10 giây, dựa trên Miller (1968). Tóm tắt: [Response Times: The 3 Important Limits](https://www.nngroup.com/alertbox/response-times.html).
