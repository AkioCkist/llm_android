"""Đọc hiểu tiếng Việt (VIMQA, cấu hình gold_only) cho một tệp GGUF bằng llama-server của llama.cpp, trên máy tính.

Đây là phép đo BỔ SUNG, khác bài 12 (VMLU): Vi-SQuAD của VMLU chưa tải được vì trang vmlu.ai lỗi,
nên dùng VIMQA (Le và cộng sự, LREC 2022; Hugging Face nguyenlab/vimqa, giấy phép CC BY-NC-SA 4.0).
Cấu hình gold_only: mỗi câu kèm 1–2 đoạn văn Wikipedia tiếng Việt chứa thông tin cần thiết (không có
đoạn gây nhiễu), câu trả lời là một cụm từ trong đoạn văn hoặc "đúng"/"không" (câu hỏi có/không).

Cách hỏi: chat template của tệp GGUF, nhiệt độ 0 (greedy), tối đa 32 token, tuần tự (song song làm đổi
kết quả), cùng llama-server như bench/vmlu_mqa.py. Prompt tiếng Việt (PROMPT_VERSION): đưa các đoạn văn
(tiêu đề + nội dung), câu hỏi, yêu cầu trả lời rất ngắn bằng cụm từ trích từ đoạn văn, hoặc chỉ
"đúng"/"không" với câu hỏi có/không.

Chấm (kiểu SQuAD/HotpotQA): lấy dòng đầu câu trả lời, bỏ tiền tố "Trả lời:"; chuẩn hoá cả câu trả lời
và đáp án: chữ thường (Unicode NFC), bỏ dấu câu, gộp khoảng trắng; GIỮ dấu tiếng Việt. Không bỏ mạo từ
(tiếng Việt không có "a/an/the"). Câu trả lời có/không: nếu câu trả lời bắt đầu bằng "đúng", "có",
"phải", "vâng" và chỉ có từ đó (hoặc từ đó rồi dấu phẩy/chấm và phần giải thích) thì quy về "đúng";
tương tự "không", "sai" quy về "không". Quy tắc này áp dụng như nhau cho mọi mô hình.
- EM: 1 nếu chuỗi chuẩn hoá trùng hẳn.
- F1: F1 theo từ (tách theo khoảng trắng) giữa câu trả lời và đáp án đã chuẩn hoá; với câu có/không,
  như HotpotQA, khác nhau thì F1 = 0.

Không phân phối lại dữ liệu: kết quả chỉ lưu id, đáp án, câu trả lời của mô hình, điểm; không lưu nội
dung câu hỏi hay đoạn văn.

Chạy tiếp được như bench/vmlu_mqa.py (--resume auto).
So sánh ghép cặp với FP16 cùng cỡ: --compare (bootstrap ghép cặp trên F1 và EM, McNemar chính xác trên EM).
--backend cuda: chạy trên GPU NVIDIA bằng bản build CUDA chính thức của llama.cpp (cùng b13004), -ngl auto
(llama.cpp tự đặt số lớp lên GPU cho vừa bộ nhớ). Thư mục kết quả có thêm chữ "cuda-" sau tên tập dữ liệu
và --compare --backend cuda chỉ so các lần chạy GPU với nhau (không trộn CPU với GPU).

Ví dụ:
  python -I -X utf8 bench/vimqa_eval.py --data C:/Users/doubl/dev/data/vimqa/test.jsonl \
      --model C:/Users/doubl/dev/models/qwen2.5-1.5b-instruct-q4_0.gguf --n 0 --resume auto
  python -I -X utf8 bench/vimqa_eval.py --compare
  python -I -X utf8 bench/vimqa_eval.py --backend cuda --model ... --n 0 --resume auto
  python -I -X utf8 bench/vimqa_eval.py --backend cuda --compare
"""

import argparse
import csv
import json
import random
import re
import string
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))  # python -I không thêm thư mục script vào sys.path
import vmlu_compare as vc  # noqa: E402  (dùng lại bootstrap, McNemar, Holm, tên mô hình)

PROMPT_VERSION = "vimqa-gold-vi-short-v3"
DEFAULT_SERVERS = {"cpu": Path("C:/Users/doubl/dev/llama-bin/b13004-cpu-x64/llama-server.exe"),
                   "cuda": Path("C:/Users/doubl/dev/llama-bin/b13004-cuda13.5-x64/llama-server.exe")}
DEFAULT_DATA = Path("C:/Users/doubl/dev/data/vimqa/test.jsonl")
DEFAULT_OUT = ROOT / "results"
YES_WORDS = {"đúng", "có", "phải", "vâng", "đúng vậy", "có phải", "chính xác"}
NO_WORDS = {"không", "sai", "không phải", "không đúng", "không có"}


def load_items(path: Path) -> list[dict]:
    items = []
    with path.open(encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                d = json.loads(line)
                items.append({"id": str(d["id"]), "question": d["question"], "answer": d["answer"],
                              "titles": d["context"]["title"], "sentences": d["context"]["sentences"]})
    return items


def is_yesno_question(q: str) -> bool:
    """Câu hỏi có/không nhận theo HÌNH THỨC câu hỏi (kết thúc bằng 'không?'), không dựa vào đáp án."""
    return bool(re.search(r"không\s*\??\s*$", q.strip(), flags=re.IGNORECASE))


# Lời dặn cho câu có/không. "dung" là bản chính (v3). "co" và "sai" chỉ dùng để kiểm tra độ nhạy prompt:
# "co" đổi "đúng" thành "có"; "sai" đổi "không" thành "sai" để từ trả lời "không" không trùng với chữ "không"
# ở cuối câu hỏi (postprocess quy "có" về "đúng", "sai" về "không"), mọi thứ khác giữ nguyên.
YESNO_INSTR = {"dung": "Đây là câu hỏi có/không: chỉ trả lời \"đúng\" hoặc \"không\".",
               "co": "Đây là câu hỏi có/không: chỉ trả lời \"có\" hoặc \"không\".",
               "sai": "Đây là câu hỏi có/không: chỉ trả lời \"đúng\" hoặc \"sai\"."}


def build_prompt(it: dict, yesno_instr: str = "dung") -> str:
    paras = []
    for k, (title, sents) in enumerate(zip(it["titles"], it["sentences"]), 1):
        text = " ".join(s.strip() for s in sents if s.strip())
        paras.append(f"Đoạn văn {k} ({title}): {text}")
    if is_yesno_question(it["question"]):
        instr = YESNO_INSTR[yesno_instr]
    else:
        instr = "Chỉ trả lời bằng một cụm từ ngắn trích nguyên văn từ đoạn văn, không viết thành câu, không giải thích."
    return ("Đọc các đoạn văn sau rồi trả lời câu hỏi.\n\n" + "\n\n".join(paras) +
            f"\n\nCâu hỏi: {it['question']}\n{instr}\nTrả lời:")


PUNCT = set(string.punctuation) | {"“", "”", "‘", "’", "–", "—", "…", "«", "»"}


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFC", s).lower()
    s = "".join(" " if (ch in PUNCT or unicodedata.category(ch).startswith("P")) else ch for ch in s)
    return " ".join(s.split())


def postprocess(text: str) -> str:
    """Câu trả lời thô -> cụm trả lời (chưa chuẩn hoá)."""
    t = text.strip()
    lines = [l for l in t.splitlines() if l.strip()]
    t = lines[0].strip() if lines else ""
    t = re.sub(r"^(trả lời|câu trả lời|đáp án)\s*[:：]\s*", "", t, flags=re.IGNORECASE).strip()
    # quy câu trả lời có/không về "đúng"/"không"
    m = re.match(r"^([^\W\d_]+(?:\s[^\W\d_]+)?)\s*(?:[,.;:!]|$)", t)
    if m:
        head = normalize(m.group(1))
        if head in YES_WORDS:
            return "đúng"
        if head in NO_WORDS:
            return "không"
    return t.rstrip(" .")


def em_f1(pred: str, gold: str) -> tuple[int, float]:
    p, g = normalize(pred), normalize(gold)
    em = int(p == g)
    if g in ("đúng", "không") or p in ("đúng", "không"):
        return em, float(em)
    pt, gt = p.split(), g.split()
    common = Counter(pt) & Counter(gt)
    same = sum(common.values())
    if same == 0:
        return em, 0.0
    prec, rec = same / len(pt), same / len(gt)
    return em, 2 * prec * rec / (prec + rec)


def post_json(url: str, payload: dict, timeout: float = 600) -> dict:
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def wait_ready(base: str, proc: subprocess.Popen, timeout: float = 300) -> None:
    t0 = time.time()
    while time.time() - t0 < timeout:
        if proc.poll() is not None:
            raise RuntimeError(f"llama-server thoát sớm (mã {proc.returncode})")
        try:
            with urllib.request.urlopen(base + "/health", timeout=5) as r:
                if r.status == 200:
                    return
        except (urllib.error.URLError, ConnectionError, TimeoutError):
            pass
        time.sleep(1)
    raise TimeoutError("llama-server không sẵn sàng")


def ask_one(base: str, it: dict, args) -> dict:
    payload = {"messages": [{"role": "user", "content": build_prompt(it, args.yesno_instr)}], "temperature": 0, "top_k": 1,
               "seed": args.seed, "max_tokens": args.max_tokens, "cache_prompt": False}
    t0 = time.time()
    res = post_json(base + "/v1/chat/completions", payload)
    text = res["choices"][0]["message"].get("content") or ""
    pred = postprocess(text)
    em, f1 = em_f1(pred, it["answer"])
    return {"id": it["id"], "yesno": normalize(it["answer"]) in ("đúng", "không"), "gold": it["answer"],
            "pred": pred, "em": em, "f1": round(f1, 4), "response": text,
            "prompt_tokens": res.get("usage", {}).get("prompt_tokens"),
            "completion_tokens": res.get("usage", {}).get("completion_tokens"),
            "seconds": round(time.time() - t0, 3)}


def summarize(rows: list[dict]) -> dict:
    def agg(rs):
        n = len(rs)
        return {"n": n, "em": round(100 * sum(r["em"] for r in rs) / n, 2) if n else None,
                "f1": round(100 * sum(r["f1"] for r in rs) / n, 2) if n else None}
    return {"all": agg(rows), "yesno": agg([r for r in rows if r["yesno"]]),
            "span": agg([r for r in rows if not r["yesno"]])}


def run_eval(args) -> int:
    items = load_items(args.data)
    by_id = {it["id"]: it for it in items}
    ids = sorted(by_id)
    if args.n and args.n < len(ids):
        ids = sorted(random.Random(args.seed).sample(ids, args.n))
    if args.only_yesno:
        ids = [i for i in ids if is_yesno_question(by_id[i]["question"])]
    tag = "" if not args.n or args.n >= len(items) else f"n{args.n}-"
    if args.yesno_instr != "dung" or args.only_yesno:
        tag += f"yn-{args.yesno_instr}{'-only' if args.only_yesno else ''}-"
    prefix = f"vimqa-{args.data.stem}-{backend_tag(args)}{tag}{args.model.stem}-"
    run_dir = None
    if args.resume == "auto":
        olds = sorted(d for d in args.out.glob(prefix + "*")
                      if d.is_dir() and re.fullmatch(r"\d{8}-\d{6}", d.name[len(prefix):]))
        if olds:
            run_dir = olds[-1]
            print(f"--resume auto: dùng thư mục {run_dir.name}")
    elif args.resume:
        run_dir = Path(args.resume)
    if run_dir is None:
        run_dir = args.out / f"{prefix}{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    run_dir.mkdir(parents=True, exist_ok=True)
    answers_path = run_dir / "answers.jsonl"
    done = {}
    if answers_path.exists():
        raw = answers_path.read_text(encoding="utf-8")
        bad = 0
        for line in raw.splitlines():
            if line.strip():
                try:
                    r = json.loads(line)
                    done[r["id"]] = r
                except (json.JSONDecodeError, KeyError):
                    bad += 1
        if bad or (raw and not raw.endswith("\n")):
            answers_path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in done.values()),
                                    encoding="utf-8")
    todo = [i for i in ids if i not in done]
    print(f"{len(ids)} câu, đã có {len(done)}, còn {len(todo)}; kết quả: {run_dir}")
    old_summary = run_dir / "summary.json"
    if not todo and old_summary.exists():
        try:
            if json.loads(old_summary.read_text(encoding="utf-8")).get("complete"):
                print("Đã chạy xong từ trước, bỏ qua.")
                return 0
        except json.JSONDecodeError:
            pass

    props = {}
    t_start = time.time()
    if todo:
        log = (run_dir / "llama-server.log").open("a", encoding="utf-8")
        cmd = [str(args.server), "-m", str(args.model), "--port", str(args.port), "--host", "127.0.0.1",
               "-c", str(args.ctx), "-t", str(args.threads), "-np", "1", "-ngl", str(args.ngl),
               "--temp", "0", "--seed", str(args.seed), "--no-webui"]
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        base = f"http://127.0.0.1:{args.port}"
        try:
            wait_ready(base, proc)
            try:
                with urllib.request.urlopen(base + "/props", timeout=10) as r:
                    props = json.loads(r.read().decode("utf-8"))
            except Exception:
                pass
            # Một llama-server mồ côi (từ lần chạy bị sập) có thể đang giữ cổng: khi đó server mới không mở
            # được cổng và câu hỏi sẽ đi nhầm sang server cũ, có thể là MÔ HÌNH KHÁC. Kiểm tra trước khi chấm.
            served = Path(str(props.get("model_path", ""))).name
            if proc.poll() is not None or served != args.model.name:
                raise RuntimeError(f"Cổng {args.port} đang bị một llama-server khác giữ (mô hình: {served or '?'}); "
                                   f"tắt nó rồi chạy lại (bench/vimqa_all.ps1 tự tắt server mồ côi).")
            with answers_path.open("a", encoding="utf-8") as fo:
                for k, q in enumerate(todo, 1):
                    row = ask_one(base, by_id[q], args)
                    done[q] = row
                    fo.write(json.dumps(row, ensure_ascii=False) + "\n")
                    fo.flush()
                    if k % 100 == 0 or len(todo) <= 50:
                        rate = k / (time.time() - t_start)
                        print(f"[{len(done)}/{len(ids)}] gold={row['gold']!r} pred={row['pred']!r} "
                              f"em={row['em']} f1={row['f1']:.2f}  raw={row['response'].strip()[:60]!r} "
                              f"({rate:.2f} câu/s, còn ~{(len(todo) - k) / rate / 60:.0f} phút)", flush=True)
        except KeyboardInterrupt:
            print(f"\nĐã dừng ở {len(done)}/{len(ids)} câu; chạy lại với --resume auto để làm tiếp.")
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
            log.close()

    rows = [done[i] for i in ids if i in done]
    summary = {"model": args.model.name, "data": args.data.name, "n": len(rows), "complete": len(rows) == len(ids),
               **summarize(rows),
               "truncated_at_max_tokens": sum((r.get("completion_tokens") or 0) >= args.max_tokens for r in rows),
               "prompt_version": PROMPT_VERSION, "yesno_instr": args.yesno_instr, "only_yesno": args.only_yesno, "chat_template": True, "temperature": 0,
               "max_tokens": args.max_tokens, "seed": args.seed, "threads": args.threads, "parallel": 1,
               "backend": args.backend, "ngl": args.ngl, "server": str(args.server), "server_build": props.get("build_info"),
               "wall_seconds_last_session": round(time.time() - t_start, 1), "run_dir": run_dir.name}
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def run_compare(args) -> int:
    prefix = f"vimqa-{args.data.stem}-{backend_tag(args)}"
    runs = {}
    for name, r in vc.load_runs(args.out, prefix).items():
        if re.match(r"n\d+-", name) or name.startswith(("cuda-", "yn-")):
            continue  # lần chạy thử một phần, hoặc lần chạy GPU khi đang so các lần chạy CPU
        runs[name] = r
    if not runs:
        print("Không có kết quả VIMQA nào đã chạy xong.", file=sys.stderr)
        return 2
    ids = sorted(set.intersection(*(set(r["rows"]) for r in runs.values())))
    yn = runs[next(iter(runs))]["rows"]
    groups = [("Tất cả", ids), ("Có/không", [i for i in ids if yn[i]["yesno"]]),
              ("Cụm từ", [i for i in ids if not yn[i]["yesno"]])]
    models = sorted(runs, key=lambda s: (vc.size_key(vc.parse_model(s)[0]), vc.quant_key(vc.parse_model(s)[1])))

    model_rows = []
    for name in models:
        size, quant = vc.parse_model(name)
        rows = runs[name]["rows"]
        secs = [rows[i]["seconds"] for i in ids]
        rec = {"model": name, "size": size, "quant": quant, "n": len(ids),
               "sec_per_q": round(sum(secs) / len(secs), 3), "run_dir": runs[name]["dir"]}
        for g, gids in groups:
            key = {"Tất cả": "all", "Có/không": "yesno", "Cụm từ": "span"}[g]
            f1s = [rows[i]["f1"] for i in gids]
            ems = [rows[i]["em"] for i in gids]
            lo, hi = vc.paired_bootstrap(f1s, args.reps, args.seed)  # KTC của trung bình F1 (một mẫu)
            rec[f"{key}_n"] = len(gids)
            rec[f"{key}_em"] = round(100 * sum(ems) / len(gids), 2)
            rec[f"{key}_f1"] = round(100 * sum(f1s) / len(gids), 2)
            rec[f"{key}_f1_ci_lo"] = round(100 * lo, 2)
            rec[f"{key}_f1_ci_hi"] = round(100 * hi, 2)
        model_rows.append(rec)

    comp_rows = []
    for name in models:
        size, quant = vc.parse_model(name)
        if quant == "fp16":
            continue
        base = next((b for b in models if vc.parse_model(b) == (size, "fp16")), None)
        if base is None:
            continue
        q, f = runs[name]["rows"], runs[base]["rows"]
        for g, gids in groups:
            n = len(gids)
            dF = [q[i]["f1"] - f[i]["f1"] for i in gids]
            dE = [q[i]["em"] - f[i]["em"] for i in gids]
            flo, fhi = vc.paired_bootstrap(dF, args.reps, args.seed)
            elo, ehi = vc.paired_bootstrap(dE, args.reps, args.seed)
            b = sum(q[i]["em"] and not f[i]["em"] for i in gids)
            c = sum(not q[i]["em"] and f[i]["em"] for i in gids)
            changed = sum(vc_norm(q[i]["pred"]) != vc_norm(f[i]["pred"]) for i in gids)
            comp_rows.append({
                "size": size, "quant": quant, "baseline": "fp16", "group": g, "n": n,
                "f1_quant": round(100 * sum(q[i]["f1"] for i in gids) / n, 2),
                "f1_fp16": round(100 * sum(f[i]["f1"] for i in gids) / n, 2),
                "f1_diff_pp": round(100 * sum(dF) / n, 2), "f1_ci95_lo_pp": round(100 * flo, 2),
                "f1_ci95_hi_pp": round(100 * fhi, 2),
                "em_quant": round(100 * sum(q[i]["em"] for i in gids) / n, 2),
                "em_fp16": round(100 * sum(f[i]["em"] for i in gids) / n, 2),
                "em_diff_pp": round(100 * sum(dE) / n, 2), "em_ci95_lo_pp": round(100 * elo, 2),
                "em_ci95_hi_pp": round(100 * ehi, 2),
                "em_quant_only": b, "em_fp16_only": c, "em_mcnemar_p": vc.mcnemar_exact(b, c), "p_holm": "",
                "changed_answers": changed, "model": name, "baseline_model": base})
    for size in sorted({r["size"] for r in comp_rows}):
        sel = [r for r in comp_rows if r["size"] == size and r["group"] == "Tất cả"]
        for r, p in zip(sel, vc.holm([r["em_mcnemar_p"] for r in sel])):
            r["p_holm"] = p

    stem = f"vimqa-{args.data.stem}" + ("-cuda" if args.backend == "cuda" else "")
    with (args.out / f"{stem}-models.csv").open("w", encoding="utf-8", newline="") as fo:
        w = csv.DictWriter(fo, fieldnames=list(model_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(model_rows)
    if comp_rows:
        with (args.out / f"{stem}-compare.csv").open("w", encoding="utf-8", newline="") as fo:
            w = csv.DictWriter(fo, fieldnames=list(comp_rows[0]), lineterminator="\n")
            w.writeheader()
            for r in comp_rows:
                r2 = dict(r)
                r2["em_mcnemar_p"] = f"{r['em_mcnemar_p']:.6g}"
                r2["p_holm"] = f"{r['p_holm']:.6g}" if r["p_holm"] != "" else ""
                w.writerow(r2)
    md = [f"# VIMQA gold_only test ({len(ids)} câu): đọc hiểu, so với FP16", "",
          "Tạo bởi `bench/vimqa_eval.py --compare`. Phép đo bổ sung, KHÁC bài 12. "
          f"Prompt {PROMPT_VERSION}, chat template, nhiệt độ 0, tối đa {args.max_tokens} token, llama.cpp b13004 " + ("CUDA 13.5, GPU RTX 4050 Laptop 6 GB, -ngl auto." if args.backend == "cuda" else "CPU x64."),
          "", "## Từng mô hình", "",
          "| Cỡ | Mức nén | EM (%) | F1 (%) | KTC 95% F1 | F1 có/không | F1 cụm từ | Giây/câu |",
          "|---|---|---|---|---|---|---|---|"]
    for r in model_rows:
        md.append(f"| {r['size'].upper()} | {r['quant'].upper()} | {r['all_em']:.2f} | {r['all_f1']:.2f} | "
                  f"{r['all_f1_ci_lo']:.1f}–{r['all_f1_ci_hi']:.1f} | {r['yesno_f1']:.1f} | {r['span_f1']:.1f} | "
                  f"{r['sec_per_q']:.2f} |")
    md += ["", "## So với FP16 cùng cỡ", "",
           f"Chênh lệch = bản nén − FP16 (điểm %). KTC 95%: bootstrap ghép cặp {args.reps:,} lần (seed {args.seed}). "
           "p: McNemar chính xác trên EM; p Holm trong mỗi cỡ (dòng Tất cả).", "",
           "| Cỡ | Mức nén | Nhóm | n | F1 nén | F1 FP16 | ΔF1 | KTC 95% ΔF1 | EM nén | EM FP16 | ΔEM | KTC 95% ΔEM | p (EM) | p Holm | Đổi câu trả lời |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in comp_rows:
        md.append(f"| {r['size'].upper()} | {r['quant'].upper()} | {r['group']} | {r['n']} | {r['f1_quant']:.2f} | "
                  f"{r['f1_fp16']:.2f} | {r['f1_diff_pp']:+.2f} | [{r['f1_ci95_lo_pp']:+.2f}; {r['f1_ci95_hi_pp']:+.2f}] | "
                  f"{r['em_quant']:.2f} | {r['em_fp16']:.2f} | {r['em_diff_pp']:+.2f} | "
                  f"[{r['em_ci95_lo_pp']:+.2f}; {r['em_ci95_hi_pp']:+.2f}] | {vc.fmt_p(r['em_mcnemar_p'])} | "
                  f"{vc.fmt_p(r['p_holm']) if r['p_holm'] != '' else ''} | {r['changed_answers']} |")
    (args.out / f"{stem}-compare.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0


def backend_tag(args) -> str:
    return "" if args.backend == "cpu" else f"{args.backend}-"


def vc_norm(s: str) -> str:
    return normalize(s or "")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=DEFAULT_DATA, help="tệp jsonl VIMQA gold_only (test)")
    ap.add_argument("--model", type=Path, help="tệp GGUF (tệp chia phần: trỏ vào phần 00001)")
    ap.add_argument("--backend", choices=["cpu", "cuda"], default="cpu",
                    help="cpu (mặc định, như Vi-MQA) hoặc cuda (GPU NVIDIA)")
    ap.add_argument("--server", type=Path, default=None, help="llama-server.exe (mặc định theo --backend)")
    ap.add_argument("--ngl", default=None, help="số lớp lên GPU (mặc định: 0 với cpu, auto với cuda)")
    ap.add_argument("--yesno-instr", choices=sorted(YESNO_INSTR), default="dung",
                    help="lời dặn cho câu có/không (dung = bản chính; co = kiểm tra độ nhạy)")
    ap.add_argument("--only-yesno", action="store_true", help="chỉ chạy các câu có/không (kiểm tra độ nhạy)")
    ap.add_argument("--n", type=int, default=0, help="số câu (0 = tất cả); chọn ngẫu nhiên cố định bằng seed")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--ctx", type=int, default=4096)
    ap.add_argument("--max-tokens", type=int, default=32)
    ap.add_argument("--port", type=int, default=8091)
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--resume", default=None, help="'auto' hoặc đường dẫn thư mục kết quả cũ")
    ap.add_argument("--compare", action="store_true", help="so sánh ghép cặp các kết quả đã có với FP16")
    ap.add_argument("--reps", type=int, default=10000)
    args = ap.parse_args()
    args.server = args.server or DEFAULT_SERVERS[args.backend]
    args.ngl = args.ngl or ("0" if args.backend == "cpu" else "auto")
    if args.compare:
        return run_compare(args)
    if not args.model:
        ap.error("cần --model")
    return run_eval(args)


if __name__ == "__main__":
    sys.exit(main())
