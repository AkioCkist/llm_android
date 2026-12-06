"""Vẽ hình chất lượng theo mức nén (SVG, chỉ dùng thư viện chuẩn Python; máy không có matplotlib).

Đọc bảng từng mô hình do bench/vmlu_compare.py và bench/vimqa_eval.py --compare tạo:
- bench/results/vmlu-mqa-devvalid-models.csv  -> figures/vmlu-mqa-devvalid-accuracy.svg
- bench/results/vimqa-test-cuda-models.csv    -> figures/vimqa-test-f1.svg
  (bản chạy GPU; nếu chưa có thì dùng vimqa-test-models.csv của bản chạy CPU)
Trục ngang: dung lượng tệp GGUF (GB, thang log); trục dọc: độ chính xác (Vi-MQA) hoặc F1 (VIMQA).
Mỗi cỡ mô hình một màu, các điểm nối theo dung lượng; thanh sai số là khoảng tin cậy 95%
(Wilson cho độ chính xác, bootstrap cho F1). Điểm FP16 vẽ rỗng ruột. Nhãn ghi mức nén.
Tệp SVG mở được bằng trình duyệt, chèn được vào Word/LibreOffice/LaTeX (qua Inkscape).

Ví dụ: python -I -X utf8 bench/quality_figures.py
"""

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
OUT = RES / "figures"
# Bảng màu phân biệt được khi in đen trắng và với người mù màu (Okabe–Ito)
COLORS = {"0.5b": "#E69F00", "1.5b": "#0072B2", "3b": "#009E73"}
SIZE_NAME = {"0.5b": "0,5B", "1.5b": "1,5B", "3b": "3B"}
# dung lượng tệp (byte) theo Hugging Face, dùng khi bảng không có cột file_gb
HF_BYTES = {
    ("0.5b", "fp16"): 1266425696, ("0.5b", "q4_k_m"): 491400032,
    ("1.5b", "fp16"): 3560416288, ("1.5b", "q8_0"): 1894532128, ("1.5b", "q6_k"): 1464178720,
    ("1.5b", "q5_k_m"): 1285494304, ("1.5b", "q4_k_m"): 1117320736, ("1.5b", "q4_0"): 1066227232,
    ("1.5b", "q3_k_m"): 924455968, ("1.5b", "q2_k"): 752880160,
    ("3b", "fp16"): 3980517664 + 2820129120, ("3b", "q4_k_m"): 2104932768, ("3b", "q4_0"): 1997879712,
}


def vi_num(x: float, nd: int = 0) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


def load(path: Path, y: str, lo: str, hi: str) -> list[dict]:
    pts = []
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            gb = float(r["file_gb"]) if r.get("file_gb") else HF_BYTES.get((r["size"], r["quant"]), 0) / 1e9
            if not gb:
                continue
            pts.append({"size": r["size"], "quant": r["quant"], "gb": gb, "y": float(r[y]),
                        "lo": float(r[lo]), "hi": float(r[hi])})
    return pts


def plot(pts: list[dict], ylabel: str, title: str, out: Path) -> None:
    W, H = 760, 470
    L, R, T, B = 70, 150, 50, 60
    xs = [p["gb"] for p in pts]
    xmin, xmax = math.log10(min(xs) * 0.8), math.log10(max(xs) * 1.25)
    ymin = math.floor((min(p["lo"] for p in pts) - 2) / 5) * 5
    ymax = math.ceil((max(p["hi"] for p in pts) + 2) / 5) * 5
    X = lambda gb: L + (math.log10(gb) - xmin) / (xmax - xmin) * (W - L - R)
    Y = lambda v: T + (ymax - v) / (ymax - ymin) * (H - T - B)
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
         'font-family="Be Vietnam Pro, Segoe UI, Arial, sans-serif" font-size="12">',
         f'<rect width="{W}" height="{H}" fill="#ffffff"/>',
         f'<text x="{L}" y="28" font-size="15" font-weight="bold" fill="#222">{title}</text>']
    for v in range(int(ymin), int(ymax) + 1, 5):
        s.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="#e5e5e5"/>')
        s.append(f'<text x="{L - 8}" y="{Y(v) + 4:.1f}" text-anchor="end" fill="#555">{v}</text>')
    for gb in (0.5, 0.75, 1, 1.5, 2, 3, 4, 5, 7):
        if xmin <= math.log10(gb) <= xmax:
            s.append(f'<line x1="{X(gb):.1f}" x2="{X(gb):.1f}" y1="{T}" y2="{H - B}" stroke="#f0f0f0"/>')
            s.append(f'<text x="{X(gb):.1f}" y="{H - B + 18}" text-anchor="middle" fill="#555">{vi_num(gb, 2 if gb == 0.75 else (1 if gb % 1 else 0))}</text>')
    s.append(f'<rect x="{L}" y="{T}" width="{W - L - R}" height="{H - T - B}" fill="none" stroke="#999"/>')
    s.append(f'<text x="{(L + W - R) / 2}" y="{H - 18}" text-anchor="middle" fill="#333">Dung lượng tệp GGUF (GB, thang log)</text>')
    s.append(f'<text transform="translate(20,{(T + H - B) / 2}) rotate(-90)" text-anchor="middle" fill="#333">{ylabel}</text>')
    sizes = sorted({p["size"] for p in pts}, key=lambda z: float(z[:-1]))
    for k, size in enumerate(sizes):
        c = COLORS.get(size, "#666")
        ps = sorted((p for p in pts if p["size"] == size), key=lambda p: p["gb"])
        if len(ps) > 1:
            s.append('<polyline fill="none" stroke="{}" stroke-width="1.5" points="{}"/>'.format(
                c, " ".join(f"{X(p['gb']):.1f},{Y(p['y']):.1f}" for p in ps)))
        for j, p in enumerate(ps):
            x = X(p["gb"])
            s.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{Y(p["lo"]):.1f}" y2="{Y(p["hi"]):.1f}" stroke="{c}" stroke-width="1.2"/>')
            for yy in (p["lo"], p["hi"]):
                s.append(f'<line x1="{x - 4:.1f}" x2="{x + 4:.1f}" y1="{Y(yy):.1f}" y2="{Y(yy):.1f}" stroke="{c}" stroke-width="1.2"/>')
            fill = "#ffffff" if p["quant"] == "fp16" else c
            s.append(f'<circle cx="{x:.1f}" cy="{Y(p["y"]):.1f}" r="4.5" fill="{fill}" stroke="{c}" stroke-width="2"/>')
            # nhãn so le trên/dưới điểm để các mức nén có dung lượng gần nhau không đè lên nhau
            ly_ = Y(p["y"]) - 9 if j % 2 == 0 else Y(p["y"]) + 17
            s.append(f'<text x="{x + 6:.1f}" y="{ly_:.1f}" font-size="10" fill="{c}" stroke="#ffffff" '
                     f'stroke-width="3" paint-order="stroke">{p["quant"].upper()}</text>')
        ly = T + 20 + 22 * k
        s.append(f'<circle cx="{W - R + 22}" cy="{ly}" r="5" fill="{c}"/>')
        s.append(f'<text x="{W - R + 34}" y="{ly + 4}" fill="#222">Qwen2.5-{SIZE_NAME.get(size, size)}</text>')
    ly = T + 20 + 22 * len(sizes) + 8
    s.append(f'<circle cx="{W - R + 22}" cy="{ly}" r="4.5" fill="#fff" stroke="#666" stroke-width="2"/>')
    s.append(f'<text x="{W - R + 34}" y="{ly + 4}" fill="#222">FP16 (mốc)</text>')
    s.append(f'<text x="{W - R + 14}" y="{ly + 26}" font-size="10" fill="#555">Thanh sai số:</text>')
    s.append(f'<text x="{W - R + 14}" y="{ly + 40}" font-size="10" fill="#555">KTC 95%</text>')
    s.append("</svg>")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(s) + "\n", encoding="utf-8")
    print(f"Đã ghi {out}")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    vm = RES / "vmlu-mqa-devvalid-models.csv"
    if vm.exists():
        plot(load(vm, "all_acc", "all_ci_lo", "all_ci_hi"), "Độ chính xác (%)",
             "Vi-MQA dev + valid (1.047 câu): độ chính xác theo mức nén", OUT / "vmlu-mqa-devvalid-accuracy.svg")
    # VIMQA chạy trên GPU (--backend cuda) thì dùng bảng của GPU; không trộn CPU với GPU trong một hình
    vq = RES / "vimqa-test-cuda-models.csv"
    if not vq.exists():
        vq = RES / "vimqa-test-models.csv"
    if vq.exists():
        plot(load(vq, "all_f1", "all_f1_ci_lo", "all_f1_ci_hi"), "F1 (%)",
             "VIMQA gold_only test (1.003 câu): F1 theo mức nén" + (" (chạy GPU)" if "cuda" in vq.name else ""),
             OUT / "vimqa-test-f1.svg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
