"""So câu trả lời Vi-MQA chạy NGAY TRÊN Galaxy A51 (bench/a51_vmlu_subset.sh) với câu trả lời của cùng
tệp GGUF chạy trên máy tính (CPU x64, lượt dev+valid của bench/vmlu_mqa.py), trên đúng các câu của tập con.

Ra: bench/results/vmlu-mqa-valid-a51-vs-pc.csv (mỗi mô hình một dòng) và in danh sách câu lệch (chỉ id/đáp án).
McNemar chính xác tính trên các câu mà đúng/sai khác nhau giữa hai máy; dòng "tong" gộp cả 5 mô hình.

  python -I -X utf8 bench/a51_compare.py
"""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vmlu_compare import mcnemar_exact  # noqa: E402

RES = Path(__file__).resolve().parent / "results"
PREFIX = "vmlu-mqa-valid-format-a51-"


def load(d: Path) -> dict:
    out = {}
    for line in (d / "answers.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            out[r["id"]] = r
    return out


def main() -> int:
    rows, tot = [], {"n": 0, "same": 0, "a51": 0, "pc": 0, "b": 0, "c": 0}
    for d in sorted(p for p in RES.glob(PREFIX + "*") if (p / "summary.json").exists()):
        s = json.loads((d / "summary.json").read_text(encoding="utf-8"))
        if not s.get("complete"):
            print(f"Bỏ {d.name}: chưa chạy xong")
            continue
        model = d.name[len(PREFIX):-16]
        pcs = sorted(RES.glob(f"vmlu-mqa-devvalid-format-{model}-2*"))
        if not pcs:
            print(f"Bỏ {model}: không có lượt máy tính để so")
            continue
        P, C = load(d), load(pcs[-1])
        ids = sorted(P)
        same = sum(P[i]["pred"] == C[i]["pred"] for i in ids)
        a51 = sum(bool(P[i]["correct"]) for i in ids)
        pc = sum(bool(C[i]["correct"]) for i in ids)
        b = sum(bool(C[i]["correct"]) and not P[i]["correct"] for i in ids)  # máy tính đúng, A51 sai
        c = sum(bool(P[i]["correct"]) and not C[i]["correct"] for i in ids)  # A51 đúng, máy tính sai
        diff = [f"{i}:pc={C[i]['pred']}/a51={P[i]['pred']}/gold={C[i]['gold']}" for i in ids if P[i]["pred"] != C[i]["pred"]]
        print(f"{model:32s} giống {same}/{len(ids)}  đúng A51 {a51}  đúng PC {pc}  lệch: {' '.join(diff)}")
        rows.append({"model": model, "n": len(ids), "same_pred": same, "same_pct": round(100 * same / len(ids), 1),
                     "correct_a51": a51, "correct_pc": pc, "pc_only_correct": b, "a51_only_correct": c,
                     "mcnemar_p": round(mcnemar_exact(b, c), 4), "server_build": s.get("server_build"),
                     "a51_run": d.name, "pc_run": pcs[-1].name})
        for k, v in (("n", len(ids)), ("same", same), ("a51", a51), ("pc", pc), ("b", b), ("c", c)):
            tot[k] += v
    if not rows:
        return 1
    rows.append({"model": "tong", "n": tot["n"], "same_pred": tot["same"],
                 "same_pct": round(100 * tot["same"] / tot["n"], 1), "correct_a51": tot["a51"],
                 "correct_pc": tot["pc"], "pc_only_correct": tot["b"], "a51_only_correct": tot["c"],
                 "mcnemar_p": round(mcnemar_exact(tot["b"], tot["c"]), 4), "server_build": "", "a51_run": "",
                 "pc_run": ""})
    t = rows[-1]
    print(f"Tổng: giống {t['same_pred']}/{t['n']} ({t['same_pct']}%), đúng A51 {t['correct_a51']} / PC {t['correct_pc']},"
          f" McNemar p={t['mcnemar_p']}")
    out = RES / "vmlu-mqa-valid-a51-vs-pc.csv"
    with out.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"Đã ghi {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
