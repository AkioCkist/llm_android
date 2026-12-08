"""Bước 14: gộp chất lượng (RQ1), tốc độ, năng lượng, RAM (RQ2) và nhiệt (RQ3) theo từng cấu hình,
tìm cấu hình bị lấn át, thử độ nhạy của khuyến nghị theo ngưỡng, và vẽ Hình 5, Hình 6.

Chỉ đọc các bảng kết quả đã có trong kho, không chạy mô hình:
- results/vmlu-mqa-devvalid-models.csv, -compare.csv      Vi-MQA dev + valid (RQ1)
- results/vimqa-test-cuda-models.csv, -compare.csv        VIMQA test, câu cụm từ (RQ1)
- results/rq2-tong-hop-rq2.csv                            RQ2 bảng A (dùng liên tục) và B (nghỉ cho nguội)
- results/rq3-tong-hop-rq3.csv                            RQ3, 20 phút chạy liên tục

Ghi ra:
- results/phan-tich-tong-hop.csv     một dòng mỗi cấu hình, đủ các chỉ số và kết luận theo ngưỡng
- results/phan-tich-do-nhay.csv      cấu hình được chọn theo từng cặp ngưỡng tốc độ, thời gian chờ
- results/figures/hinh5-*, hinh6-*   (PNG 200 dpi, SVG, web/*.png cho Google Sheets)

Quy tắc chọn (đề xuất, cần giảng viên duyệt; ngưỡng ở tab Nhận định chung, phần 3):
1. Dùng được: sinh >= NGUONG_SINH token/giây và chờ chữ đầu <= NGUONG_CHO giây (prompt 128, bảng A).
2. Trong các cấu hình dùng được, chọn bậc chất lượng cao nhất. Bậc theo cỡ mô hình trước (3B > 1,5B > 0,5B,
   cách nhau >= 6 điểm ở cả hai bộ), trong cùng cỡ thì bản tương đương FP16 ở cả hai bộ (±3 điểm) đứng trên.
3. Cùng bậc thì chọn cái tốn ít năng lượng mỗi câu trả lời hơn.

Chạy KHÔNG có -I (cần matplotlib cài --user):
  python -X utf8 bench/phan_tich_khuyen_nghi.py
"""

import csv
import sys

import numpy as np
from matplotlib.colors import ListedColormap
from matplotlib.lines import Line2D

from thesis_figures import (COLORS, GRID, INK, MUTED, NGUONG_CHO, NGUONG_SINH, QUANT_ORDER, RES, label,
                            model_key, note, plt, read_csv, save, vi)

NGUONG_TD = 3.0          # ngưỡng tương đương với FP16 cùng cỡ (điểm %)
N_SINH = 128             # mỗi lượt RQ2: prompt 128 token + sinh 128 token
BAC_CO = {"3b": 0, "1.5b": 1, "0.5b": 2}


def ket_luan_td(est: float, lo: float) -> str:
    """Đạt: cận dưới KTC 95% >= −3; Sát ngưỡng: ước lượng >= −3 nhưng cận dưới thấp hơn; Không đạt: ước lượng < −3."""
    if lo >= -NGUONG_TD:
        return "Đạt"
    return "Sát ngưỡng" if est >= -NGUONG_TD else "Không đạt"


def tong_hop() -> list[dict]:
    a = {}
    b = {}
    a512 = {}
    for r in read_csv("rq2-tong-hop-rq2.csv"):
        if r["nhan"] != "pin":
            continue
        k = model_key(r["cau_hinh"])
        if r["bang"] == "rq2":
            (a if r["prompt"] == "128" else a512)[k] = r
        elif r["bang"] == "rq2nghi" and r["prompt"] == "128":
            b[k] = r
    rq3 = {model_key(r["cau_hinh"]): r for r in read_csv("rq3-tong-hop-rq3.csv")}
    vm = {(r["size"], r["quant"]): r for r in read_csv("vmlu-mqa-devvalid-models.csv")}
    vq = {(r["size"], r["quant"]): r for r in read_csv("vimqa-test-cuda-models.csv")}
    vmc = {(r["size"], r["quant"]): r for r in read_csv("vmlu-mqa-devvalid-compare.csv") if r["group"] == "Tất cả"}
    vqc = {(r["size"], r["quant"]): r for r in read_csv("vimqa-test-cuda-compare.csv") if r["group"] == "Cụm từ"}
    rows = []
    for k in sorted(a, key=lambda k: (float(k[0][:-1]), QUANT_ORDER.index(k[1]))):
        s, s5, sb = a[k], a512[k], b[k]
        d = {"cau_hinh": label(*k), "size": k[0], "quant": k[1],
             "tep_gb": float(vm[k]["file_gb"]),
             "vmqa_acc": float(vm[k]["all_acc"]), "vmqa_lech": float(vmc[k]["diff_pp"]),
             "vmqa_lech_lo": float(vmc[k]["ci95_lo_pp"]), "vmqa_lech_hi": float(vmc[k]["ci95_hi_pp"]),
             "f1": float(vq[k]["span_f1"]), "f1_lech": float(vqc[k]["f1_diff_pp"]),
             "f1_lech_lo": float(vqc[k]["f1_ci95_lo_pp"]), "f1_lech_hi": float(vqc[k]["f1_ci95_hi_pp"]),
             "sinh_tps": float(s["sinh_tps"]), "sinh_tps_sd": float(s["sinh_tps_sd"]),
             "cho_s": float(s["ttft_s_trung_vi"]), "doc_tps": float(s["doc_tps"]),
             "cho_s_512": float(s5["ttft_s_trung_vi"]), "sinh_tps_512": float(s5["sinh_tps"]),
             "sinh_tps_nghi": float(sb["sinh_tps"]), "cho_s_nghi": float(sb["ttft_s_trung_vi"]),
             "j_tok_sinh": float(s["j_tok_sinh"]), "j_tok_luot": float(s["j_tok_luot"]),
             "j_cau": float(s["j_tok_luot"]) * N_SINH, "ram_gb": float(s["rss_dinh_mb"]) / 1000}
        d["vmqa_td"] = ket_luan_td(d["vmqa_lech"], d["vmqa_lech_lo"])
        d["f1_td"] = ket_luan_td(d["f1_lech"], d["f1_lech_lo"])
        d["td_ca_hai"] = d["vmqa_td"] == "Đạt" and d["f1_td"] == "Đạt"
        d["bac_cl"] = 2 * BAC_CO[k[0]] + (0 if d["td_ca_hai"] else 1)
        d["dung_duoc"] = d["sinh_tps"] >= NGUONG_SINH and d["cho_s"] <= NGUONG_CHO
        r3 = rq3.get(k)
        if r3:
            pin = float(r3["pin_dau"]) - float(r3["pin_cuoi"])
            d.update({"rq3_sinh_cuoi": float(r3["sinh_tps_3_cuoi"]), "rq3_cuoi_so_dau_pct": float(r3["cuoi_so_dau_pct"]),
                      "rq3_luot_20p": int(r3["n_luot"]), "rq3_pin_pct": pin,
                      "rq3_cau_moi_1pct_pin": int(r3["n_luot"]) / pin})
        rows.append(d)
    # cấu hình bị lấn át: một cấu hình khác không kém ở mọi chỉ số và hơn ở ít nhất một
    chi_so = [("vmqa_acc", 1), ("f1", 1), ("sinh_tps", 1), ("cho_s", -1), ("j_cau", -1), ("ram_gb", -1)]
    for d in rows:
        d["bi_lan_at_boi"] = ", ".join(
            e["cau_hinh"] for e in rows if e is not d
            and all(sg * e[c] >= sg * d[c] for c, sg in chi_so) and any(sg * e[c] > sg * d[c] for c, sg in chi_so))
    return rows


def chon(rows: list[dict], nguong_sinh: float, nguong_cho: float, sinh="sinh_tps", cho="cho_s"):
    ok = [d for d in rows if d[sinh] >= nguong_sinh and d[cho] <= nguong_cho]
    return min(ok, key=lambda d: (d["bac_cl"], d["j_cau"])) if ok else None


def ghi_csv(name: str, rows: list[dict]) -> None:
    with (RES / name).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in r.items()})
    print(f"Đã ghi {RES / name}")


# ---------- Hình 5: sáu chỉ số của sáu cấu hình đo trên A51 ----------
def fig5(rows: list[dict]):
    ys = list(range(len(rows)))[::-1]
    cols = [  # khoá, tiêu đề, hướng tốt, (ngưỡng, kiểu), giới hạn trục, số lẻ, đơn vị
        ("vmqa_acc", "Trắc nghiệm Vi-MQA", "cao hơn tốt hơn", None, (30, 60), 1, "%"),
        ("f1", "Đọc hiểu VIMQA (F1)", "cao hơn tốt hơn", None, (40, 70), 1, "%"),
        ("sinh_tps", "Tốc độ sinh", "cao hơn tốt hơn", (NGUONG_SINH, ">="), (0, 18), 1, " tok/s"),
        ("cho_s", "Chờ chữ đầu tiên", "thấp hơn tốt hơn", (NGUONG_CHO, "<="), (0, 18), 1, " s"),
        ("j_cau", "Năng lượng mỗi câu trả lời", "thấp hơn tốt hơn", None, (0, 140), 0, " J"),
        ("ram_gb", "RAM đỉnh", "thấp hơn tốt hơn", None, (0, 4), 2, " GB"),
    ]
    fig, axes = plt.subplots(1, len(cols), figsize=(13, 3.9), sharey=True)
    for ax, (key, title, huong, ng, lim, nd, dv) in zip(axes, cols):
        if ng:
            v, op = ng
            ax.axvspan(lim[0], v, color="#F2F2F2", zorder=0, lw=0) if op == ">=" else \
                ax.axvspan(v, lim[1], color="#F2F2F2", zorder=0, lw=0)
            ax.axvline(v, color="#9A9A9A", lw=0.9, ls="--", zorder=1)
            ax.text(v, len(rows) - 0.35, f"ngưỡng {vi(v)}", fontsize=7.2, color=MUTED, ha="center", va="bottom")
        for d, y in zip(rows, ys):
            c = COLORS[d["size"]]
            x = d[key]
            if key == "vmqa_acc":
                dat = d["vmqa_td"] == "Đạt"
            elif key == "f1":
                dat = d["f1_td"] == "Đạt"
            elif ng:
                dat = x >= ng[0] if ng[1] == ">=" else x <= ng[0]
            else:
                dat = True
            ax.plot([lim[0], x], [y, y], color=GRID, lw=1.2, zorder=1)
            ax.plot(x, y, "o", ms=8, mfc=c if dat else "white", mec=c, mew=1.8, zorder=3)
            ax.text(x + (lim[1] - lim[0]) * 0.045, y, vi(x, nd), va="center", ha="left", fontsize=7.8, color=INK)
        ax.set_xlim(*lim)
        ax.set_title(title, fontsize=9.5, pad=16)
        ax.text(0, 1.015, huong, transform=ax.transAxes, fontsize=7.5, color=MUTED, va="bottom")
        ax.set_xlabel(dv.strip() if dv.strip() != "%" else "%", fontsize=8.5)
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="x", labelsize=7.8)
    axes[0].set_yticks(ys, [d["cau_hinh"] for d in rows])
    axes[0].set_ylim(-0.6, len(rows) - 0.1)
    h = [Line2D([], [], marker="o", ls="", mfc=MUTED, mec=MUTED, ms=7, label="đạt ngưỡng của cột"),
         Line2D([], [], marker="o", ls="", mfc="white", mec=MUTED, mew=1.6, ms=7, label="không đạt")]
    h += [Line2D([], [], marker="o", ls="", mfc=COLORS[s], mec=COLORS[s], ms=7, label=f"Qwen2.5-{n}")
          for s, n in (("0.5b", "0,5B"), ("1.5b", "1,5B"), ("3b", "3B"))]
    fig.legend(handles=h, loc="lower center", ncol=5, fontsize=8.2, bbox_to_anchor=(0.5, -0.07))
    fig.suptitle("Sáu cấu hình đo trên Galaxy A51: không cấu hình nào tốt nhất ở mọi mặt",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", y=1.03)
    note(fig, "Chất lượng (RQ1, đo trên máy tính): điểm rỗng là kém FP16 cùng cỡ quá ngưỡng ±3 điểm (cận dưới KTC 95% "
              "thấp hơn −3). Tốc độ, chờ, năng lượng, RAM: RQ2 bảng A (dùng liên tục), app ở tiền cảnh, máy chạy pin, "
              "4 luồng, prompt 128 token + sinh 128 token, 10 lượt (07–08/12/2026). Năng lượng mỗi câu trả lời: cả lượt "
              "(đọc prompt và sinh), đã trừ công suất nền 0,5–0,6 W, lấy từ bộ đếm dòng của máy.", y=-0.1)
    fig.tight_layout(w_pad=1.2)
    save(fig, "hinh5-sau-chi-so-tren-a51")


# ---------- Hình 6: khuyến nghị đổi thế nào khi đổi ngưỡng ----------
MAU_CHON = {"3B Q4_0": "#009E73", "1,5B Q4_K_M": "#56B4E9", "1,5B Q8_0": "#CC79A7", "1,5B Q4_0": "#0072B2",
            "0,5B Q4_K_M": "#E69F00", "Không có": "#E6E6E6"}  # Okabe–Ito, đã chạy bộ kiểm tra bảng màu


def fig6(rows: list[dict], do_nhay: list[dict]):
    xs = np.round(np.arange(3.0, 10.0001, 0.02), 2)
    ys = np.round(np.arange(4.0, 20.0001, 0.05), 2)
    names = list(MAU_CHON)
    z = np.array([[names.index((chon(rows, x, y) or {"cau_hinh": "Không có"})["cau_hinh"]) for x in xs] for y in ys])
    fig, ax = plt.subplots(figsize=(8.6, 5.4))
    cmap = ListedColormap([MAU_CHON[n] for n in names])
    ax.pcolormesh(xs, ys, z, cmap=cmap, vmin=-0.5, vmax=len(names) - 0.5, shading="nearest", alpha=0.55,
                  rasterized=True)
    # nhãn trực tiếp ở giữa mỗi vùng
    vi_tri = {"3B Q4_0": (3.42, 16.0), "1,5B Q4_K_M": (5.0, 18.6), "1,5B Q8_0": (4.0, 10.2),
              "1,5B Q4_0": (6.7, 11.6), "0,5B Q4_K_M": (8.6, 12.0), "Không có": (6.5, 4.2)}
    for i, n in enumerate(names):
        if not (z == i).any():
            continue
        cx, cy = vi_tri[n]
        ax.text(cx, cy, n, ha="center", va="center", fontsize=9 if n != "Không có" else 8, color=INK,
                fontweight="bold", bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.8))
    # vị trí từng cấu hình (tốc độ, chờ thật đo được); 0,5B (16,0 token/giây; 4,4 giây) nằm ngoài khung
    for d in rows:
        x, y = d["sinh_tps"], d["cho_s"]
        if x > 10:
            continue
        ax.plot(x, y, "o", ms=6, mfc=COLORS[d["size"]], mec="white", mew=1.2, zorder=4)
        ax.annotate(f"đo được: {d['cau_hinh']}", (x, y), xytext=(5, -9 if d["quant"] != "q4_0" or
                    d["size"] == "3b" else 6), textcoords="offset points", fontsize=7, color="#444444", zorder=4)
    # ngưỡng đang đề xuất và phương án 7 token/giây (đọc 300 tiếng/phút)
    ax.plot(NGUONG_SINH, NGUONG_CHO, marker="*", ms=17, mfc="white", mec=INK, mew=1.4, zorder=5)
    ax.annotate(f"ngưỡng đề xuất\n({vi(NGUONG_SINH)} token/giây, {vi(NGUONG_CHO, 0)} giây)",
                (NGUONG_SINH, NGUONG_CHO), xytext=(12, -34), textcoords="offset points", fontsize=8, color=INK,
                arrowprops=dict(arrowstyle="-", color="#777777", lw=0.8))
    ax.axvline(7.0, color="#777777", lw=0.9, ls=":")
    ax.text(7.05, 19.6, "đọc 300 tiếng/phút\n≈ 7 token/giây", fontsize=7.5, color=MUTED, va="top")
    ax.set_xlim(3, 10)
    ax.set_ylim(4, 20)
    ax.set_xlabel("Ngưỡng tốc độ sinh tối thiểu (token/giây)")
    ax.set_ylabel("Ngưỡng chờ chữ đầu tiên tối đa (giây, prompt 128)")
    ax.grid(False)
    fig.suptitle("Cấu hình được khuyến nghị theo từng cặp ngưỡng \"dùng được\"",
                 x=0.01, ha="left", fontsize=12, fontweight="bold", y=1.0)
    note(fig, "Mỗi điểm trên mặt phẳng là một cặp ngưỡng; màu là cấu hình được chọn: trong các cấu hình đạt cả hai "
              "ngưỡng, lấy bậc chất lượng cao nhất (3B > 1,5B tương đương FP16 > 1,5B Q4_0 > 0,5B), cùng bậc thì lấy "
              "cái tốn ít năng lượng mỗi câu trả lời hơn. 1,5B Q5_K_M không bao giờ được chọn vì 1,5B Q4_K_M hơn nó ở "
              "mọi chỉ số. Chấm tròn: tốc độ và thời gian chờ đo được (RQ2 bảng A, prompt 128); 0,5B Q4_K_M (16,0 token/giây, "
              "chờ 4,4 giây) nằm ngoài khung.", y=-0.01)
    fig.tight_layout()
    save(fig, "hinh6-khuyen-nghi-theo-nguong")


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows = tong_hop()
    ghi_csv("phan-tich-tong-hop.csv", rows)
    do_nhay = []
    for s in (4.0, 5.0, NGUONG_SINH, 6.0, 7.0, 7.5):
        for w in (6.0, 8.0, NGUONG_CHO, 13.0, 15.0, 20.0):
            for bang, sinh, cho in (("A", "sinh_tps", "cho_s"), ("B", "sinh_tps_nghi", "cho_s_nghi")):
                c = chon(rows, s, w, sinh, cho)
                do_nhay.append({"bang": bang, "nguong_sinh": s, "nguong_cho_s": w,
                                "dung_duoc": ", ".join(d["cau_hinh"] for d in rows if d[sinh] >= s and d[cho] <= w),
                                "chon": c["cau_hinh"] if c else "Không có"})
    ghi_csv("phan-tich-do-nhay.csv", do_nhay)
    for d in rows:
        print(f'{d["cau_hinh"]:12} bậc {d["bac_cl"]} Vi-MQA {d["vmqa_td"]:10} F1 {d["f1_td"]:10} '
              f'dùng được {d["dung_duoc"]!s:5} J/câu {d["j_cau"]:.0f} lấn át bởi: {d["bi_lan_at_boi"] or "-"}')
    c = chon(rows, NGUONG_SINH, NGUONG_CHO)
    print("Chọn theo ngưỡng đề xuất:", c["cau_hinh"])
    fig5(rows)
    fig6(rows, do_nhay)
    return 0


if __name__ == "__main__":
    sys.exit(main())
