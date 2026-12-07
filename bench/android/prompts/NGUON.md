# Nguồn prompt của app benchmark

`vi-128.txt` và `vi-512.txt` là prompt cố định của app (bản trong app: `app/src/main/assets/prompts/`). Mỗi tệp là cả prompt đã áp chat template của Qwen2.5: lời dặn hệ thống, yêu cầu tóm tắt, và phần đầu bài Wikipedia tiếng Việt "Vịnh Hạ Long" cắt cho cả prompt ra đúng 128 hoặc 512 token. Đoạn văn bị cắt ngang câu ở cuối; điều này không ảnh hưởng phép đo tốc độ.

- Bài: Vịnh Hạ Long, Wikipedia tiếng Việt, https://vi.wikipedia.org/wiki/V%E1%BB%8Bnh_H%E1%BA%A1_Long
- Phiên bản: revid 75863673 (04/12/2026 06:52 UTC), lấy ngày 07/12/2026.
- Giấy phép: CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Đoạn văn được cắt bớt và bỏ dòng tiêu đề mục.
- Lấy văn bản thuần:

```bash
curl -s -A "thesis-benchmark-prompt/1.0" "https://vi.wikipedia.org/w/api.php?action=query&prop=extracts|revisions&rvprop=ids|timestamp&explaintext=1&exsectionformat=plain&titles=V%E1%BB%8Bnh%20H%E1%BA%A1%20Long&format=json&formatversion=2" -o halong.json
```

- Soạn prompt: `bench/make_prompts.py` (đếm bằng `llama-tokenize` của llama.cpp b13004, không thêm BOS, có tách token đặc biệt). Đã kiểm: cả hai tệp ra đúng 128 và 512 token với tokenizer của 0,5B Q4_K_M, 1,5B Q4_0 và 3B Q4_0.
- Bài sửa sau ngày này thì lệnh curl trả văn bản khác; muốn dựng lại đúng thì dùng chính hai tệp trong thư mục này.
