"""Chấm điểm Vi-MQA (VMLU) cho một tệp GGUF bằng llama-server của llama.cpp, chạy trên máy tính.

Prompt và cách chấm theo bài 12 (Bui và cộng sự, ACL 2025, VMLU Benchmarks):
- Bảng 10, Vi-MQA 0-shot, không CoT:
  "Trả lời câu hỏi trắc nghiệm. Câu hỏi: {question} Các lựa chọn: {context} Đáp án đúng là:"
  Bản PDF không giữ chỗ xuống dòng; ở đây xuống dòng trước "Câu hỏi", "Các lựa chọn", từng lựa chọn
  và "Đáp án đúng là" (giả định, ghi trong kết quả qua PROMPT_VERSION).
- Chấm tự động: so chữ cái A–E mô hình trả lời với đáp án; câu không tách được chữ cái tính là sai.
Bài không nói nhiệt độ, số token tối đa hay có dùng chat template không. Ở đây: chat template
của tệp GGUF (mô hình Instruct), nhiệt độ 0 (greedy), tối đa 16 token.

Cách lấy đáp án (--answer-mode), thử ngày 05/12/2026:
- format (mặc định): grammar của llama.cpp ép câu trả lời theo khuôn "Đáp án đúng là: X", đúng khuôn
  mô hình vẫn tự dùng. Lý do: khi sinh tự do, 3B tự giải từng bước ở 18/100 câu test (toán, lý, hoá)
  nên không có đáp án trong 16 token. Trên các câu sinh tự do có đáp án, format trùng 81/82 (3B, test),
  45/47 (3B, valid) và 48/49 (1,5B, valid).
- free: sinh tự do rồi tách chữ cái (lần chạy thử đầu tiên).
- grammar: ép một chữ cái ngay token đầu; không dùng vì làm mô hình gần như đoán bừa (1,5B: 17/50 so với 25/50).

Dữ liệu VMLU không được đưa vào kho dự án: kết quả chỉ lưu mã câu (id), đáp án và câu trả lời
của mô hình, không lưu nội dung câu hỏi.

Tập test của VMLU ẩn đáp án: khi dữ liệu không có đáp án, script chỉ sinh câu trả lời và ghi
submission.csv (id,answer) để sinh viên tự nộp lên https://vmlu.ai/submit (kết quả chỉ người nộp xem).
Chạy dài có thể ngắt rồi chạy tiếp:
- Câu trả lời được ghi xuống answers.jsonl ngay sau từng câu, nên Ctrl+C, đóng cửa sổ hay tắt máy
  chỉ mất câu đang chạy dở.
- --resume auto: tìm thư mục kết quả mới nhất cùng tệp dữ liệu, cùng mô hình, cùng --answer-mode
  trong --out. Nếu chưa xong thì chạy tiếp các câu còn thiếu; nếu đã xong thì bỏ qua; nếu chưa có thì
  chạy mới. Dùng được cho cả vòng lặp nhiều mô hình (xem bench/vmlu_mqa_all.ps1).
- --resume <thư mục kết quả>: chạy tiếp đúng thư mục đó.

Ví dụ:
  python -I bench/vmlu_mqa.py --data C:/Users/doubl/dev/data/vmlu/vi-mqa-v1.5/valid.jsonl \
      --model C:/Users/doubl/dev/models/qwen2.5-1.5b-instruct-q4_0.gguf --n 50
"""

import argparse
import concurrent.futures as cf
import csv
import json
import random
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

PROMPT_VERSION = "vmlu-acl2025-bang10-0shot-nocot-v1"
SYSTEM_PROMPT = None  # bài 12 không nêu system prompt; để None thì dùng mặc định của chat template

ROOT = Path(__file__).resolve().parent
DEFAULT_SERVER = Path("C:/Users/doubl/dev/llama-bin/b13004-cpu-x64/llama-server.exe")
DEFAULT_SUBSET_DIR = ROOT / "vmlu"
DEFAULT_OUT = ROOT / "results"

LETTERS = "ABCDE"
VI_LETTER = r"A-Za-zÀ-ỹĐđ"


def category_of(qid: str) -> str:
    """Nhóm môn theo hai chữ số đầu của id (bảng 58 môn trong README VMLU)."""
    try:
        sid = int(str(qid).split("-")[0])
    except ValueError:
        return "?"
    if 1 <= sid <= 21:
        return "STEM"
    if 22 <= sid <= 31:
        return "Social Science"
    if 32 <= sid <= 49:
        return "Humanities"
    if 50 <= sid <= 58:
        return "Other"
    return "?"


def load_items(path: Path) -> list[dict]:
    items = []
    with path.open(encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            ans = str(d.get("answer") or "").strip().upper()[:1]
            if ans not in LETTERS:
                ans = None  # tập test ẩn đáp án
            items.append({"id": str(d["id"]), "question": d["question"],
                          "choices": [str(c) for c in d["choices"]], "answer": ans})
    return items


def pick_subset(items: list[dict], n: int, seed: int) -> list[str]:
    """Lấy n câu rải đều theo môn (xoay vòng giữa các môn), cố định bằng seed."""
    rng = random.Random(seed)
    by_subject = defaultdict(list)
    for it in items:
        by_subject[it["id"].split("-")[0]].append(it["id"])
    subjects = sorted(by_subject)
    for s in subjects:
        rng.shuffle(by_subject[s])
    rng.shuffle(subjects)
    picked, i = [], 0
    while len(picked) < min(n, len(items)):
        s = subjects[i % len(subjects)]
        if by_subject[s]:
            picked.append(by_subject[s].pop())
        i += 1
    return sorted(picked)


def build_prompt(it: dict) -> str:
    choices = "\n".join(it["choices"])
    return (f"Trả lời câu hỏi trắc nghiệm.\nCâu hỏi: {it['question']}\n"
            f"Các lựa chọn:\n{choices}\nĐáp án đúng là:")


def extract_letter(text: str, n_choices: int) -> str | None:
    valid = LETTERS[:max(1, min(n_choices, 5))]
    t = text.strip()
    m = re.search(rf"[Đđ]áp án(?: đúng)?(?: là)?\s*[:：]?\s*\(?([{valid}])(?![{VI_LETTER}])", t)
    if m:
        return m.group(1)
    m = re.search(rf"(?<![{VI_LETTER}])([{valid}])(?![{VI_LETTER}])", t)
    return m.group(1) if m else None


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
    messages = [{"role": "user", "content": build_prompt(it)}]
    if SYSTEM_PROMPT:
        messages.insert(0, {"role": "system", "content": SYSTEM_PROMPT})
    payload = {"messages": messages, "temperature": 0, "top_k": 1, "seed": args.seed,
               "max_tokens": args.max_tokens, "cache_prompt": False}
    letters = LETTERS[:len(it["choices"])]
    if args.answer_mode == "grammar":
        # chỉ cho sinh đúng một chữ cái ngay token đầu (thử nghiệm: làm mô hình gần như đoán bừa)
        payload["grammar"] = "root ::= [" + letters + "]"
        payload["max_tokens"] = 1
    elif args.answer_mode == "format":
        # ép đúng khuôn mô hình vẫn tự dùng: "Đáp án đúng là: X"; chặn việc giải từng bước
        payload["grammar"] = 'root ::= "Đáp án đúng là: " [' + letters + "]"
    t0 = time.time()
    res = post_json(base + "/v1/chat/completions", payload)
    text = res["choices"][0]["message"].get("content") or ""
    pred = extract_letter(text, len(it["choices"]))
    gold = it["answer"]
    return {"id": it["id"], "category": category_of(it["id"]), "gold": gold, "pred": pred,
            "correct": (pred == gold) if gold else None, "response": text,
            "prompt_tokens": res.get("usage", {}).get("prompt_tokens"),
            "seconds": round(time.time() - t0, 3)}


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")  # console Windows mặc định cp1252
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, type=Path, help="tệp jsonl Vi-MQA (valid/dev có đáp án, test không)")
    ap.add_argument("--model", required=True, type=Path, help="tệp GGUF")
    ap.add_argument("--server", type=Path, default=DEFAULT_SERVER, help="đường dẫn llama-server.exe")
    ap.add_argument("--n", type=int, default=50, help="số câu (0 = tất cả)")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--subset", type=Path, default=None,
                    help="tệp danh sách id; nếu chưa có thì tạo mới (mặc định bench/vmlu/<tên tệp dữ liệu>-subset-<n>-seed<seed>.txt)")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--ctx", type=int, default=4096, help="ngữ cảnh cho mỗi câu (mỗi slot)")
    ap.add_argument("--parallel", type=int, default=1, help="số câu chạy song song (số slot của llama-server)")
    ap.add_argument("--max-tokens", type=int, default=16)
    ap.add_argument("--answer-mode", choices=["free", "format", "grammar"], default="format",
                    help="free: sinh tự do rồi tách chữ cái; format: ép khuôn 'Đáp án đúng là: X'; "
                         "grammar: ép một chữ cái ngay token đầu")
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--server-url", default=None,
                    help="dùng llama-server đang chạy sẵn (vd. trên điện thoại qua adb forward: http://127.0.0.1:8095); "
                         "--model khi đó chỉ để ghi tên và kiểm tra server đang chạy đúng tệp")
    ap.add_argument("--tag", default="", help="nhãn thiết bị chèn vào tên thư mục kết quả (vd. a51)")
    ap.add_argument("--ngl", type=int, default=0, help="số lớp đưa lên GPU (bản CPU: 0)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--resume", default=None,
                    help="'auto': chạy tiếp thư mục mới nhất cùng dữ liệu, mô hình, answer-mode (bỏ qua nếu đã xong, "
                         "chạy mới nếu chưa có); hoặc đường dẫn thư mục kết quả cũ")
    args = ap.parse_args()

    items = load_items(args.data)
    if not items:
        print("Tệp dữ liệu không có câu nào.", file=sys.stderr)
        return 2
    by_id = {it["id"]: it for it in items}
    has_gold = all(it["answer"] for it in items)

    if args.n and args.n < len(items):
        subset = args.subset or DEFAULT_SUBSET_DIR / f"{args.data.stem}-subset-{args.n}-seed{args.seed}.txt"
        if subset.exists():
            ids = [l.strip() for l in subset.read_text(encoding="utf-8").splitlines() if l.strip()]
            missing = [i for i in ids if i not in by_id]
            if missing:
                print(f"{len(missing)} id trong {subset} không có trong dữ liệu, ví dụ {missing[:3]}", file=sys.stderr)
                return 2
        else:
            ids = pick_subset(items, args.n, args.seed)
            subset.parent.mkdir(parents=True, exist_ok=True)
            subset.write_text("\n".join(ids) + "\n", encoding="utf-8")
            print(f"Đã tạo danh sách câu: {subset}")
    else:
        ids = sorted(by_id)

    tag = f"{args.tag}-" if args.tag else ""
    prefix = f"vmlu-mqa-{args.data.stem}-{args.answer_mode}-{tag}{args.model.stem}-"
    run_dir = None
    if args.resume == "auto":
        olds = sorted(d for d in args.out.glob(prefix + "*")
                      if d.is_dir() and re.fullmatch(r"\d{8}-\d{6}", d.name[len(prefix):]))
        if olds:
            run_dir = olds[-1]
            print(f"--resume auto: dùng thư mục {run_dir.name}")
        else:
            print("--resume auto: chưa có lần chạy nào, chạy mới")
    elif args.resume:
        run_dir = Path(args.resume)
        if not run_dir.is_dir():
            print(f"Không thấy thư mục {run_dir}", file=sys.stderr)
            return 2
    if run_dir is not None:
        stamp = run_dir.name.rsplit("-", 2)[-2] + "-" + run_dir.name.rsplit("-", 1)[-1]
    else:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        run_dir = args.out / f"{prefix}{stamp}"
    run_dir.mkdir(parents=True, exist_ok=True)
    answers_path = run_dir / "answers.jsonl"
    done = {}
    if answers_path.exists():
        raw = answers_path.read_text(encoding="utf-8")
        bad = 0
        for line in raw.splitlines():
            if not line.strip():
                continue
            try:
                r = json.loads(line)
                done[r["id"]] = r
            except (json.JSONDecodeError, KeyError):
                bad += 1  # dòng ghi dở khi bị tắt ngang
        if bad or (raw and not raw.endswith("\n")):
            print(f"Bỏ {bad} dòng hỏng trong answers.jsonl (ghi dở khi bị ngắt), ghi lại tệp sạch")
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

    if args.server_url:
        # llama-server chạy sẵn ở nơi khác (ví dụ trên điện thoại, qua adb forward): không tự mở server
        log, proc = None, None
        base = args.server_url.rstrip("/")
    else:
        log = (run_dir / "llama-server.log").open("a", encoding="utf-8")
        cmd = [str(args.server), "-m", str(args.model), "--port", str(args.port), "--host", "127.0.0.1",
               "-c", str(args.ctx * args.parallel), "-t", str(args.threads), "-np", str(args.parallel),
               "-ngl", str(args.ngl), "--temp", "0", "--seed", str(args.seed), "--no-webui"]
        proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
        base = f"http://127.0.0.1:{args.port}"
    props = {}
    t_start = time.time()
    try:
        if proc is not None:
            wait_ready(base, proc)
        try:
            with urllib.request.urlopen(base + "/props", timeout=30) as r:
                props = json.loads(r.read().decode("utf-8"))
        except Exception:
            if args.server_url:
                raise
        if args.server_url:
            served = Path(str(props.get("model_path", "")).replace("\\", "/")).name
            if served != args.model.name:
                raise RuntimeError(f"Server {base} đang chạy mô hình {served or '?'}, không phải {args.model.name}")
        pool = cf.ThreadPoolExecutor(max_workers=args.parallel)
        try:
            with answers_path.open("a", encoding="utf-8") as fo:
                futs = [pool.submit(ask_one, base, by_id[q], args) for q in todo]
                for k, fut in enumerate(cf.as_completed(futs), 1):
                    row = fut.result()
                    done[row["id"]] = row
                    fo.write(json.dumps(row, ensure_ascii=False) + "\n")
                    fo.flush()
                    if k % 100 == 0 or len(todo) <= 200:
                        rate = k / (time.time() - t_start)
                        mark = {True: "✓", False: "✗", None: ""}[row["correct"]]
                        print(f"[{len(done)}/{len(ids)}] {row['id']} gold={row['gold']} pred={row['pred']} {mark}"
                              f"  {row['response'].strip()[:40]!r}  ({rate:.2f} câu/s, còn ~{(len(todo) - k) / rate / 60:.0f} phút)",
                              flush=True)
        except KeyboardInterrupt:
            print(f"\nĐã dừng (Ctrl+C) ở {len(done)}/{len(ids)} câu; chạy lại với --resume auto để làm tiếp.",
                  flush=True)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                proc.kill()
            log.close()

    rows = [done[i] for i in ids if i in done]
    n = len(rows)
    unparsed = sum(r["pred"] is None for r in rows)
    summary = {"model": args.model.name, "data": args.data.name, "n": n, "complete": n == len(ids),
               "unparsed": unparsed, "pred_distribution": dict(Counter(r["pred"] for r in rows))}
    if has_gold:
        correct = sum(bool(r["correct"]) for r in rows)
        by_cat = defaultdict(lambda: [0, 0])
        for r in rows:
            by_cat[r["category"]][0] += bool(r["correct"])
            by_cat[r["category"]][1] += 1
        summary.update({"correct": correct, "accuracy": round(100 * correct / n, 2) if n else None,
                        "by_category": {c: {"correct": v[0], "n": v[1], "accuracy": round(100 * v[0] / v[1], 2)}
                                        for c, v in sorted(by_cat.items())}})
    else:
        sub = run_dir / "submission.csv"
        with sub.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(["id", "answer"])
            for r in rows:
                w.writerow([r["id"], r["pred"] or ""])  # câu không tách được: để trống (tính là sai)
        summary.update({"correct": None, "accuracy": None, "submission": sub.name})
    summary.update({
        "prompt_version": PROMPT_VERSION, "chat_template": True, "temperature": 0,
        "answer_mode": args.answer_mode, "max_tokens": 1 if args.answer_mode == "grammar" else args.max_tokens, "seed": args.seed, "threads": args.threads, "parallel": args.parallel,
        "ngl": args.ngl, "server": args.server_url or str(args.server), "server_build": props.get("build_info"),
        "device": args.tag or "pc",
        "wall_seconds_last_session": round(time.time() - t_start, 1), "run_dir": run_dir.name})
    (run_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    if summary["complete"]:
        table = args.out / "vmlu-mqa-summary.csv"
        new = not table.exists()
        with table.open("a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["time", "model", "data", "n", "correct", "accuracy", "unparsed",
                            "prompt_version", "max_tokens", "seed", "run_dir", "answer_mode"])
            w.writerow([stamp, summary["model"], summary["data"], n, summary["correct"], summary["accuracy"],
                        unparsed, PROMPT_VERSION, summary["max_tokens"], args.seed, run_dir.name, args.answer_mode])

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
