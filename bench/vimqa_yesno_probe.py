"""Kiểm tra câu có/không của VIMQA bằng xác suất token đầu tiên, tách khả năng phân biệt khỏi độ lệch.

Vì sao: chấm greedy (bench/vimqa_eval.py) chỉ thấy mô hình trả lời "đúng" hay "không". Đáp án đúng chiếm
khoảng 81% câu có/không, nên một mô hình luôn trả lời "đúng" đã được ~81%, còn mô hình nghiêng về "không"
bị điểm thấp dù có thể vẫn phân biệt được câu nào đúng, câu nào sai. Script này hỏi đúng prompt của
vimqa_eval.py (cùng chat template, cùng lời dặn), sinh 1 token, đọc top-k logprob của token đầu và tính
  score = log P(đáp "đúng") − log P(đáp "không")
với P(đáp "đúng") = tổng xác suất các token đầu là tiền tố của "đúng"/"có"/"phải"/"vâng", P(đáp "không") =
tổng các token là tiền tố của "không"/"sai". Chỉ số:
- AUC: xác suất một câu có đáp án "đúng" được chấm score cao hơn một câu có đáp án "không" (0,5 = đoán
  mò, 1 = phân biệt hoàn hảo), KHÔNG phụ thuộc ngưỡng nên không bị độ lệch ảnh hưởng. KTC 95% bootstrap.
- Độ lệch: trung vị score (dương = nghiêng "đúng", âm = nghiêng "không").
- Độ chính xác greedy (ngưỡng 0) và độ chính xác cân bằng (trung bình độ chính xác trên hai nhóm đáp án).
Câu có/không nhận theo hình thức câu hỏi (như --only-yesno), chỉ giữ câu có đáp án có/không.

Không lưu nội dung câu hỏi hay đoạn văn, chỉ id, đáp án, xác suất.

Ví dụ:
  python -I -X utf8 bench/vimqa_yesno_probe.py --backend cuda --models qwen2.5-1.5b-instruct-fp16 qwen2.5-3b-instruct-q4_k_m
  python -I -X utf8 bench/vimqa_yesno_probe.py --summarize bench/results/vimqa-yesno-probe-cuda-dung-<thời gian>
"""

import argparse
import json
import math
import random
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import vimqa_eval as ve  # noqa: E402

YES_HEADS = ("đúng", "có", "phải", "vâng")
NO_HEADS = ("không", "sai")
FLOOR = 1e-9  # xác suất gán cho lớp không có token nào trong top-k


def token_class(tok: str) -> str | None:
    t = ve.normalize(tok)
    if not t:
        return None
    y = any(h.startswith(t) for h in YES_HEADS)
    n = any(h.startswith(t) for h in NO_HEADS)
    return "yes" if y and not n else "no" if n and not y else None


def probe_one(base: str, it: dict, instr: str, top: int) -> dict:
    payload = {"messages": [{"role": "user", "content": ve.build_prompt(it, instr)}], "temperature": 0, "top_k": 1,
               "max_tokens": 1, "logprobs": True, "top_logprobs": top, "cache_prompt": False}
    res = ve.post_json(base + "/v1/chat/completions", payload)
    tops = res["choices"][0]["logprobs"]["content"][0]["top_logprobs"]
    p = {"yes": 0.0, "no": 0.0}
    for t in tops:
        c = token_class(t["token"])
        if c:
            p[c] += math.exp(t["logprob"])
    gold = "yes" if ve.normalize(it["answer"]) in ("đúng", "có") else "no"
    return {"id": it["id"], "gold": gold, "p_yes": round(p["yes"], 6), "p_no": round(p["no"], 6),
            "score": round(math.log(max(p["yes"], FLOOR)) - math.log(max(p["no"], FLOOR)), 4),
            "top": [[t["token"], round(t["logprob"], 3)] for t in tops[:5]]}


def auc(rows: list[dict]) -> float:
    pos = [r["score"] for r in rows if r["gold"] == "yes"]
    neg = [r["score"] for r in rows if r["gold"] == "no"]
    if not pos or not neg:
        return float("nan")
    wins = sum((a > b) + 0.5 * (a == b) for a in pos for b in neg)
    return wins / (len(pos) * len(neg))


def metrics(rows: list[dict], reps: int = 2000, seed: int = 2026) -> dict:
    rng = random.Random(seed)
    boots = sorted(auc([rng.choice(rows) for _ in rows]) for _ in range(reps))
    pos = [r for r in rows if r["gold"] == "yes"]
    neg = [r for r in rows if r["gold"] == "no"]
    acc_pos = sum(r["score"] > 0 for r in pos) / len(pos)
    acc_neg = sum(r["score"] <= 0 for r in neg) / len(neg)
    scores = sorted(r["score"] for r in rows)
    return {"n": len(rows), "n_yes": len(pos), "n_no": len(neg), "auc": round(auc(rows), 4),
            "auc_ci": [round(boots[int(0.025 * reps)], 4), round(boots[int(0.975 * reps) - 1], 4)],
            "median_score": round(scores[len(scores) // 2], 3),
            "acc": round((acc_pos * len(pos) + acc_neg * len(neg)) / len(rows), 4),
            "acc_yes": round(acc_pos, 4), "acc_no": round(acc_neg, 4),
            "balanced_acc": round((acc_pos + acc_neg) / 2, 4),
            "no_class_in_topk": sum(r["p_yes"] == 0 and r["p_no"] == 0 for r in rows)}


def run_model(model: Path, items: list[dict], args, out_dir: Path) -> dict:
    out = out_dir / f"{model.stem}.jsonl"
    done = {}
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done[r["id"]] = r
    todo = [it for it in items if it["id"] not in done]
    if todo:
        server = args.server or ve.DEFAULT_SERVERS[args.backend]
        ngl = args.ngl or ("0" if args.backend == "cpu" else "auto")
        log = (out_dir / f"{model.stem}.server.log").open("a", encoding="utf-8")
        cmd = [str(server), "-m", str(model), "--port", str(args.port), "--host", "127.0.0.1", "-c", str(args.ctx),
               "-t", str(args.threads), "-np", "1", "-ngl", ngl, "--temp", "0", "--seed", "2026", "--no-webui"]
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        base = f"http://127.0.0.1:{args.port}"
        try:
            ve.wait_ready(base, proc)
            with urllib.request.urlopen(base + "/props", timeout=10) as r:
                served = Path(str(json.loads(r.read().decode("utf-8")).get("model_path", ""))).name
            if proc.poll() is not None or served != model.name:
                raise RuntimeError(f"Cổng {args.port} đang bị server khác giữ (mô hình: {served or '?'})")
            t0 = time.time()
            with out.open("a", encoding="utf-8") as fo:
                for it in todo:
                    r = probe_one(base, it, args.yesno_instr, args.top)
                    done[it["id"]] = r
                    fo.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"  {model.stem}: {len(todo)} câu, {time.time() - t0:.0f} s", flush=True)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
            log.close()
    return metrics([done[it["id"]] for it in items])


def print_table(res: dict) -> None:
    print("| Mô hình | AUC | KTC 95% | Trung vị score | Đúng (greedy) | Đúng nhóm \"đúng\" | Đúng nhóm \"không\" | Đúng cân bằng |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    for m, x in res.items():
        print(f"| {m} | {x['auc']:.3f} | {x['auc_ci'][0]:.3f}–{x['auc_ci'][1]:.3f} | {x['median_score']:+.2f} | "
              f"{100 * x['acc']:.1f} | {100 * x['acc_yes']:.1f} | {100 * x['acc_no']:.1f} | {100 * x['balanced_acc']:.1f} |")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ve.DEFAULT_DATA)
    ap.add_argument("--model-dir", type=Path, default=Path("C:/Users/doubl/dev/models"))
    ap.add_argument("--models", nargs="+", default=[])
    ap.add_argument("--backend", choices=["cpu", "cuda"], default="cuda")
    ap.add_argument("--server", type=Path, default=None)
    ap.add_argument("--ngl", default=None)
    ap.add_argument("--yesno-instr", choices=sorted(ve.YESNO_INSTR), default="dung")
    ap.add_argument("--top", type=int, default=20, help="số token top-k logprob")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--ctx", type=int, default=4096)
    ap.add_argument("--port", type=int, default=8093)
    ap.add_argument("--out", type=Path, default=None, help="thư mục kết quả (mặc định tạo mới; đưa thư mục cũ để chạy tiếp)")
    ap.add_argument("--summarize", type=Path, default=None, help="chỉ tính lại chỉ số từ một thư mục kết quả")
    args = ap.parse_args()

    items = [it for it in ve.load_items(args.data)
             if ve.is_yesno_question(it["question"]) and ve.normalize(it["answer"]) in ("đúng", "có", "không")]
    items.sort(key=lambda it: it["id"])
    if args.summarize:
        res = {}
        for f in sorted(args.summarize.glob("*.jsonl")):
            res[f.stem] = metrics([json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()])
        print_table(res)
        return 0
    out_dir = args.out or (ve.DEFAULT_OUT /
                           f"vimqa-yesno-probe-{ve.backend_tag(args)}{args.yesno_instr}-{datetime.now():%Y%m%d-%H%M%S}")
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"{len(items)} câu có/không; kết quả: {out_dir}")
    res = {}
    for m in args.models:
        model = args.model_dir / (m if m.endswith(".gguf") else m + ".gguf")
        res[model.stem] = run_model(model, items, args, out_dir)
    (out_dir / "summary.json").write_text(json.dumps(
        {"yesno_instr": args.yesno_instr, "prompt_version": ve.PROMPT_VERSION, "backend": args.backend,
         "top_logprobs": args.top, "data": args.data.name, "results": res}, ensure_ascii=False, indent=2), encoding="utf-8")
    print_table(res)
    return 0


if __name__ == "__main__":
    sys.exit(main())
