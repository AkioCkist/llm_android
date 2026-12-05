"""Tóm tắt một hay nhiều thư mục kết quả của cpufreq_run.sh.

Cách chạy: python bench/cpufreq_summary.py bench/results/cpufreq-pin-* bench/results/cpufreq-sac-*
"""
import csv
import sys
from pathlib import Path


def read_tis(path):
    d = {}
    for line in Path(path).read_text().splitlines():
        parts = line.split()
        if len(parts) == 2:
            d[int(parts[0])] = int(parts[1])  # đơn vị 10 ms
    return d


def tis_summary(before, after):
    diff = {f: after.get(f, 0) - before.get(f, 0) for f in after}
    total = sum(diff.values())
    if total == 0:
        return 0.0, 0.0, 0.0
    mean = sum(f * t for f, t in diff.items()) / total
    top = max(diff)
    share_top = diff.get(top, 0) / total
    return mean / 1e6, share_top, total / 100  # GHz, tỉ lệ thời gian ở xung cao nhất, giây


def main(dirs):
    for d in map(Path, dirs):
        print(f"== {d.name}")
        rows = [r.split() for r in (d / "freq.txt").read_text().splitlines() if len(r.split()) == 5]
        c0 = [int(r[1]) for r in rows]; m0 = [int(r[2]) for r in rows]
        c4 = [int(r[3]) for r in rows]; m4 = [int(r[4]) for r in rows]
        n = len(rows)
        dur = float(rows[-1][0]) - float(rows[0][0])
        print(f"  mẫu xung: {n} trong {dur:.0f} giây (gồm cả thời gian nghỉ giữa các test)")
        print(f"  A53 (cpu0-3): xung TB {sum(c0) / n / 1e6:.3f} GHz, trần thấp nhất {min(m0) / 1e6:.3f} GHz, trần TB {sum(m0) / n / 1e6:.3f} GHz")
        print(f"  A73 (cpu4-7): xung TB {sum(c4) / n / 1e6:.3f} GHz, trần thấp nhất {min(m4) / 1e6:.3f} GHz, trần TB {sum(m4) / n / 1e6:.3f} GHz")
        for p in ("0", "4"):
            mean, top, secs = tis_summary(read_tis(d / f"tis{p}_before.txt"), read_tis(d / f"tis{p}_after.txt"))
            print(f"  time_in_state policy{p}: xung TB {mean:.3f} GHz, {top:.0%} thời gian ở xung cao nhất, tổng {secs:.0f} s")
        with open(d / "bench.csv", encoding="utf8") as f:
            for r in csv.DictReader(f):
                kind = f"pp{r['n_prompt']}" if r["n_prompt"] != "0" else f"tg{r['n_gen']}"
                print(f"  t={r['n_threads']} {kind}: {float(r['avg_ts']):.2f} ± {float(r['stddev_ts']):.2f} token/s")


if __name__ == "__main__":
    main(sys.argv[1:])
