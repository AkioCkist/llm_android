# Phân tích đánh đổi và khuyến nghị chọn mô hình, mức nén

*Bản tạm của bước 14 (08/12/2026), làm trước khi giảng viên chốt các điểm 4, 6, 7 ở tab Lộ trình. Claude soạn từ số liệu đã đo, sinh viên duyệt. Mọi số trong tài liệu này do script `bench/phan_tich_khuyen_nghi.py` tính lại từ các bảng kết quả trong kho; nếu giảng viên đổi ngưỡng, chỉ cần sửa hằng số trong script rồi chạy lại.*

## 1. Dữ liệu dùng

- **Chất lượng (RQ1):** 13 tệp GGUF Qwen2.5-Instruct đo trên máy tính.
  - Trắc nghiệm Vi-MQA dev + valid: 1.047 câu, chạy CPU.
  - Đọc hiểu VIMQA test, câu trả lời bằng cụm từ: 701 câu, chạy GPU, tính F1.
  - Mỗi bản nén được so từng câu với FP16 cùng cỡ.
- **Tốc độ, năng lượng, RAM (RQ2):** 6 cấu hình, đo bằng app benchmark trên Galaxy A51 ngày 07–08/12/2026.
  - App ở tiền cảnh, máy chạy pin, 4 luồng, 10 lượt mỗi độ dài prompt.
  - Số chính là bảng A (dùng liên tục), prompt 128 token, sinh 128 token.
  - Năng lượng đã trừ công suất nền và lấy từ bộ đếm dòng của máy.
- **Nhiệt khi chạy lâu (RQ3):** 3 cấu hình, mỗi cấu hình chạy liên tục 20 phút trên pin.

Phân tích chỉ xét 6 cấu hình đã đo trên điện thoại. Các mức nén chỉ đo trên máy tính (Q2_K, Q3_K_M, Q6_K, FP16, 3B Q4_K_M) được nhắc lại ở mục 6.

## 2. Bảng tổng hợp

| Cấu hình | Vi-MQA (%) | So FP16 | F1 VIMQA (%) | So FP16 | Sinh (token/giây) | Chờ chữ đầu (giây) | Năng lượng mỗi câu trả lời (J) | RAM đỉnh (GB) |
|---|---|---|---|---|---|---|---|---|
| 0,5B Q4_K_M | 35,5 | −0,2 (đạt) | 46,1 | −3,1 (không đạt) | **16,0** | **4,4** | **36** | **0,68** |
| 1,5B Q4_0 | 48,1 | −0,3 (đạt) | 57,2 | −3,3 (không đạt) | **7,2** | **5,8** | 66 | 1,97 |
| 1,5B Q4_K_M | 48,2 | −0,2 (đạt) | 61,5 | +1,1 (đạt) | **6,2** | 12,7 | 90 | 1,32 |
| 1,5B Q5_K_M | 47,6 | −0,9 (đạt) | 59,7 | −0,8 (đạt) | 5,3 | 16,7 | 110 | 1,50 |
| 1,5B Q8_0 | 48,7 | +0,3 (đạt) | 60,4 | −0,1 (đạt) | 5,1 | **7,7** | 92 | 3,35 |
| 3B Q4_0 | 55,3 | −1,0 (sát ngưỡng) | 65,6 | −1,0 (đạt) | 3,8 | 12,3 | 123 | 3,57 |

Cách đọc bảng:
- **Cột "So FP16":** chênh lệch với FP16 cùng cỡ, tính bằng điểm %, xét theo ngưỡng tương đương ±3 điểm.
  - Đạt: cận dưới KTC 95% không thấp hơn −3.
  - Sát ngưỡng: ước lượng không thấp hơn −3, nhưng cận dưới thấp hơn.
  - Không đạt: ước lượng thấp hơn −3.
- **Chữ đậm ở cột tốc độ và chờ:** đạt ngưỡng "dùng được" đề xuất, tức sinh ≥ 5,6 token/giây và chờ ≤ 10 giây.
- **Năng lượng mỗi câu trả lời:** cả lượt (đọc prompt 128 token và sinh 128 token), đã trừ công suất nền.

![Hình 5](bench/results/figures/hinh5-sau-chi-so-tren-a51.png)

*Hình 5. Sáu chỉ số của sáu cấu hình đo trên Galaxy A51. Điểm rỗng là không đạt ngưỡng của cột đó.*

## 3. Các đánh đổi chính

### 3.1 Chất lượng: cỡ mô hình quan trọng hơn số bit, miễn là từ 4 bit trở lên

- **Từ Q5_K_M trở lên**, bản nén không kém FP16 ở cả hai bộ.
- **Ở 4 bit:**
  - Q4_K_M vẫn đạt ở cả hai bộ.
  - Q4_0 đạt ở trắc nghiệm, nhưng đọc hiểu kém FP16 3,3 điểm F1, KTC [−5,4; −1,2].
- **Cùng dung lượng khoảng 2 GB:**
  - 3B Q4_0 hơn 1,5B Q8_0 6,6 điểm Vi-MQA và 5,3 điểm F1.
  - Nghĩa là mô hình lớn nén mạnh trả lời tốt hơn mô hình nhỏ nén nhẹ.
- **Khoảng cách giữa các cỡ** (≥ 6 điểm ở cả hai bộ) lớn hơn nhiều khoảng cách giữa các mức nén từ 4 bit trở lên trong cùng một cỡ (≤ 4,4 điểm).

### 3.2 Tốc độ: sinh token gần như tỉ lệ nghịch với dung lượng tệp, đọc prompt phụ thuộc kiểu nén

- **Tốc độ sinh × dung lượng tệp** của cả 6 cấu hình nằm trong khoảng 6,8–9,6 GB/s.
  - Ví dụ: 1,5B Q4_0 là 1,07 GB × 7,2 token/giây ≈ 7,7 GB/s; 3B Q4_0 là 2,0 GB × 3,8 ≈ 7,7 GB/s.
  - Nghĩa là mỗi token sinh ra phải đọc gần hết trọng số từ bộ nhớ, nên tệp nhỏ hơn thì sinh nhanh hơn gần theo tỉ lệ.
  - Đây là giả thuyết khớp với số đo, chưa đo trực tiếp băng thông bộ nhớ.
- **Đọc prompt** lại phụ thuộc kiểu nén nhiều hơn dung lượng.
  - 1,5B Q4_0 đọc 22,0 token/giây, nhanh gấp 2,2 lần Q4_K_M (10,0) dù hai tệp gần bằng nhau.
  - Q8_0 cũng đọc nhanh (16,8). Trong các bản 1,5B, hai bản K-quant (Q4_K_M 10,0 và Q5_K_M 7,7) đọc chậm nhất.
  - Vì vậy Q4_K_M và Q5_K_M phải chờ chữ đầu 12,7–16,7 giây.
  - Lý do có thể là CPU không có lệnh dot product làm phép giải nén K-quant tốn hơn (giả thuyết).

### 3.3 Năng lượng: đi theo thời gian chạy

- **Năng lượng mỗi câu trả lời** xếp gần đúng theo thời gian một lượt:
  - 0,5B: 36 J; 1,5B Q4_0: 66 J; Q4_K_M: 90 J; Q8_0: 92 J; Q5_K_M: 110 J; 3B Q4_0: 123 J.
  - Công suất khi chạy của mọi cấu hình gần như bằng nhau (3,2–3,5 W), nên chạy lâu hơn thì tốn hơn.
- **So với 1,5B Q4_0:** 1,5B Q4_K_M tốn hơn 36%, Q8_0 tốn hơn 39%, 3B Q4_0 tốn gần gấp đôi (1,85 lần).
- **Tính cả màn hình và phần còn lại của máy (RQ3, 20 phút chạy liên tục):**
  - Mỗi 1% pin đổi được khoảng 5,7 câu trả lời với 1,5B Q4_0, 4,0 câu với Q8_0 và 2,9 câu với 3B Q4_0.
  - Pin chỉ báo theo từng 1%, nên mỗi số có thể lệch khoảng 10%.

### 3.4 RAM: Q4_0 chiếm nhiều hơn Q4_K_M

- 1,5B Q4_0 chiếm 1,97 GB lúc đỉnh, nhiều hơn Q4_K_M (1,32 GB) dù tệp gần bằng nhau.
  - Phần chênh nằm ở bộ nhớ ẩn danh (904 MB so với 199 MB).
  - Có thể llama.cpp sắp xếp lại trọng số Q4_0 thành dạng chạy nhanh trên ARM và giữ một bản trong RAM (giả thuyết).
- 1,5B Q8_0 và 3B Q4_0 chiếm 3,35–3,57 GB.
  - Trên A51 (6 GB) máy vẫn còn khoảng 2,2 GB trống.
  - Trên máy 4 GB thì gần như chắc chắn không chạy được cùng các ứng dụng khác (chưa đo).

### 3.5 Cấu hình bị lấn át

- **1,5B Q5_K_M thua 1,5B Q4_K_M ở cả 6 chỉ số.** Q4_K_M có điểm Vi-MQA và F1 cao hơn, sinh nhanh hơn, chờ ngắn hơn, tốn ít năng lượng hơn và chiếm ít RAM hơn.
  - Vì vậy Q5_K_M không có lý do để dùng trên máy này.
  - Chênh lệch chất lượng giữa hai bản nằm trong sai số đo.
- **Mọi cấu hình còn lại đều hơn những cấu hình khác ở ít nhất một mặt.** Đây đúng là một đánh đổi, không có lựa chọn tốt nhất ở mọi mặt.

## 4. Quy tắc chọn và khuyến nghị chính

Quy tắc (đề xuất, cần giảng viên duyệt):

1. **Dùng được cho trợ lý tương tác:** sinh ≥ 5,6 token/giây và chờ chữ đầu ≤ 10 giây, với prompt 128 token, đo ở bảng A (dùng liên tục).
2. **Trong các cấu hình dùng được, chọn bậc chất lượng cao nhất.**
   - Xếp theo cỡ mô hình trước: 3B > 1,5B > 0,5B.
   - Trong cùng cỡ, bản tương đương FP16 ở cả hai bộ đứng trên bản không đạt ở một bộ.
   - Không gộp hai bộ đo thành một điểm, vì chênh lệch giữa các bản 1,5B từ 4 bit trở lên phần lớn nằm trong sai số.
3. **Cùng bậc thì chọn cấu hình tốn ít năng lượng mỗi câu trả lời hơn.**

**Theo ngưỡng đề xuất, khuyến nghị là Qwen2.5-1,5B Q4_0.**
- Chỉ có hai cấu hình dùng được: 0,5B Q4_K_M và 1,5B Q4_0. Bản 1,5B ở bậc chất lượng cao hơn.
- 1,5B Q4_0:
  - sinh 7,2 token/giây và chờ 5,8 giây;
  - tốn ít năng lượng nhất trong các bản 1,5B (66 J mỗi câu trả lời);
  - trắc nghiệm ngang FP16 (48,1% so với 48,4%).
- Cái giá phải trả: đọc hiểu kém FP16 3,3 điểm F1.
- Chạy liên tục 20 phút, nó vẫn sinh 7,1 token/giây (RQ3), nên kết luận không đổi khi dùng lâu.

## 5. Khuyến nghị đổi thế nào nếu đổi ngưỡng

![Hình 6](bench/results/figures/hinh6-khuyen-nghi-theo-nguong.png)

*Hình 6. Cấu hình được khuyến nghị theo từng cặp ngưỡng tốc độ sinh và thời gian chờ.*

- **1,5B Q4_0 vẫn được chọn** khi ngưỡng chờ từ 5,8 đến dưới 12,7 giây và ngưỡng tốc độ từ trên 5,1 đến 7,2 token/giây.
  - Vùng này rộng quanh ngưỡng đề xuất (5,6 token/giây, 10 giây).
  - Kể cả khi nâng ngưỡng tốc độ lên 7 token/giây (người đọc 300 tiếng/phút), khuyến nghị vẫn là 1,5B Q4_0.
- **Nếu chấp nhận chờ từ 12,7 giây**, và ngưỡng tốc độ ≤ 6,2 token/giây, thì chọn **1,5B Q4_K_M**.
  - Đọc hiểu cao hơn Q4_0 4,4 điểm F1, ít RAM hơn 0,65 GB.
  - Đổi lại tốn năng lượng hơn 36%.
- **Nếu hạ ngưỡng tốc độ xuống ≤ 5,1 token/giây** (chữ ra chậm hơn tốc độ đọc) và ngưỡng chờ từ 7,7 giây, thì chọn **1,5B Q8_0**.
- **3B Q4_0 chỉ được chọn** khi ngưỡng tốc độ ≤ 3,8 token/giây và ngưỡng chờ ≥ 12,3 giây, tức chữ ra chậm hơn tốc độ đọc khoảng 30%.
- **Ngưỡng tốc độ trên 7,2 token/giây** thì chỉ còn 0,5B Q4_K_M. **Ngưỡng chờ dưới 4,4 giây** thì không cấu hình nào đạt.
- **Đo khi máy đã nghỉ cho nguội (bảng B):** máy nhanh hơn 2–8%. Ở ngưỡng đề xuất và các ngưỡng từ 5 đến 7 token/giây, khuyến nghị không đổi. Chỉ ở rìa vùng thì đổi (tệp `bench/results/phan-tich-do-nhay.csv`):
  - ngưỡng 4 token/giây và chờ từ 13 giây: 3B Q4_0 (4,1 token/giây khi máy nguội) thay cho 1,5B Q4_K_M;
  - ngưỡng 7,5 token/giây: 1,5B Q4_0 (7,8 token/giây khi máy nguội) thay cho 0,5B.
  - Vì máy dùng thật thường không được nghỉ giữa các câu, kết luận vẫn lấy theo bảng A.
- **Ngưỡng tương đương chất lượng (điểm 6):** không ảnh hưởng tới khuyến nghị ở ngưỡng tốc độ đề xuất, vì 1,5B Q4_0 là bản 1,5B duy nhất đạt tốc độ.
  - Nới ngưỡng lên ±4 điểm, Q4_0 chuyển từ "không đạt" sang "sát ngưỡng" ở đọc hiểu.
- **Prompt dài:** với prompt 512 token, không cấu hình nào chờ dưới 10 giây.
  - 0,5B chờ 17,7 giây, 1,5B Q4_0 chờ 24,0 giây, Q8_0 chờ 31,6 giây, các bản K-quant và 3B chờ 50–67 giây.
  - Lời dặn hệ thống và lịch sử hội thoại cần giữ ngắn.
  - Q4_0 càng có lợi, vì đọc prompt nhanh gấp đôi K-quant.

## 6. Khuyến nghị theo tình huống dùng

| Tình huống | Nên dùng | Lý do | Đổi lại |
|---|---|---|---|
| Trợ lý trò chuyện trên máy như A51 (mặc định) | **1,5B Q4_0** | Cấu hình 1,5B duy nhất đạt cả hai ngưỡng tốc độ; tốn ít pin nhất trong các bản 1,5B | Đọc hiểu kém FP16 khoảng 3 điểm F1; chiếm gần 2 GB RAM |
| Cần trả lời đúng hơn, chấp nhận chờ khoảng 13 giây | 1,5B Q4_K_M | Chất lượng như FP16 ở cả hai bộ, ít RAM nhất trong các bản 1,5B (1,3 GB) | Chờ 12,7 giây; tốn năng lượng hơn Q4_0 36% |
| Cần chất lượng như FP16 và chờ ngắn, chấp nhận chữ ra chậm hơn tốc độ đọc | 1,5B Q8_0 | Chờ 7,7 giây; đọc prompt nhanh | Sinh 5,1 token/giây; chiếm 3,35 GB RAM |
| Việc chạy nền không cần trả lời ngay (tóm tắt, phân loại, trả lời hàng loạt) | 3B Q4_0 | Chất lượng cao nhất: hơn 1,5B Q4_0 7,2 điểm Vi-MQA và 8,5 điểm F1 | Tốn năng lượng gần gấp đôi mỗi câu trả lời; chiếm 3,6 GB RAM |
| Máy yếu hơn A51 hoặc chỉ còn dưới 1 GB RAM trống | 0,5B Q4_K_M | Nhanh nhất, nhẹ nhất (0,7 GB, 36 J mỗi câu) | Trắc nghiệm chỉ 35,5%, kém 1,5B khoảng 13 điểm |

Không khuyên dùng:
- **1,5B Q5_K_M:** thua Q4_K_M ở mọi chỉ số (mục 3.5).
- **Q6_K:** chất lượng không khác Q5_K_M và Q8_0; tệp lớn hơn Q5_K_M nên dự kiến sinh chậm hơn. Không đo trên điện thoại.
- **Q3_K_M, Q2_K:** giảm chất lượng rõ. Q3_K_M kém FP16 6,0 điểm F1, Q2_K hỏng.
- **FP16:** 1,5B FP16 nặng 3,56 GB, quá lớn so với RAM trống.
- **3B Q4_K_M:** đo thử (Lần 5, khác cách đo RQ2) sinh 3,5 token/giây và chờ 25,8 giây, chậm hơn 3B Q4_0 mà chất lượng ngang nhau.

## 7. Nguyên tắc rút ra cho điện thoại ARMv8.0 không có lệnh dot product

1. **Ưu tiên Q4_0 khi cần phản hồi nhanh.** Nó đọc prompt nhanh gấp đôi K-quant cùng dung lượng và sinh nhanh nhất trong cùng cỡ.
2. **Không cần nén nhẹ hơn 4–5 bit.** Từ Q5_K_M trở lên chất lượng không tăng, còn tốc độ giảm gần theo dung lượng tệp.
3. **Muốn chất lượng cao hơn, tăng cỡ mô hình chứ đừng tăng số bit.** 3B Q4_0 hơn 1,5B Q8_0 cùng dung lượng 6,6 điểm Vi-MQA. Nhưng trên A51, 3B chỉ hợp với việc không cần trả lời ngay.
4. **Thời gian chờ chữ đầu là giới hạn chính**, nhất là khi prompt dài. Tốc độ sinh của 1,5B Q4_0 vẫn còn dư so với ngưỡng (7,2 so với 5,6), còn thời gian chờ đã vượt xa 10 giây khi prompt dài 512 token (24 giây).
5. **Nhiệt không phải vấn đề lớn trên máy này.** Chạy liên tục 20 phút, tốc độ chỉ giảm 2–6%. Ngược hẳn điện thoại cao cấp ở bài 2 và 6, nơi tốc độ giảm gần một nửa.

## 8. Giới hạn của phân tích

- **Một máy, một họ mô hình.** Chỉ đo Galaxy A51 và Qwen2.5. Nguyên tắc ở mục 7 chỉ chắc cho CPU cùng loại.
- **Chất lượng đo trên máy tính.** Kiểm tra 50 câu × 5 tệp chạy ngay trên A51 trùng máy tính 94,8% số câu.
- **Kết luận "Q4_0 kém ở đọc hiểu" dựa trên một bộ dữ liệu có nhãn sai** (VIMQA). Trên trắc nghiệm, Q4_0 không kém.
- **Năng lượng lấy từ bộ đếm dòng của máy**, có thể lệch khoảng 4%. Số câu mỗi 1% pin có thể lệch khoảng 10%.
- **RQ3 mỗi cấu hình mới chạy 1 lần.**
- **Ngưỡng và quy tắc chọn chưa được duyệt:** ngưỡng tốc độ, ngưỡng tương đương ±3 điểm và quy tắc xếp bậc chất lượng đều là đề xuất. Mục 5 cho thấy khuyến nghị chính không đổi trong một vùng ngưỡng khá rộng.
- **Các giải thích sau mới là giả thuyết, chưa kiểm chứng:**
  - băng thông bộ nhớ giới hạn tốc độ sinh;
  - K-quant đọc prompt chậm;
  - Q4_0 chiếm thêm RAM.

## 9. Việc còn lại

- **Khi giảng viên trả lời:** sửa hằng số trong `bench/phan_tich_khuyen_nghi.py` rồi chạy lại. Bảng, Hình 5, Hình 6 và tệp độ nhạy sẽ tự cập nhật. Các điểm liên quan là 4 (ngưỡng tốc độ), 6 (ngưỡng tương đương), 7 (mức nén) và 1 (thêm mô hình khác).
- **Nếu thêm mô hình hoặc máy khác** (điểm 1, 2), đo theo cùng quy trình rồi thêm vào bảng.
- **Khi viết khoá luận:** tài liệu này là khung cho chương kết quả và khuyến nghị.

Chạy lại:

```
python -X utf8 bench/phan_tich_khuyen_nghi.py
```
