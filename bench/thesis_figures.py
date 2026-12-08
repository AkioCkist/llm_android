"""Vẽ các hình trình bày kết quả chất lượng (RQ1) cho đề cương và khoá luận, bằng matplotlib.

Chỉ đọc các bảng kết quả đã có trong kho, không chạy mô hình:
- results/vmlu-mqa-devvalid-models.csv, -compare.csv      Vi-MQA dev + valid (1.047 câu, CPU)
- results/vimqa-test-cuda-models.csv, -compare.csv        VIMQA test (1.003 câu, GPU)
- results/vimqa-test-cuda-*/answers.jsonl, *-yn-co-only-*, *-yn-sai-only-*   câu có/không theo 3 lời dặn
- results/vimqa-yesno-probe-cuda-dung-*/summary.json      AUC câu có/không
- results/rq2-tong-hop-rq2.csv                            RQ2 bảng A: tốc độ trong app benchmark trên Galaxy A51 (chạy pin)

Hình (PNG 200 dpi để chèn Google Docs/Word, SVG để in, web/*.png 112 dpi cho Google Sheets), ghi vào results/figures/:
  1 hinh1-chat-luong-theo-dung-luong   điểm theo dung lượng tệp: Vi-MQA và VIMQA F1 câu cụm từ
  2 hinh2-chenh-lech-so-voi-fp16       chênh lệch so với FP16 cùng cỡ, KTC 95% bootstrap ghép cặp
  3 hinh3-cau-co-khong                 câu có/không: độ nhạy lời dặn, độ lệch, AUC
  4 hinh4-a51-toc-do-va-chat-luong     tốc độ sinh token trên A51 so với chất lượng

Cần matplotlib (pip install --user matplotlib). Chạy KHÔNG có -I (cờ -I bỏ qua gói cài --user):
  python -X utf8 bench/thesis_figures.py
"""

import csv
import glob
import json
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

ROOT = Path(__file__).resolve().parent
RES = ROOT / "results"
OUT = RES / "figures"

# Okabe–Ito: phân biệt được với người mù màu và khi in đen trắng (đã kiểm tra bằng bộ kiểm tra bảng màu)
COLORS = {"0.5b": "#E69F00", "1.5b": "#0072B2", "3b": "#009E73"}
SIZE_NAME = {"0.5b": "0,5B", "1.5b": "1,5B", "3b": "3B"}
QUANT_ORDER = ["fp16", "q8_0", "q6_k", "q5_k_m", "q4_k_m", "q4_0", "q3_k_m", "q2_k"]
INK, MUTED, GRID = "#222222", "#666666", "#E6E6E6"
SOURCE_VIMQA = "VIMQA test, 701 câu trả lời bằng cụm từ, chạy GPU"
SOURCE_VMLU = "Vi-MQA v1.5 dev + valid, 1.047 câu, chạy CPU"

plt.rcParams.update({
    "font.family": ["Segoe UI", "DejaVu Sans"], "font.size": 9.5, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.labelcolor": INK,
    "axes.edgecolor": "#999999", "axes.linewidth": 0.8, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "xtick.color": MUTED, "ytick.color": MUTED, "text.color": INK, "legend.frameon": False,
    "figure.dpi": 100, "savefig.dpi": 200, "savefig.bbox": "tight", "svg.fonttype": "none",
})


def vi(x: float, nd: int = 1, sign: bool = False) -> str:
    """Số kiểu Việt (dấu phẩy thập phân, dấu trừ thật), làm tròn nửa lên như trong sheet và đề cương."""
    q = Decimal(repr(round(float(x), 6))).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)
    if q == 0:
        q = abs(q)
    s = f"{q:+f}" if sign else f"{q:f}"
    return s.replace("-", "−").replace(".", ",")


def qname(q: str) -> str:
    return "FP16" if q == "fp16" else q.upper()


def label(size: str, quant: str) -> str:
    return f"{SIZE_NAME[size]} {qname(quant)}"


def read_csv(name: str) -> list[dict]:
    with (RES / name).open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def sort_key(r: dict) -> tuple:
    return float(r["size"][:-1]), QUANT_ORDER.index(r["quant"])


WEB_DPI = 112  # bản cho Google Sheets: rộng ~1.250–1.350 px, hiện đúng 1:1 bằng =IMAGE(url; 4; cao; rộng)


def save(fig, name: str) -> None:
    (OUT / "web").mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(OUT / f"{name}.{ext}", facecolor="white")
    # Sheets thu nhỏ ảnh lớn rất mờ, nên có thêm bản đúng cỡ hiển thị để không phải co giãn
    fig.savefig(OUT / "web" / f"{name}.png", facecolor="white", dpi=WEB_DPI)
    plt.close(fig)
    print(f"Đã ghi {OUT / name}.png/.svg và web/{name}.png")


def note(fig, text: str, y: float = -0.01) -> None:
    fig.text(0.01, y, text, fontsize=8, color=MUTED, ha="left", va="top", wrap=True)


def size_legend(ax, loc="lower right", fp16=True):
    h = [Line2D([], [], marker="o", ls="-", color=COLORS[s], ms=6, lw=1.5, label=f"Qwen2.5-{SIZE_NAME[s]}")
         for s in ("0.5b", "1.5b", "3b")]
    if fp16:
        h.append(Line2D([], [], marker="o", ls="", mfc="white", mec=MUTED, mew=1.6, ms=6, label="FP16 (mốc)"))
    ax.legend(handles=h, loc=loc, fontsize=8.5, handlelength=1.6)


# ---------- Hình 1: điểm theo dung lượng tệp ----------
# Vị trí nhãn (dx, dy, điểm in) cho các mức nén có dung lượng gần nhau; nhãn xa điểm có đường dẫn mảnh
OFFSETS = {
    "vmlu": {("1.5b", "q3_k_m"): (-30, -6), ("1.5b", "q4_0"): (-26, 30), ("1.5b", "q4_k_m"): (-4, -34),
             ("1.5b", "q5_k_m"): (6, 32), ("1.5b", "q6_k"): (14, -32), ("1.5b", "q8_0"): (24, -28),
             ("1.5b", "q2_k"): (8, -8), ("3b", "q4_0"): (-36, 2), ("3b", "q4_k_m"): (10, 28)},
    "vimqa": {("1.5b", "q3_k_m"): (-32, 0), ("1.5b", "q4_0"): (-30, 18), ("1.5b", "q4_k_m"): (-22, 34),
              ("1.5b", "q5_k_m"): (8, -26), ("1.5b", "q6_k"): (6, 28), ("1.5b", "q8_0"): (10, -26),
              ("1.5b", "q2_k"): (8, -8), ("3b", "q4_0"): (-26, 24), ("3b", "q4_k_m"): (14, 22),
              ("0.5b", "fp16"): (8, -9)},
}

def panel_quality(ax, rows, key, ycol, lo, hi, title, ylabel):
    for size in ("0.5b", "1.5b", "3b"):
        c = COLORS[size]
        rs = sorted((r for r in rows if r["size"] == size), key=lambda r: float(r["gb"]))
        xs = [float(r["gb"]) for r in rs]
        ys = [float(r[ycol]) for r in rs]
        ax.plot(xs, ys, color=c, lw=1.5, zorder=2)
        for r, x, y in zip(rs, xs, ys):
            ax.errorbar(x, y, yerr=[[y - float(r[lo])], [float(r[hi]) - y]], color=c, lw=1.1, capsize=3, zorder=2)
            fp = r["quant"] == "fp16"
            ax.plot(x, y, "o", ms=6.5, mfc="white" if fp else c, mec=c, mew=1.8, zorder=3)
            dx, dy = OFFSETS[key].get((size, r["quant"]), (6, 6))
            far = abs(dx) > 12 or abs(dy) > 12
            ax.annotate(qname(r["quant"]), (x, y), xytext=(dx, dy), textcoords="offset points", fontsize=7.5,
                        color=INK, ha="center" if far else ("left" if dx >= 0 else "right"), va="center",
                        zorder=4, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9),
                        arrowprops=dict(arrowstyle="-", color="#9A9A9A", lw=0.7, shrinkA=1, shrinkB=5)
                        if far else None)
    ax.set_xscale("log")
    ticks = [0.5, 0.75, 1, 1.5, 2, 3, 4, 5, 7]
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: vi(v, 2 if v == 0.75 else (1 if v % 1 else 0))))
    ax.set_xlim(0.42, 8.5)
    ax.set_xlabel("Dung lượng tệp GGUF (GB, thang log)")
    ax.set_ylabel(ylabel)
    ax.set_title(title)


def fig1():
    vm = read_csv("vmlu-mqa-devvalid-models.csv")
    for r in vm:
        r["gb"] = r["file_gb"]
    vq = read_csv("vimqa-test-cuda-models.csv")
    gb = {(r["size"], r["quant"]): r["file_gb"] for r in vm}
    for r in vq:
        r["gb"] = gb[(r["size"], r["quant"])]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4))
    panel_quality(axes[0], vm, "vmlu", "all_acc", "all_ci_lo", "all_ci_hi",
                  "a) Trắc nghiệm kiến thức Vi-MQA", "Độ chính xác (%)")
    panel_quality(axes[1], vq, "vimqa", "span_f1", "span_f1_ci_lo", "span_f1_ci_hi",
                  "b) Đọc hiểu VIMQA, câu trả lời bằng cụm từ", "F1 (%)")
    axes[0].set_ylim(30, 62)
    axes[1].set_ylim(20, 72)
    size_legend(axes[1])
    fig.suptitle("Chất lượng tiếng Việt theo dung lượng tệp và mức nén (Qwen2.5-Instruct, llama.cpp b13004)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", y=1.02)
    note(fig, f"Thanh sai số: khoảng tin cậy 95% (Wilson cho độ chính xác, bootstrap cho F1). Điểm rỗng: bản FP16 "
              f"không nén. a) {SOURCE_VMLU}. b) {SOURCE_VIMQA}.")
    fig.tight_layout()
    save(fig, "hinh1-chat-luong-theo-dung-luong")


# ---------- Hình 2: chênh lệch so với FP16 ----------
def fig2():
    vm = {(r["size"], r["quant"]): r for r in read_csv("vmlu-mqa-devvalid-compare.csv") if r["group"] == "Tất cả"}
    vq = {(r["size"], r["quant"]): r for r in read_csv("vimqa-test-cuda-compare.csv") if r["group"] == "Cụm từ"}
    keys = sorted(vm, key=lambda k: (float(k[0][:-1]), QUANT_ORDER.index(k[1])))
    XMIN, XMAX = -16, 6
    fig, axes = plt.subplots(1, 2, figsize=(11, 5.6), sharey=True)
    specs = [(axes[0], vm, "diff_pp", "ci95_lo_pp", "ci95_hi_pp", "a) Vi-MQA: chênh lệch độ chính xác"),
             (axes[1], vq, "f1_diff_pp", "f1_ci95_lo_pp", "f1_ci95_hi_pp", "b) VIMQA câu cụm từ: chênh lệch F1")]
    ys = list(range(len(keys)))[::-1]
    for ax, tab, d, lo, hi, title in specs:
        ax.axvline(0, color="#444444", lw=1)
        for k, y in zip(keys, ys):
            r = tab[k]
            v, a, b = float(r[d]), float(r[lo]), float(r[hi])
            if "quant_only_correct" in r:  # Vi-MQA: tính lại chênh lệch đúng từ số câu
                v = 100 * (int(r["quant_only_correct"]) - int(r["fp16_only_correct"])) / int(r["n"])
            c = COLORS[k[0]]
            sig = b < 0 or a > 0
            a_c, b_c, v_c = max(a, XMIN), min(b, XMAX), min(max(v, XMIN), XMAX)
            ax.plot([a_c, b_c], [y, y], color=c, lw=2.2, solid_capstyle="butt")
            if v < XMIN:  # ngoài khung: vẽ mũi tên ở mép trái
                ax.annotate("", xy=(XMIN, y), xytext=(XMIN + 1.6, y),
                            arrowprops=dict(arrowstyle="-|>", color=c, lw=2.2, mutation_scale=12))
            else:
                ax.plot(v_c, y, "o", ms=7, mfc=c if sig else "white", mec=c, mew=1.8, zorder=3)
            txt = f"{vi(v, 1, True)}  [{vi(a, 1, True)}; {vi(b, 1, True)}]"
            ax.text(XMAX + 0.3, y, txt, va="center", ha="left", fontsize=8, color=INK if sig else MUTED,
                    fontweight="bold" if sig else "normal")
        ax.set_xlim(XMIN, XMAX)
        ax.set_title(title, pad=10)
        ax.set_xlabel("Bản nén − FP16 cùng cỡ (điểm %)")
        ax.grid(axis="y", visible=False)
    axes[0].set_yticks(ys, [label(*k) for k in keys])
    axes[0].set_ylim(-0.7, len(keys) - 0.3)
    # vạch ngăn giữa các cỡ mô hình
    bounds = [i for i in range(1, len(keys)) if keys[i][0] != keys[i - 1][0]]
    for ax in axes:
        for i in bounds:
            ax.axhline(ys[i] + 0.5, color=GRID, lw=1)
    h = [Line2D([], [], marker="o", ls="", mfc=MUTED, mec=MUTED, ms=6.5, label="KTC 95% không chứa 0"),
         Line2D([], [], marker="o", ls="", mfc="white", mec=MUTED, mew=1.6, ms=6.5, label="KTC 95% chứa 0")]
    axes[1].legend(handles=h, loc="lower left", fontsize=8.5)
    fig.suptitle("Nén làm điểm giảm bao nhiêu so với bản không nén (FP16) cùng cỡ",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", y=1.01)
    note(fig, "Điểm: chênh lệch trung bình; đoạn thẳng và số trong ngoặc: khoảng tin cậy 95% bootstrap ghép cặp "
              "10.000 lần (so từng câu, seed 2026). Mũi tên: giá trị nằm ngoài khung (1,5B Q2_K ở VIMQA). "
              "Q3_K_M ở Vi-MQA không còn ý nghĩa sau hiệu chỉnh Holm cho 7 mức nén (p = 0,107). "
              f"a) {SOURCE_VMLU}. b) {SOURCE_VIMQA}.")
    fig.tight_layout(w_pad=9)
    save(fig, "hinh2-chenh-lech-so-voi-fp16")


# ---------- Hình 3: câu có/không ----------
def model_key(name: str):
    for s in ("0.5b", "1.5b", "3b"):
        if f"qwen2.5-{s}-" in name:
            q = name.split(f"qwen2.5-{s}-instruct-")[1].split("-")[0].removesuffix(".gguf")
            return s, q
    return None


def load_answers(pattern: str) -> dict:
    out = {}
    for d in glob.glob(str(RES / pattern)):
        k = model_key(Path(d).name)
        if k:
            out[k] = {json.loads(l)["id"]: json.loads(l) for l in open(Path(d) / "answers.jsonl", encoding="utf-8")}
    return out


def fig3():
    probe_dir = sorted(glob.glob(str(RES / "vimqa-yesno-probe-cuda-dung-*")))[-1]
    probe = json.loads(Path(probe_dir, "summary.json").read_text(encoding="utf-8"))["results"]
    probe = {model_key(m): v for m, v in probe.items()}
    ids = [json.loads(l)["id"] for l in open(Path(probe_dir, "qwen2.5-1.5b-instruct-fp16.jsonl"), encoding="utf-8")]
    gold_yes = [json.loads(l)["gold"] == "yes" for l in open(Path(probe_dir, "qwen2.5-1.5b-instruct-fp16.jsonl"),
                                                             encoding="utf-8")]
    base = 100 * sum(gold_yes) / len(gold_yes)
    runs = {"dung": load_answers("vimqa-test-cuda-qwen2.5-*"), "co": load_answers("vimqa-test-cuda-yn-co-only-*"),
            "sai": load_answers("vimqa-test-cuda-yn-sai-only-*")}
    keys = sorted(probe, key=lambda k: (float(k[0][:-1]), QUANT_ORDER.index(k[1])))
    ys = list(range(len(keys)))[::-1]
    fig, axes = plt.subplots(1, 3, figsize=(12, 5.4), sharey=True, gridspec_kw={"width_ratios": [1.25, 1, 1]})
    # a) độ chính xác theo 3 lời dặn
    ax = axes[0]
    marks = {"dung": ("o", "\"đúng\" / \"không\" (chính)"), "co": ("s", "\"có\" / \"không\""),
             "sai": ("^", "\"đúng\" / \"sai\"")}
    for k, y in zip(keys, ys):
        vals = [100 * sum(runs[v][k][i]["em"] for i in ids) / len(ids) for v in marks]
        ax.plot([min(vals), max(vals)], [y, y], color=COLORS[k[0]], lw=1.2, alpha=0.6)
        for (v, (m, _)), val in zip(marks.items(), vals):
            ax.plot(val, y, m, ms=6.5, mfc=COLORS[k[0]] if v == "dung" else "white", mec=COLORS[k[0]], mew=1.5)
    ax.axvline(base, color="#444444", ls="--", lw=1)
    ax.text(base, len(keys) - 0.45, f" luôn trả lời \"đúng\": {vi(base)}%", fontsize=7.5, color=MUTED, va="bottom")
    ax.set_xlim(0, 100)
    ax.set_xlabel("Độ chính xác câu có/không (%)")
    ax.set_title("a) Đổi lời dặn, điểm đổi theo")
    ax.legend(handles=[Line2D([], [], marker=m, ls="", mfc=MUTED if v == "dung" else "white", mec=MUTED, mew=1.5,
                              ms=6.5, label=t) for v, (m, t) in marks.items()],
              loc="upper left", fontsize=7.8, title="Lời dặn", title_fontsize=8)
    # b) tỉ lệ trả lời "đúng" với lời dặn chính
    ax = axes[1]
    for k, y in zip(keys, ys):
        rate = 100 * sum(runs["dung"][k][i]["pred"] == "đúng" for i in ids) / len(ids)
        ax.barh(y, rate, height=0.6, color=COLORS[k[0]])
        ax.text((max(rate, base) if abs(rate - base) < 5 else rate) + 1.5, y, vi(rate, 0), va="center", fontsize=7.5, color=INK)
    ax.axvline(base, color="#444444", ls="--", lw=1)
    ax.text(base, len(keys) - 0.45, " tỉ lệ đáp án \"đúng\"", fontsize=7.5, color=MUTED, va="bottom")
    ax.set_xlim(0, 108)
    ax.set_xlabel("Số câu mô hình trả lời \"đúng\" (%)")
    ax.set_title("b) Mỗi mô hình nghiêng một phía")
    ax.grid(axis="y", visible=False)
    # c) AUC
    ax = axes[2]
    for k, y in zip(keys, ys):
        p = probe[k]
        ax.plot(p["auc_ci"], [y, y], color=COLORS[k[0]], lw=2.2, solid_capstyle="butt")
        ax.plot(p["auc"], y, "o", ms=7, mfc=COLORS[k[0]], mec=COLORS[k[0]])
        ax.text(1.005, y, vi(p["auc"], 2), va="center", fontsize=7.5, color=INK, transform=ax.get_yaxis_transform())
    ax.axvline(0.5, color="#444444", ls="--", lw=1)
    ax.text(0.5, len(keys) - 0.45, " đoán mò", fontsize=7.5, color=MUTED, va="bottom")
    ax.set_xlim(0.4, 0.9)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: vi(v, 1)))
    ax.set_xlabel("AUC (không phụ thuộc độ lệch)")
    ax.set_title("c) Khả năng phân biệt gần nhau")
    axes[0].set_yticks(ys, [label(*k) for k in keys])
    axes[0].set_ylim(-0.7, len(keys) + 0.2)
    bounds = [i for i in range(1, len(keys)) if keys[i][0] != keys[i - 1][0]]
    for ax in axes:
        for i in bounds:
            ax.axhline(ys[i] + 0.5, color=GRID, lw=1)
    fig.suptitle("Câu có/không của VIMQA đo độ lệch của mô hình nhiều hơn đo khả năng đọc hiểu",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", y=1.01)
    note(fig, f"VIMQA test, {len(ids)} câu có/không ({sum(gold_yes)} câu đáp án \"đúng\"), chạy GPU, nhiệt độ 0. "
              "a) Độ chính xác với 3 cách dặn mô hình trả lời. b) Lời dặn chính \"đúng\"/\"không\". "
              "c) AUC tính từ xác suất token đầu: log P(đúng) − log P(không); đoạn thẳng là KTC 95% bootstrap "
              "2.000 lần. 0,5 là đoán mò, 1 là phân biệt hoàn hảo.")
    fig.tight_layout(w_pad=2.5)
    save(fig, "hinh3-cau-co-khong")


# ---------- Hình 4: tốc độ trên A51 và chất lượng ----------
NGUONG_SINH, NGUONG_CHO = 5.6, 10.0  # ngưỡng "dùng được" đề xuất (tab Nhận định chung, phần 3)


def fig4():
    # RQ2 bảng A (dùng liên tục), prompt 128, 2 vòng × 5 lượt: bench/results/rq2-tong-hop-rq2.csv
    speed = {}
    for r in read_csv("rq2-tong-hop-rq2.csv"):
        if r["bang"] == "rq2" and r["nhan"] == "pin" and r["prompt"] == "128":
            speed[model_key(r["cau_hinh"])] = r
    vm = {(r["size"], r["quant"]): r for r in read_csv("vmlu-mqa-devvalid-models.csv")}
    vq = {(r["size"], r["quant"]): r for r in read_csv("vimqa-test-cuda-models.csv")}
    keys = sorted(speed, key=lambda k: (float(k[0][:-1]), QUANT_ORDER.index(k[1])))
    off = {"a": {("0.5b", "q4_k_m"): (-10, 0), ("1.5b", "q4_0"): (34, 26), ("1.5b", "q4_k_m"): (22, -34),
                 ("1.5b", "q5_k_m"): (-6, -40), ("1.5b", "q8_0"): (-30, 26), ("3b", "q4_0"): (10, 0)},
           "b": {("0.5b", "q4_k_m"): (-10, 0), ("1.5b", "q4_0"): (34, -22), ("1.5b", "q4_k_m"): (44, 16),
                 ("1.5b", "q5_k_m"): (-4, -40), ("1.5b", "q8_0"): (-34, -14), ("3b", "q4_0"): (-12, 0)}}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5), sharex=True)
    specs = [(axes[0], vm, "all_acc", "all_ci_lo", "all_ci_hi", "a) Vi-MQA", "Độ chính xác (%)"),
             (axes[1], vq, "span_f1", "span_f1_ci_lo", "span_f1_ci_hi", "b) VIMQA câu cụm từ", "F1 (%)")]
    for ax, tab, y, lo, hi, title, ylabel in specs:
        ax.axvspan(0, NGUONG_SINH, color="#F2F2F2", zorder=0, lw=0)
        ax.axvline(NGUONG_SINH, color="#9A9A9A", lw=0.9, ls="--", zorder=1)
        ax.text(NGUONG_SINH - 0.15, 0.03, f"ngưỡng {vi(NGUONG_SINH)} token/giây", transform=ax.get_xaxis_transform(),
                fontsize=7.5, color=MUTED, ha="right", va="bottom")
        for k in keys:
            r, c, s = tab[k], COLORS[k[0]], speed[k]
            x, v = float(s["sinh_tps"]), float(r[y])
            ax.errorbar(x, v, yerr=[[v - float(r[lo])], [float(r[hi]) - v]], xerr=float(s["sinh_tps_sd"]),
                        color=c, lw=1.1, capsize=3)
            wait = float(s["ttft_s_trung_vi"])
            dat = x >= NGUONG_SINH and wait <= NGUONG_CHO
            ax.plot(x, v, "o", ms=8, mfc=c if dat else "white", mec=c if not dat else "white", mew=1.8, zorder=3)
            dx, dy = off[title[0]][k]
            far = abs(dy) > 12
            ax.annotate(f"{label(*k)}\nchờ {vi(wait)} s" + ("" if wait <= NGUONG_CHO else " (> 10)"), (x, v),
                        xytext=(dx, dy), textcoords="offset points",
                        fontsize=7.8, color=INK, ha="center" if far else ("left" if dx >= 0 else "right"),
                        va="center", linespacing=1.15, zorder=4,
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.9),
                        arrowprops=dict(arrowstyle="-", color="#9A9A9A", lw=0.7, shrinkA=1, shrinkB=5)
                        if far else None)
        ax.set_xlim(0, 20)
        ax.xaxis.set_major_locator(FixedLocator(range(0, 21, 2)))
        ax.set_xlabel("Tốc độ sinh token trên Galaxy A51 (token/giây)")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
    axes[0].set_ylim(30, 62)
    axes[1].set_ylim(40, 72)
    fig.suptitle("Đánh đổi giữa tốc độ trên điện thoại và chất lượng tiếng Việt (6 cấu hình đo RQ2 trên Galaxy A51)",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", y=1.02)
    note(fig, "Tốc độ: RQ2 bảng A (dùng liên tục), app benchmark ở tiền cảnh, máy chạy pin, 4 luồng, prompt 128 token, "
              "sinh 128 token, 10 lượt (07–08/12/2026); thanh ngang: độ lệch chuẩn. \"Chờ\": trung vị thời gian tới "
              "chữ đầu tiên. Điểm đặc: đạt cả hai ngưỡng (sinh ≥ 5,6 token/giây, chờ ≤ 10 giây); điểm rỗng: không đạt. "
              f"Thanh dọc: KTC 95%. a) {SOURCE_VMLU}. b) {SOURCE_VIMQA}.")
    fig.tight_layout()
    save(fig, "hinh4-a51-toc-do-va-chat-luong")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    fig1()
    fig2()
    fig3()
    fig4()
    return 0


if __name__ == "__main__":
    sys.exit(main())
