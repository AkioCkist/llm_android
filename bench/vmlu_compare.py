"""So sánh ghép cặp kết quả Vi-MQA (VMLU) của các bản lượng tử hoá với bản FP16 cùng cỡ.

Đọc các thư mục bench/results/vmlu-mqa-devvalid-format-* (do bench/vmlu_mqa.py tạo, mỗi thư mục có
answers.jsonl và summary.json). Với mỗi mô hình lấy thư mục mới nhất đã chạy xong (complete = true).
Mọi mô hình được chấm trên cùng bộ câu (dev + valid, 1.047 câu), nên so sánh được theo từng câu:

- Độ chính xác (%) và khoảng tin cậy 95% Wilson của từng mô hình.
- Chênh lệch độ chính xác so với FP16 cùng cỡ (điểm %, dương = bản nén đúng nhiều hơn).
- Khoảng tin cậy 95% của chênh lệch bằng bootstrap ghép cặp: lấy mẫu lại có hoàn lại các câu
  (cùng một câu được lấy cho cả hai mô hình), 10.000 lần, seed cố định, lấy phân vị 2,5% và 97,5%.
  Mỗi nhóm môn lấy mẫu lại trong nhóm đó.
- Kiểm định McNemar chính xác (hai phía, phân phối nhị thức với p = 0,5) trên các câu chỉ một trong
  hai mô hình đúng: b = bản nén đúng, FP16 sai; c = bản nén sai, FP16 đúng.
- Số câu đổi đáp án (chữ cái trả lời khác FP16, kể cả khi cả hai cùng sai).
- p hiệu chỉnh Holm trong mỗi cỡ mô hình (dòng "Tất cả"), vì một cỡ có nhiều mức nén cùng so với FP16.

Theo cả 4 nhóm môn của VMLU (STEM, Social Science, Humanities, Other; theo hai chữ số đầu của id).

Kết quả: bench/results/vmlu-mqa-devvalid-compare.csv (so sánh), vmlu-mqa-devvalid-models.csv (từng
mô hình) và vmlu-mqa-devvalid-compare.md (cả hai bảng). Chỉ dùng thư viện chuẩn Python.

Ví dụ: python -I -X utf8 bench/vmlu_compare.py
"""

import argparse
import csv
import json
import math
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_RESULTS = ROOT / "results"
DEFAULT_MODEL_DIR = Path("C:/Users/doubl/dev/models")
CATEGORIES = ["STEM", "Social Science", "Humanities", "Other"]
QUANT_ORDER = ["fp16", "q8_0", "q6_k", "q5_k_m", "q5_0", "q4_k_m", "q4_0", "q3_k_m", "q2_k"]
NAME_RE = re.compile(r"qwen2\.5-(\d+(?:\.\d+)?b)-instruct-(.+?)(?:-(\d{5})-of-(\d{5}))?$")


def parse_model(stem: str) -> tuple[str, str]:
    """'qwen2.5-3b-instruct-fp16-00001-of-00002' -> ('3b', 'fp16')."""
    m = NAME_RE.match(stem)
    if not m:
        return "?", stem
    return m.group(1), m.group(2)


def size_key(size: str) -> float:
    try:
        return float(size.rstrip("b"))
    except ValueError:
        return 1e9


def quant_key(q: str) -> int:
    return QUANT_ORDER.index(q) if q in QUANT_ORDER else len(QUANT_ORDER)


def file_bytes(model_dir: Path, stem: str) -> int | None:
    """Dung lượng tệp GGUF; tệp chia nhiều phần thì cộng tất cả các phần."""
    m = re.match(r"(.+)-00001-of-(\d{5})$", stem)
    if m:
        parts = [model_dir / f"{m.group(1)}-{i:05d}-of-{m.group(2)}.gguf" for i in range(1, int(m.group(2)) + 1)]
    else:
        parts = [model_dir / f"{stem}.gguf"]
    if not all(p.exists() for p in parts):
        return None
    return sum(p.stat().st_size for p in parts)


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centre - half, centre + half


def mcnemar_exact(b: int, c: int) -> float:
    """p hai phía của kiểm định McNemar chính xác (nhị thức, p = 0,5)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def paired_bootstrap(diffs: list[float], reps: int, seed: int) -> tuple[float, float]:
    """Khoảng tin cậy 95% (phân vị) của trung bình hiệu từng câu, lấy mẫu lại các câu có hoàn lại."""
    n = len(diffs)
    if n == 0:
        return float("nan"), float("nan")
    rng = random.Random(seed)
    means = sorted(sum(rng.choices(diffs, k=n)) / n for _ in range(reps))
    lo = means[int(math.floor(0.025 * (reps - 1)))]
    hi = means[int(math.ceil(0.975 * (reps - 1)))]
    return lo, hi


def holm(pvals: list[float]) -> list[float]:
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    m = len(pvals)
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvals[i]))
        adj[i] = running
    return adj


def load_runs(results: Path, prefix: str) -> dict[str, dict]:
    """Mô hình -> {'dir', 'rows': {id: row}} của thư mục mới nhất đã chạy xong."""
    runs: dict[str, dict] = {}
    for d in sorted(results.glob(prefix + "*")):
        m = re.fullmatch(re.escape(prefix) + r"(.+)-(\d{8}-\d{6})", d.name)
        if not m or not d.is_dir():
            continue
        try:
            summary = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not summary.get("complete"):
            continue
        rows = {}
        for line in (d / "answers.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                rows[r["id"]] = r
        runs[m.group(1)] = {"dir": d.name, "rows": rows, "summary": summary}  # sorted: thư mục sau đè thư mục trước
    return runs


def fmt(x: float, nd: int = 2) -> str:
    return "" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.{nd}f}"


def fmt_p(p: float) -> str:
    return f"{p:.2e}" if p < 0.001 else f"{p:.3f}"


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results", type=Path, default=DEFAULT_RESULTS)
    ap.add_argument("--prefix", default="vmlu-mqa-devvalid-format-")
    ap.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR, help="để lấy dung lượng tệp GGUF")
    ap.add_argument("--reps", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out-stem", default="vmlu-mqa-devvalid")
    args = ap.parse_args()

    runs = load_runs(args.results, args.prefix)
    if not runs:
        print("Không có thư mục kết quả nào đã chạy xong.", file=sys.stderr)
        return 2
    ids = sorted(set.intersection(*(set(r["rows"]) for r in runs.values())))
    for name, r in runs.items():
        if len(r["rows"]) != len(ids):
            print(f"Cảnh báo: {name} có {len(r['rows'])} câu, chỉ dùng {len(ids)} câu chung", file=sys.stderr)
    cat_ids = {c: [i for i in ids if runs[next(iter(runs))]["rows"][i]["category"] == c] for c in CATEGORIES}
    groups = [("Tất cả", ids)] + [(c, cat_ids[c]) for c in CATEGORIES]

    models = sorted(runs, key=lambda s: (size_key(parse_model(s)[0]), quant_key(parse_model(s)[1])))

    # Bảng từng mô hình
    model_rows = []
    for name in models:
        size, quant = parse_model(name)
        rows = runs[name]["rows"]
        nbytes = file_bytes(args.model_dir, name)
        secs = [rows[i].get("seconds") for i in ids if rows[i].get("seconds") is not None]
        rec = {"model": name, "size": size, "quant": quant, "file_gb": round(nbytes / 1e9, 3) if nbytes else "",
               "n": len(ids), "unparsed": sum(rows[i]["pred"] is None for i in ids),
               "sec_per_q": round(sum(secs) / len(secs), 3) if secs else "", "run_dir": runs[name]["dir"]}
        for g, gids in groups:
            k = sum(bool(rows[i]["correct"]) for i in gids)
            lo, hi = wilson(k, len(gids))
            key = "all" if g == "Tất cả" else g
            rec[f"{key}_correct"] = k
            rec[f"{key}_n"] = len(gids)
            rec[f"{key}_acc"] = round(100 * k / len(gids), 2)
            rec[f"{key}_ci_lo"] = round(100 * lo, 2)
            rec[f"{key}_ci_hi"] = round(100 * hi, 2)
        model_rows.append(rec)

    # So sánh với FP16 cùng cỡ
    comp_rows = []
    for name in models:
        size, quant = parse_model(name)
        if quant == "fp16":
            continue
        base = next((b for b in models if parse_model(b) == (size, "fp16")), None)
        if base is None:
            print(f"{name}: chưa có FP16 cùng cỡ ({size}), bỏ qua so sánh", file=sys.stderr)
            continue
        q, f = runs[name]["rows"], runs[base]["rows"]
        for g, gids in groups:
            kq = sum(bool(q[i]["correct"]) for i in gids)
            kf = sum(bool(f[i]["correct"]) for i in gids)
            b = sum(bool(q[i]["correct"]) and not f[i]["correct"] for i in gids)
            c = sum(not q[i]["correct"] and bool(f[i]["correct"]) for i in gids)
            changed = sum(q[i]["pred"] != f[i]["pred"] for i in gids)
            diffs = [int(bool(q[i]["correct"])) - int(bool(f[i]["correct"])) for i in gids]
            lo, hi = paired_bootstrap(diffs, args.reps, args.seed)
            n = len(gids)
            comp_rows.append({
                "size": size, "quant": quant, "baseline": "fp16", "group": g, "n": n,
                "acc_quant": round(100 * kq / n, 2), "acc_fp16": round(100 * kf / n, 2),
                "diff_pp": round(100 * (kq - kf) / n, 2),
                "ci95_lo_pp": round(100 * lo, 2), "ci95_hi_pp": round(100 * hi, 2),
                "quant_only_correct": b, "fp16_only_correct": c,
                "mcnemar_p": mcnemar_exact(b, c), "p_holm": "",
                "changed_answers": changed, "changed_pct": round(100 * changed / n, 2),
                "model": name, "baseline_model": base})
    # Holm trong mỗi cỡ, chỉ dòng "Tất cả"
    for size in sorted({r["size"] for r in comp_rows}):
        sel = [r for r in comp_rows if r["size"] == size and r["group"] == "Tất cả"]
        for r, p in zip(sel, holm([r["mcnemar_p"] for r in sel])):
            r["p_holm"] = p

    out = args.results
    with (out / f"{args.out_stem}-models.csv").open("w", encoding="utf-8", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=list(model_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(model_rows)
    if comp_rows:
        with (out / f"{args.out_stem}-compare.csv").open("w", encoding="utf-8", newline="") as fo:
            w = csv.DictWriter(fo, fieldnames=list(comp_rows[0]), lineterminator="\n")
            w.writeheader()
            for r in comp_rows:
                r2 = dict(r)
                r2["mcnemar_p"] = f"{r['mcnemar_p']:.6g}"
                r2["p_holm"] = f"{r['p_holm']:.6g}" if r["p_holm"] != "" else ""
                w.writerow(r2)

    md = [f"# Vi-MQA dev + valid ({len(ids)} câu): so sánh các mức nén với FP16", "",
          "Tạo bởi `bench/vmlu_compare.py`. Prompt bài 12 (Bảng 10, 0-shot), chat template, nhiệt độ 0, "
          "grammar ép khuôn \"Đáp án đúng là: X\", llama.cpp b13004 CPU x64, 8 luồng.", "",
          "## Từng mô hình", "",
          "| Cỡ | Mức nén | Tệp (GB) | Đúng | Độ chính xác (%) | KTC 95% (Wilson) | STEM | Social Science | Humanities | Other | Không tách được | Giây/câu |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in model_rows:
        md.append(f"| {r['size'].upper()} | {r['quant'].upper()} | {fmt(r['file_gb'] or float('nan'))} | "
                  f"{r['all_correct']}/{r['all_n']} | {r['all_acc']:.2f} | {r['all_ci_lo']:.1f}–{r['all_ci_hi']:.1f} | "
                  + " | ".join(f"{r[c + '_acc']:.1f}" for c in CATEGORIES)
                  + f" | {r['unparsed']} | {fmt(r['sec_per_q'] or float('nan'))} |")
    md += ["", "## So với FP16 cùng cỡ", "",
           f"Chênh lệch = độ chính xác bản nén − FP16 (điểm %). KTC 95%: bootstrap ghép cặp {args.reps:,} lần "
           f"(seed {args.seed}). b = chỉ bản nén đúng, c = chỉ FP16 đúng; p: McNemar chính xác hai phía; "
           "p Holm: hiệu chỉnh cho nhiều mức nén cùng cỡ (chỉ dòng Tất cả). Đổi đáp án: số câu chữ cái trả lời khác FP16.",
           "", "| Cỡ | Mức nén | Nhóm | n | Bản nén (%) | FP16 (%) | Chênh lệch | KTC 95% | b | c | p | p Holm | Đổi đáp án |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in comp_rows:
        md.append(f"| {r['size'].upper()} | {r['quant'].upper()} | {r['group']} | {r['n']} | {r['acc_quant']:.2f} | "
                  f"{r['acc_fp16']:.2f} | {r['diff_pp']:+.2f} | [{r['ci95_lo_pp']:+.2f}; {r['ci95_hi_pp']:+.2f}] | "
                  f"{r['quant_only_correct']} | {r['fp16_only_correct']} | {fmt_p(r['mcnemar_p'])} | "
                  f"{fmt_p(r['p_holm']) if r['p_holm'] != '' else ''} | {r['changed_answers']} ({r['changed_pct']:.1f}%) |")
    (out / f"{args.out_stem}-compare.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print("\n".join(md))
    return 0


if __name__ == "__main__":
    sys.exit(main())
