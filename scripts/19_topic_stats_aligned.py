# -*- coding: utf-8 -*-
"""
19_topic_stats_aligned.py
=========================
主题层面的跨年对齐评分统计。

背景：脚本 12 的主题统计里 avg_rating 是跨年原始尺度混合（2020 窄档、2026 新量表），
跨年直接平均会失真。本脚本把 18 号脚本产出的"统一 10 分制"论文均分聚合到主题级，
与脚本 16 的"年内 z-score/百分位"互为印证。

输出：results/topic_model_2020_2026/topic_statistics_aligned.csv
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
YU = RESEARCH_DIR / "results" / "yearly_unified"


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def main():
    # 主题归属
    topic_of = {}
    with open(TM / "papers_with_topics_2020_2026.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            topic_of[(int(r["year"]), r.get("forum_id"))] = int(r["topic"])

    # 对齐分 + 决定
    agg = defaultdict(lambda: {"n": 0, "uni": [], "raw": [], "accept": 0, "reject": 0,
                               "unknown": 0, "years": Counter()})
    with open(YU / "papers_unified_aligned_2020_2026.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            key = (int(r["year"]), r.get("forum_id"))
            t = topic_of.get(key)
            if t is None:
                continue
            a = agg[t]
            a["n"] += 1
            a["years"][int(r["year"])] += 1
            u = fnum(r.get("avg_rating_unified"))
            rw = fnum(r.get("avg_rating"))
            if u is not None:
                a["uni"].append(u)
            if rw is not None:
                a["raw"].append(rw)
            c = r.get("decision_category")
            if c == "Accept": a["accept"] += 1
            elif c == "Reject": a["reject"] += 1
            else: a["unknown"] += 1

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
            "avg_rating_unified_10pt": round(statistics.mean(a["uni"]), 4) if a["uni"] else "",
            "avg_rating_raw_mixed": round(statistics.mean(a["raw"]), 4) if a["raw"] else "",
            "rating_n": len(a["uni"]),
            "accept": a["accept"], "reject": a["reject"], "unknown_decision": a["unknown"],
            "acceptance_rate_known_only": round(a["accept"] / known, 4) if known else "",
            "year_distribution": json.dumps(dict(a["years"]), ensure_ascii=False),
        })
    with open(TM / "topic_statistics_aligned.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader(); w.writerows(out)
    print(f"主题对齐评分统计 -> {TM/'topic_statistics_aligned.csv'}")
    print("按统一10分制评分最高的主题 Top10：")
    for r in sorted([x for x in out if x["rating_n"] >= 30],
                    key=lambda x: (fnum(x["avg_rating_unified_10pt"]) or -9), reverse=True)[:10]:
        print(f"  T{r['topic']:>3} {r['topic_name'][:40]:40s} 统一分={r['avg_rating_unified_10pt']:.3f} n={r['paper_count']}")


if __name__ == "__main__":
    main()
