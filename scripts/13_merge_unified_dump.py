# -*- coding: utf-8 -*-
"""
13_merge_unified_dump.py
========================
把 11_ingest 产出的 7 个年份表 dump_{year}_papers.csv 合并成一张
七年统一论文库，作为主题建模（脚本 12）的输入。

输出：results/yearly_unified/papers_unified_dump_2020_2026.csv
      results/yearly_unified/reviews_unified_dump_2020_2026.csv
      results/yearly_unified/year_summary_dump_2020_2026.csv
      results/yearly_unified/unified_quality_report.json
"""
import csv, json, sys
from pathlib import Path
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RESEARCH_DIR = Path(__file__).resolve().parent.parent
IN_DIR = RESEARCH_DIR / "results" / "yearly_unified"
YEARS = [2020, 2021, 2022, 2023, 2024, 2025, 2026]


def main():
    papers, reviews = [], []
    year_stats = []
    for y in YEARS:
        pf = IN_DIR / f"dump_{y}_papers.csv"
        rf = IN_DIR / f"dump_{y}_reviews.csv"
        if not pf.exists():
            print(f"[WARN] 缺 {pf.name}")
            continue
        with open(pf, encoding="utf-8-sig", newline="") as f:
            yr = list(csv.DictReader(f))
        papers.extend(yr)

        rated = [r for r in yr if (r.get("avg_rating") or "") != ""]
        cats = Counter(r.get("decision_category", "") for r in yr)
        known = cats.get("Accept", 0) + cats.get("Reject", 0)
        yr_reviews = []
        if rf.exists():
            with open(rf, encoding="utf-8-sig", newline="") as f:
                yr_reviews = list(csv.DictReader(f))
        fld_dist = Counter(r.get("rating_field", "") for r in yr_reviews if r.get("rating_field"))
        year_stats.append({
            "year": y,
            "papers": len(yr),
            "with_title": sum(1 for r in yr if r.get("title")),
            "with_abstract": sum(1 for r in yr if r.get("abstract")),
            "with_review": sum(1 for r in yr if r.get("has_reviews") == "True"),
            "papers_with_valid_rating": len(rated),
            "accept": cats.get("Accept", 0),
            "reject": cats.get("Reject", 0),
            "unknown_decision": cats.get("Unknown", 0),
            "withdraw": cats.get("Withdraw", 0),
            "desk_reject": cats.get("Desk_Reject", 0),
            "acceptance_rate_known_only": round(cats.get("Accept", 0) / known, 4) if known else "",
            "rating_fields": json.dumps(dict(fld_dist), ensure_ascii=False),
        })
        # 评审明细随后统一 append
        reviews.extend(yr_reviews)
        print(f"[{y}] papers={len(yr)} accept={cats.get('Accept',0)} "
              f"reject={cats.get('Reject',0)} unknown={cats.get('Unknown',0)} "
              f"rate={year_stats[-1]['acceptance_rate_known_only']}")

    # 去重（按 year+forum_id）
    seen = set(); uniq = []
    dup = 0
    for r in papers:
        k = (r.get("year"), r.get("forum_id"))
        if k in seen:
            dup += 1; continue
        seen.add(k); uniq.append(r)

    pf = IN_DIR / "papers_unified_dump_2020_2026.csv"
    with open(pf, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(uniq[0].keys()))
        w.writeheader(); w.writerows(uniq)
    rf = IN_DIR / "reviews_unified_dump_2020_2026.csv"
    with open(rf, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(reviews[0].keys()))
        w.writeheader(); w.writerows(reviews)
    sf = IN_DIR / "year_summary_dump_2020_2026.csv"
    with open(sf, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(year_stats[0].keys()))
        w.writeheader(); w.writerows(year_stats)

    rep = {
        "papers_total": len(uniq),
        "papers_raw_total": len(papers),
        "duplicates_removed": dup,
        "reviews_total": len(reviews),
        "reviews_with_numeric_rating": sum(1 for r in reviews if (r.get("rating_numeric") or "") != ""),
        "years": year_stats,
        "notes": [
            "论坛(Forum)为基本单元；每篇论文唯一 forum_id。",
            "Unknown Decision 不并入 Reject；缺失评分不填 0。",
            "评分尺度跨年不同，仅在同一年内比较。",
            "acceptance_rate_known_only 的分母为 Accept+Reject（不含 Unknown）。",
        ],
    }
    (IN_DIR / "unified_quality_report.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n总论文 {len(uniq)}（去重 {dup}），评审 {len(reviews)}")
    print(f"统一库: {pf}")


if __name__ == "__main__":
    main()
