"""Tổng hợp kết quả RQ3 (chạy liên tục 20 phút mỗi cấu hình) từ app benchmark.

Cách dùng:
    python -X utf8 bench/tong_hop_rq3.py bench/results/app-<phiên> [bench/results/app-<phiên khác> ...] --ten <tên>

Phân tích theo đặc tả (chế độ `rq3`): tốc độ sinh mỗi lượt so với trung bình 3 lượt đo đầu (không tính lượt khởi động);
"bắt đầu giảm" là lượt đầu tiên mà nó và lượt kế tiếp đều thấp hơn 90% mức đó. Thời gian tính từ lúc bắt đầu lượt đo đầu.
Thêm: tốc độ 3 lượt cuối, xung A73, mức nhiệt Android, headroom, nhiệt độ chip (ap-*.txt, 5 giây một mẫu), pin tụt,
năng lượng mỗi token (tích phân hình thang từ mau-*.csv, trừ công suất nền như RQ2), mã băm token (cùng prompt phải
ra cùng dãy token ở mọi lượt).
Ghi:
  bench/results/rq3-luot-<tên>.csv      một dòng mỗi lượt (t_phut, ti_le so với 3 lượt đầu, chip °C lúc kết thúc lượt...)
  bench/results/rq3-theo-phut-<tên>.csv một dòng mỗi cấu hình × phút (để vẽ đường theo thời gian)
  bench/results/rq3-tong-hop-<tên>.csv  một dòng mỗi lần mở app
và in bảng Markdown ra màn hình.
"""
import argparse
import bisect
import csv
import statistics as st
from collections import defaultdict
from pathlib import Path

from tong_hop_rq2 import Mau, ghi_csv, so, vn

THU_TU = ["qwen2.5-1.5b-instruct-q4_0", "qwen2.5-1.5b-instruct-q8_0", "qwen2.5-3b-instruct-q4_0"]
NGUONG_GIAM = 0.90   # "bắt đầu giảm": 2 lượt liên tiếp dưới 90% trung bình 3 lượt đầu
SO_LUOT_DAU = 3


def doc_ap(path: Path):
    """ap-<tag>.txt: '<uptime giây> <chip °C> <thermal status>' mỗi 5 giây. Trả (t_ns, °C, status)."""
    t, c, s = [], [], []
    if path.exists():
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            p = line.split()
            if len(p) >= 2:
                try:
                    t.append(int(float(p[0]) * 1e9)); c.append(float(p[1])); s.append(int(p[2]) if len(p) > 2 and p[2] else -1)
                except ValueError:
                    continue
    return t, c, s


def gia_tri_tai(t, y, x):
    """Mẫu gần nhất không sau x."""
    i = bisect.bisect_right(t, x) - 1
    return y[i] if 0 <= i < len(y) else float("nan")


def doc(dirs):
    lan = defaultdict(list)   # (thư mục, tag) -> các lượt
    for d in dirs:
        d = Path(d)
        with open(d / "luot.csv", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["che_do"] != "rq3":
                    continue
                tag = f'{r["vong"]}-{r["mo_hinh"].removesuffix(".gguf")}-{r["che_do"]}-{r["nhan"]}'
                lan[(d, tag)].append(dict(r, thu_muc=d.name, tag=tag))
    return lan


def phan_tich(lan):
    luot_out, phut_out, tong = [], [], []
    for (d, tag), rs in lan.items():
        rs.sort(key=lambda r: int(r["luot"]))
        kd = [r for r in rs if r["khoi_dong"] != "0"]
        do = [r for r in rs if r["khoi_dong"] == "0"]
        ok = [r for r in do if r["hop_le"] == "1"]
        if len(ok) < SO_LUOT_DAU + 1:
            print(f"Bỏ qua {d.name}/{tag}: chỉ có {len(ok)} lượt hợp lệ.")
            continue
        mh = rs[0]["mo_hinh"].removesuffix(".gguf")
        p = d / f"mau-{tag}.csv"
        m = Mau(p) if p.exists() else None
        pn = m.cong_suat_pha("nen") if m else float("nan")
        at, ac, ast = doc_ap(d / f"ap-{tag}.txt")

        t0 = int(ok[0]["t_bat_dau_ns"])
        tb_dau = st.mean(so(r["sinh_tps"]) for r in ok[:SO_LUOT_DAU])
        for r in ok:
            a, b = int(r["t_bat_dau_ns"]), int(r["t_ket_thuc_ns"])
            r["t_phut"] = (a - t0) / 60e9
            r["t_ket_thuc_phut"] = (b - t0) / 60e9
            r["ti_le"] = so(r["sinh_tps"]) / tb_dau
            r["chip_c_cuoi"] = gia_tri_tai(at, ac, b)
            r["chip_c_max"] = max([c for t, c in zip(at, ac) if a <= t <= b] or [r["chip_c_cuoi"]])
            if m:
                r["j_tok_luot"] = (m.nang_luong(a, b) - pn * (b - a) / 1e9) / int(r["n_sinh"])
                r["p_tb_w"] = m.nang_luong(a, b) / ((b - a) / 1e9)
            luot_out.append(r)

        giam = next((k for k in range(len(ok) - 1)
                     if ok[k]["ti_le"] < NGUONG_GIAM and ok[k + 1]["ti_le"] < NGUONG_GIAM), None)
        nong = next((r for r in ok if so(r["nhiet_tt_cuoi"]) > 0), None)
        cuoi = ok[-SO_LUOT_DAU:]
        tb_cuoi = st.mean(so(r["sinh_tps"]) for r in cuoi)
        chip_dau = gia_tri_tai(at, ac, t0)
        bam = {r["bam_token"] for r in ok}
        mq = lambda k, rr=ok: st.mean([v for v in (so(r.get(k)) for r in rr) if v == v] or [float("nan")])
        tong.append({
            "thu_muc": d.name, "tag": tag, "cau_hinh": mh, "thu_tu": rs[0]["thu_tu"],
            "n_luot": len(ok), "n_loai": len(do) - len(ok), "n_khoi_dong": len(kd),
            "thoi_gian_phut": ok[-1]["t_ket_thuc_phut"],
            "sinh_tps_3_dau": tb_dau, "sinh_tps_3_cuoi": tb_cuoi, "cuoi_so_dau_pct": 100 * (tb_cuoi / tb_dau - 1),
            "sinh_tps_min": min(so(r["sinh_tps"]) for r in ok), "sinh_tps_tb": mq("sinh_tps"),
            "ttft_s_3_dau": mq("ttft_ms", ok[:SO_LUOT_DAU]) / 1000, "ttft_s_3_cuoi": mq("ttft_ms", cuoi) / 1000,
            "bat_dau_giam_luot": int(ok[giam]["luot"]) if giam is not None else "",
            "bat_dau_giam_phut": ok[giam]["t_phut"] if giam is not None else float("nan"),
            "nong_dau_luot": int(nong["luot"]) if nong else "",
            "nong_dau_phut": nong["t_ket_thuc_phut"] if nong else float("nan"),
            "nhiet_tt_max": max(so(r["nhiet_tt_cuoi"]) for r in ok),
            "xung_a73_3_dau": mq("xung_a73_tb_mhz", ok[:SO_LUOT_DAU]), "xung_a73_3_cuoi": mq("xung_a73_tb_mhz", cuoi),
            "headroom_dau": so(ok[0]["headroom_dau"]), "headroom_cuoi": so(ok[-1]["headroom_cuoi"]),
            "chip_c_dau": chip_dau, "chip_c_max": max([c for t, c in zip(at, ac) if t >= t0] or [float("nan")]),
            "chip_c_cuoi": ok[-1]["chip_c_cuoi"],
            "nhiet_pin_dau": so(ok[0]["nhiet_pin_dau"]), "nhiet_pin_cuoi": so(ok[-1]["nhiet_pin_cuoi"]),
            "pin_dau": so(ok[0]["pin_dau"]), "pin_cuoi": so(ok[-1]["pin_cuoi"]),
            "p_nen_w": pn, "p_tb_w": mq("p_tb_w"), "j_tok_3_dau": mq("j_tok_luot", ok[:SO_LUOT_DAU]),
            "j_tok_3_cuoi": mq("j_tok_luot", cuoi), "rss_dinh_mb": max(so(r["rss_dinh_mb"]) for r in ok),
            "so_ma_bam": len(bam),
        })

        # Theo phút (lượt xếp vào phút bắt đầu của nó).
        g = defaultdict(list)
        for r in ok:
            g[int(r["t_phut"])].append(r)
        for k in sorted(g):
            rr = g[k]
            a, b = t0 + k * 60_000_000_000, t0 + (k + 1) * 60_000_000_000
            chip = [c for t, c in zip(at, ac) if a <= t < b]
            phut_out.append({
                "thu_muc": d.name, "cau_hinh": mh, "phut": k, "n_luot": len(rr),
                "sinh_tps": mq("sinh_tps", rr), "ti_le": st.mean(r["ti_le"] for r in rr),
                "xung_a73_mhz": mq("xung_a73_tb_mhz", rr), "nhiet_tt_max": max(so(r["nhiet_tt_cuoi"]) for r in rr),
                "headroom": mq("headroom_cuoi", rr), "chip_c": st.mean(chip) if chip else float("nan"),
                "nhiet_pin": mq("nhiet_pin_cuoi", rr), "p_tb_w": mq("p_tb_w", rr),
            })
    key = lambda x: (THU_TU.index(x["cau_hinh"]) if x["cau_hinh"] in THU_TU else 99, x["thu_muc"])
    tong.sort(key=key)
    return luot_out, phut_out, tong


def in_bang(tong):
    ten = lambda s: s.replace("qwen2.5-", "").replace("-instruct", "")
    print("\n### RQ3: chạy liên tục (prompt 128 + sinh 128, không nghỉ)\n")
    print("| Cấu hình | Lượt | Phút | Sinh 3 đầu | Sinh 3 cuối | Cuối so đầu | Bắt đầu giảm (lượt, phút) | "
          "Nóng đầu (phút) | Nhiệt max | Xung A73 đầu → cuối | Chip °C đầu → max | Headroom đầu → cuối | "
          "Pin | J/token đầu → cuối |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: | ---: | --- | --- | --- | --- | --- |")
    for d in tong:
        g = (f'{d["bat_dau_giam_luot"]}, {vn(d["bat_dau_giam_phut"], 1)}' if d["bat_dau_giam_luot"] != "" else "không giảm")
        print(f'| {ten(d["cau_hinh"])} | {d["n_luot"]} | {vn(d["thoi_gian_phut"], 1)} | {vn(d["sinh_tps_3_dau"])} | '
              f'{vn(d["sinh_tps_3_cuoi"])} | {vn(d["cuoi_so_dau_pct"], 1)}% | {g} | {vn(d["nong_dau_phut"], 1) or "—"} | '
              f'{vn(d["nhiet_tt_max"], 0)} | {vn(d["xung_a73_3_dau"], 0)} → {vn(d["xung_a73_3_cuoi"], 0)} | '
              f'{vn(d["chip_c_dau"], 1)} → {vn(d["chip_c_max"], 1)} | {vn(d["headroom_dau"], 3)} → {vn(d["headroom_cuoi"], 3)} | '
              f'{vn(d["pin_dau"], 0)} → {vn(d["pin_cuoi"], 0)}% | {vn(d["j_tok_3_dau"], 3)} → {vn(d["j_tok_3_cuoi"], 3)} |')
    for d in tong:
        if d["so_ma_bam"] != 1 or d["n_loai"]:
            print(f'CẢNH BÁO {d["tag"]}: {d["so_ma_bam"]} mã băm token khác nhau, {d["n_loai"]} lượt không hợp lệ.')
        if d["thoi_gian_phut"] < 19:
            print(f'CẢNH BÁO {d["tag"]}: chỉ chạy {vn(d["thoi_gian_phut"], 1)} phút.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--ten", required=True)
    a = ap.parse_args()
    luot, phut, tong = phan_tich(doc(a.dirs))
    if not tong:
        raise SystemExit("Không có lần mở app rq3 nào đủ lượt.")
    res = Path(a.dirs[0]).parent
    cols = list(luot[0].keys()) + [k for k in ("j_tok_luot", "p_tb_w") if k not in luot[0]]
    ghi_csv(res / f"rq3-luot-{a.ten}.csv", luot, cols)
    ghi_csv(res / f"rq3-theo-phut-{a.ten}.csv", phut)
    ghi_csv(res / f"rq3-tong-hop-{a.ten}.csv", tong)
    in_bang(tong)
    print(f"\nĐã ghi rq3-luot-{a.ten}.csv, rq3-theo-phut-{a.ten}.csv, rq3-tong-hop-{a.ten}.csv vào {res}")


if __name__ == "__main__":
    main()
