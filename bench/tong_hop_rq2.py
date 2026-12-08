"""Tổng hợp kết quả RQ2 từ app benchmark thành bảng A (rq2, dùng liên tục) và bảng B (rq2nghi, nghỉ cho nguội).

Cách dùng:
    python -X utf8 bench/tong_hop_rq2.py bench/results/app-<phiên> [bench/results/app-<phiên khác> ...] --ten <tên>

Đọc luot.csv và mau-<tag>.csv của mỗi thư mục, chỉ lấy lượt hợp lệ, không lấy lượt khởi động.
Năng lượng tính lại từ mau-*.csv bằng tích phân hình thang (đặc tả mục 3), nội suy ở hai mép pha:
  - J/token sinh  = (E pha sinh  - P_nền × thời gian pha sinh) / (n_sinh - 1)
  - J/token đọc   = (E pha đọc   - P_nền × thời gian pha đọc) / n_prompt
  - J/token lượt  = (E cả lượt   - P_nền × thời gian cả lượt) / n_sinh
  - P_nền: công suất trung bình pha "nen" (60 giây trước lượt khởi động) của cùng lần mở app.
  - Thêm J/token lượt với điện áp cố định (trung bình của lần mở app) để xem độ nhạy (đặc tả mục 3).
Ghi:
  bench/results/rq2-luot-<tên>.csv     một dòng mỗi lượt, có các cột năng lượng tính lại
  bench/results/rq2-tong-hop-<tên>.csv một dòng mỗi chế độ × cấu hình × độ dài prompt
và in bảng Markdown ra màn hình.
"""
import argparse
import bisect
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

NGUONG_SINH = 5.6     # token/giây (tab Nhận định chung, tạm)
NGUONG_TTFT = 10.0    # giây, với prompt 128
THU_TU = ["qwen2.5-0.5b-instruct-q4_k_m", "qwen2.5-1.5b-instruct-q4_0", "qwen2.5-1.5b-instruct-q4_k_m",
          "qwen2.5-1.5b-instruct-q5_k_m", "qwen2.5-1.5b-instruct-q8_0", "qwen2.5-3b-instruct-q4_0"]
TEN_BANG = {"rq2": "A (dùng liên tục)", "rq2nghi": "B (nghỉ cho nguội trước mỗi lượt)"}


class Mau:
    """Chuỗi mẫu 100 ms của một lần mở app."""

    def __init__(self, path: Path):
        self.t, self.w, self.ma, self.pha = [], [], [], []
        mv = []
        with open(path, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                self.t.append(int(r["t_ns"]))
                self.w.append(float(r["cong_suat_w"]))
                self.ma.append(abs(int(r["dong_ma"])))
                self.pha.append(r["pha"])
                mv.append(int(r["dien_ap_mv"]))
        self.v_tb = st.mean(mv) / 1000 if mv else float("nan")
        self.w_vcd = [a * self.v_tb / 1000 for a in self.ma]   # công suất với điện áp cố định

    def _at(self, y, x):
        i = bisect.bisect_left(self.t, x)
        if i <= 0:
            return y[0]
        if i >= len(self.t):
            return y[-1]
        t0, t1 = self.t[i - 1], self.t[i]
        return y[i - 1] + (y[i] - y[i - 1]) * (x - t0) / (t1 - t0)

    def nang_luong(self, a: int, b: int, vcd=False) -> float:
        """Tích phân hình thang của công suất trên [a, b] (ns), nội suy ở hai mép. Đơn vị J."""
        y = self.w_vcd if vcd else self.w
        i, j = bisect.bisect_right(self.t, a), bisect.bisect_left(self.t, b)
        xs = [a] + self.t[i:j] + [b]
        ys = [self._at(y, a)] + y[i:j] + [self._at(y, b)]
        return sum((ys[k] + ys[k + 1]) / 2 * (xs[k + 1] - xs[k]) / 1e9 for k in range(len(xs) - 1))

    def cong_suat_pha(self, pha: str, vcd=False) -> float:
        idx = [k for k, p in enumerate(self.pha) if p == pha]
        if len(idx) < 2:
            return float("nan")
        a, b = self.t[idx[0]], self.t[idx[-1]]
        return self.nang_luong(a, b, vcd) / ((b - a) / 1e9)


def so(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


def doc_luot(dirs):
    rows, mau_cache = [], {}
    for d in dirs:
        d = Path(d)
        with open(d / "luot.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["khoi_dong"] != "0" or r["che_do"] not in TEN_BANG:
                    continue
                tag = f'{r["vong"]}-{r["mo_hinh"].removesuffix(".gguf")}-{r["che_do"]}-{r["nhan"]}'
                p = d / f"mau-{tag}.csv"
                if p not in mau_cache:
                    mau_cache[p] = Mau(p) if p.exists() else None
                m = mau_cache[p]
                t0, ttok, tpre, tfirst, tend = (int(r[k]) for k in
                                                ("t_bat_dau_ns", "t_tach_xong_ns", "t_doc_xong_ns", "t_token_dau_ns", "t_ket_thuc_ns"))
                n_prompt, n_sinh = int(r["n_prompt"]), int(r["n_sinh"])
                x = dict(r, thu_muc=d.name)
                if m is not None and r["nhan"] == "pin":
                    pn = m.cong_suat_pha("nen")
                    pn_v = m.cong_suat_pha("nen", vcd=True)
                    x["p_nen_w"] = pn
                    x["j_tok_doc"] = (m.nang_luong(ttok, tpre) - pn * (tpre - ttok) / 1e9) / n_prompt
                    x["j_tok_sinh"] = (m.nang_luong(tfirst, tend) - pn * (tend - tfirst) / 1e9) / (n_sinh - 1)
                    x["j_tok_luot"] = (m.nang_luong(t0, tend) - pn * (tend - t0) / 1e9) / n_sinh
                    x["j_tok_luot_vcd"] = (m.nang_luong(t0, tend, True) - pn_v * (tend - t0) / 1e9) / n_sinh
                    x["p_tb_w"] = m.nang_luong(t0, tend) / ((tend - t0) / 1e9)
                rows.append(x)
    return rows


def tb_sd(v):
    v = [a for a in v if a == a]
    if not v:
        return float("nan"), float("nan")
    return st.mean(v), (st.stdev(v) if len(v) > 1 else 0.0)


def tong_hop(rows):
    g = defaultdict(list)
    for r in rows:
        g[(r["che_do"], r["nhan"], r["mo_hinh"].removesuffix(".gguf"), int(r["prompt_muc_tieu"]))].append(r)
    out = []
    for (mode, nhan, mh, p), rs in g.items():
        ok = [r for r in rs if r["hop_le"] == "1"]
        if not ok:
            continue
        f = lambda k: [so(r.get(k)) for r in ok]
        ttft = [a / 1000 for a in f("ttft_ms")]
        sinh, sinh_sd = tb_sd(f("sinh_tps"))
        doc, doc_sd = tb_sd(f("doc_tps"))
        d = {
            "bang": mode, "nhan": nhan, "cau_hinh": mh, "prompt": p, "n_hop_le": len(ok), "n_loai": len(rs) - len(ok),
            "so_lan_mo_app": len({(r["thu_muc"], r["vong"]) for r in ok}),
            "ttft_s_trung_vi": st.median(ttft), "ttft_s_max": max(ttft),
            "doc_tps": doc, "doc_tps_sd": doc_sd, "sinh_tps": sinh, "sinh_tps_sd": sinh_sd,
            "sinh_tps_min": min(f("sinh_tps")),
            "p_tb_w": tb_sd(f("p_tb_w"))[0], "p_nen_w": tb_sd(f("p_nen_w"))[0],
            "j_tok_doc": tb_sd(f("j_tok_doc"))[0], "j_tok_sinh": tb_sd(f("j_tok_sinh"))[0],
            "j_tok_luot": tb_sd(f("j_tok_luot"))[0], "j_tok_luot_vcd": tb_sd(f("j_tok_luot_vcd"))[0],
            "rss_dinh_mb": max(f("rss_dinh_mb")), "rss_anon_dinh_mb": max(f("rss_anon_dinh_mb")),
            "memavail_min_mb": min(f("memavail_min_mb")),
            "xung_a73_tb_mhz": tb_sd(f("xung_a73_tb_mhz"))[0],
            "nhiet_tt_max": max(f("nhiet_tt_cuoi")), "headroom_dau_tb": tb_sd(f("headroom_dau"))[0],
            "nghi_s_tb": tb_sd(f("nghi_s"))[0] if mode == "rq2nghi" else float("nan"),
            "nghi_chua_nguoi": sum(1 for r in ok if r.get("nghi_dat") == "0"),
            "nghi_het_nguoi_them": sum(1 for r in ok if r.get("nghi_dat") == "2"),
        }
        if p == 128:
            d["dung_duoc"] = "có" if sinh >= NGUONG_SINH and d["ttft_s_trung_vi"] <= NGUONG_TTFT else "không"
        else:
            d["dung_duoc"] = ""
        out.append(d)
    key = lambda d: (d["bang"], d["nhan"], THU_TU.index(d["cau_hinh"]) if d["cau_hinh"] in THU_TU else 99, d["prompt"])
    out.sort(key=key)
    # Bảng B so với bảng A (cùng nhãn, cấu hình, prompt).
    a = {(d["nhan"], d["cau_hinh"], d["prompt"]): d for d in out if d["bang"] == "rq2"}
    for d in out:
        ref = a.get((d["nhan"], d["cau_hinh"], d["prompt"]))
        d["sinh_b_so_a_pct"] = (100 * (d["sinh_tps"] / ref["sinh_tps"] - 1)
                                if d["bang"] == "rq2nghi" and ref else float("nan"))
    return out


def ghi_csv(path, rows, cols=None):
    cols = cols or list(rows[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: (f"{v:.4g}" if isinstance(v, float) else v) for k, v in r.items()})


def vn(x, d=2):
    return "" if x != x else f"{x:,.{d}f}".replace(",", " ").replace(".", ",").replace(" ", ".")


def in_bang(out):
    for mode, ten in TEN_BANG.items():
        rs = [d for d in out if d["bang"] == mode]
        if not rs:
            continue
        print(f"\n### Bảng {ten}\n")
        print("| Cấu hình | Nhãn | Prompt | n | Chờ chữ đầu (s) | Đọc (token/s) | Sinh (token/s) | J/token sinh | J/token lượt | "
              "W TB | RAM đỉnh (MB) | Xung A73 (MHz) | Nhiệt max | Nghỉ TB (s) | Dùng được |")
        print("| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |")
        for d in rs:
            print(f'| {d["cau_hinh"].replace("qwen2.5-", "").replace("-instruct", "")} | {d["nhan"]} | {d["prompt"]} | '
                  f'{d["n_hop_le"]} | {vn(d["ttft_s_trung_vi"], 1)} | {vn(d["doc_tps"])} ± {vn(d["doc_tps_sd"])} | '
                  f'{vn(d["sinh_tps"])} ± {vn(d["sinh_tps_sd"])} | {vn(d["j_tok_sinh"], 3)} | {vn(d["j_tok_luot"], 3)} | '
                  f'{vn(d["p_tb_w"])} | {vn(d["rss_dinh_mb"], 0)} | {vn(d["xung_a73_tb_mhz"], 0)} | '
                  f'{vn(d["nhiet_tt_max"], 0)} | {vn(d["nghi_s_tb"], 0)} | {d["dung_duoc"]} |')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--ten", required=True)
    a = ap.parse_args()
    rows = doc_luot(a.dirs)
    if not rows:
        raise SystemExit("Không có lượt nào (chế độ rq2 hoặc rq2nghi, không tính lượt khởi động).")
    res = Path(a.dirs[0]).parent
    ghi_csv(res / f"rq2-luot-{a.ten}.csv", rows,
            list(rows[0].keys()) + [k for k in ("p_nen_w", "j_tok_doc", "j_tok_sinh", "j_tok_luot", "j_tok_luot_vcd", "p_tb_w")
                                    if k not in rows[0]])
    out = tong_hop(rows)
    ghi_csv(res / f"rq2-tong-hop-{a.ten}.csv", out)
    in_bang(out)
    print(f"\nĐã ghi {res / f'rq2-luot-{a.ten}.csv'} và {res / f'rq2-tong-hop-{a.ten}.csv'}")


if __name__ == "__main__":
    main()
