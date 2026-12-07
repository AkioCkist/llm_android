"""Soạn prompt cố định cho app benchmark: đúng 128 và 512 token với tokenizer Qwen2.5.

Prompt = chat template của Qwen2.5 (lời dặn hệ thống + yêu cầu tóm tắt) + đầu bài Wikipedia tiếng Việt,
cắt sao cho cả prompt (kể cả token đặc biệt) ra đúng số token mục tiêu. Đếm bằng llama-tokenize
(llama.cpp b13004, cùng commit với app), cùng cách app tách token: không thêm BOS, có tách token đặc biệt.

    python -X utf8 bench/make_prompts.py --wiki halong.json --out <thư mục> \
        --tokenize C:/Users/doubl/dev/llama-bin/b13004-cpu-x64/llama-tokenize.exe \
        --model C:/Users/doubl/dev/models/qwen2.5-0.5b-instruct-q4_k_m.gguf

halong.json lấy bằng lệnh curl ghi trong bench/android/prompts/NGUON.md.
"""
import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

HEAD = ("<|im_start|>system\nBạn là trợ lý AI hữu ích, trả lời bằng tiếng Việt.<|im_end|>\n"
        "<|im_start|>user\nTóm tắt đoạn văn sau trong khoảng 100 chữ.\n\n")
TAIL = "<|im_end|>\n<|im_start|>assistant\n"
TARGETS = (128, 512)


def clean(extract: str) -> str:
    # Bỏ dòng tiêu đề mục (dòng ngắn không có dấu chấm), gộp đoạn bằng một dấu xuống dòng.
    paras = [p.strip() for p in extract.split("\n") if p.strip()]
    paras = [p for p in paras if len(p) > 60 or p.endswith(".")]
    return "\n".join(paras)


def count(tok: str, model: str, text: str) -> int:
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".txt", delete=False) as f:
        f.write(text)
        name = f.name
    out = subprocess.run([tok, "-m", model, "-f", name, "--ids", "--log-disable"],
                         capture_output=True, text=True, encoding="utf-8").stdout
    Path(name).unlink()
    ids = re.findall(r"\[([0-9, ]*)\]", out)[-1]
    return len([x for x in ids.split(",") if x.strip()])


def build(passage: str, n_chars: int) -> str:
    return HEAD + passage[:n_chars].rstrip() + TAIL


def fit(tok, model, passage, target):
    lo, hi = 1, len(passage)
    while lo < hi:  # số ký tự lớn nhất mà prompt còn <= target token
        mid = (lo + hi + 1) // 2
        if count(tok, model, build(passage, mid)) <= target:
            lo = mid
        else:
            hi = mid - 1
    # Lùi dần từng ký tự tới khi ra đúng target (cắt giữa từ có thể làm số token nhảy).
    for n in range(lo, max(lo - 200, 1), -1):
        text = build(passage, n)
        if count(tok, model, text) == target:
            return text
    raise SystemExit(f"Không cắt được đúng {target} token")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wiki", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tokenize", required=True)
    ap.add_argument("--model", required=True)
    a = ap.parse_args()
    page = json.load(open(a.wiki, encoding="utf-8"))["query"]["pages"][0]
    passage = clean(page["extract"])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for t in TARGETS:
        text = fit(a.tokenize, a.model, passage, t)
        (out / f"vi-{t}.txt").write_text(text, encoding="utf-8", newline="\n")
        print(f"vi-{t}.txt: {count(a.tokenize, a.model, text)} token, {len(text)} ký tự")
    rev = page["revisions"][0]
    print(f"Nguồn: {page['title']}, revid {rev['revid']}, {rev['timestamp']}")


if __name__ == "__main__":
    main()
