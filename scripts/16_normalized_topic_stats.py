# -*- coding: utf-8 -*-
"""
16_normalized_topic_stats.py
============================
修复一个方法论问题：topic_statistics 中的 avg_rating 是跨年原始尺度混合
（2020 是 1-8，2021-2025 是 1-10，2026 含 0），跨年直接平均会失真。

本脚本为每篇论文计算"年内标准化评分"（z-score 与百分位），
再按主题聚合，得到可跨年比较的主题评分水平。

输出：
  results/topic_model_2020_2026/topic_statistics_normalized.csv
  results/topic_model_2020_2026/papers_rating_normalized.csv
"""
import csv, json, sys, statistics
from pathlib import Path
from collections import defaultdict, Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RESEARCH_DIR = Path(__file__).resolve().parent.parent
TM = RESEARCH_DIR / "results" / "topic_model_2020_2026"
YEARS = [2020, 2021, 2022, 2023, 2024, 2025, 2026]


def fnum(x):
    try:
        v = float(x)
        return v
    except Exception:
        return None


def main():
    papers = []
    with open(TM / "papers_with_topics_2020_2026.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r["year"] = int(r["year"]); r["topic"] = int(r["topic"])
            r["ar"] = fnum(r.get("avg_rating"))
            papers.append(r)

    # 年内均值和标准差（基于有评分的论文）
    by_year = defaultdict(list)
    for r in papers:
        if r["ar"] is not None:
            by_year[r["year"]].append(r["ar"])
    year_mu = {y: statistics.mean(v) for y, v in by_year.items()}
    year_sd = {y: (statistics.pstdev(v) or 1.0) for y, v in by_year.items()}
    # 年内百分位（论文级 avg_rating 在当年分布中的位置）
    year_sorted = {y: sorted(v) for y, v in by_year.items()}

    def pctile(y, val):
        arr = year_sorted[y]; n = len(arr)
        if n == 0:
            return None
        import bisect
        return bisect.bisect_left(arr, val) / n

    for r in papers:
        if r["ar"] is None:
            r["z"] = ""; r["pct"] = ""
        else:
            r["z"] = round((r["ar"] - year_mu[r["year"]]) / year_sd[r["year"]], 4)
            r["pct"] = round(pctile(r["year"], r["ar"]), 4)
    with open(TM / "papers_rating_normalized.csv", "w", encoding="utf-8-sig", newline="") as f:
        cols = list(papers[0].keys())
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader(); w.writerows(papers)

    # 主题聚合
    agg = defaultdict(lambda: {"n": 0, "z": [], "pct": [], "accept": 0, "reject": 0,
                               "unknown": 0, "years": Counter()})
    for r in papers:
        a = agg[r["topic"]]
        a["n"] += 1
        if r["z"] != "":
            a["z"].append(r["z"]); a["pct"].append(r["pct"])
        c = r.get("decision_category")
        if c == "Accept": a["accept"] += 1
        elif c == "Reject": a["reject"] += 1
        else: a["unknown"] += 1
        a["years"][r["year"]] += 1

    # 主题名
    tname = {}
    with open(TM / "topic_statistics_2020_2026.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            tname[int(r["topic"])] = r.get("topic_name", "")

    out = []
    for t, a in sorted(agg.items(), key=lambda kv: -kv[1]["n"]):
        known = a["accept"] + a["reject"]
        out.append({
            "topic": t,
            "topic_name": tname.get(t, ""),
            "paper_count": a["n"],
            "share": round(a["n"] / len(papers), 5),
            "avg_rating_zscore_within_year": round(statistics.mean(a["z"]), 4) if a["z"] else "",
            "avg_rating_pct_within_year": round(statistics.mean(a["pct"]), 4) if a["pct"] else "",
            "rating_n": len(a["z"]),
            "accept": a["accept"], "reject": a["reject"], "unknown_decision": a["unknown"],
            "acceptance_rate_known_only": round(a["accept"] / known, 4) if known else "",
            "year_distribution": json.dumps(dict(a["years"]), ensure_ascii=False),
        })
    with open(TM / "topic_statistics_normalized.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader(); w.writerows(out)
    print(f"年内标准化主题统计 -> {TM/'topic_statistics_normalized.csv'}")
    print("评分水平最高主题 Top8（年内 z-score）：")
    for r in sorted(out, key=lambda x: (x["avg_rating_zscore_within_year"] or -9), reverse=True)[:8]:
        print(f"  T{r['topic']:>3} {r['topic_name'][:42]:42s} z={r['avg_rating_zscore_within_year']:+.3f} n={r['paper_count']}")


if __name__ == "__main__":
    main()
