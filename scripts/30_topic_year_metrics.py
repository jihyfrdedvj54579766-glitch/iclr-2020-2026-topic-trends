# -*- coding: utf-8 -*-
"""
30_topic_year_metrics.py
========================
作业要求："分析不同主题的热度、平均分数、接收率" 并且 "随年份的变化"。

本脚本产出 主题 × 年份 的三张核心长表（每行一个 topic-year 单元）：

  1. topic_year_metrics.csv
       topic, topic_name, year, papers, share_of_year_papers,
       mean_rating_unified_10pt, rating_n, accept, reject, unknown,
       acceptance_rate_known_only

  2. topic_year_share_pivot.csv     (topic × year 的"热度份额"矩阵，便于看变化)
  3. topic_year_rating_pivot.csv    (topic × year 的平均分矩阵，10分制对齐)
  4. topic_year_acceptance_pivot.csv(topic × year 的接收率矩阵)

口径：
  - 热度 = 该主题在当年的论文数 / 当年全部已分配主题论文数（去 outlier）
  - 平均分 = 用 18_align 的 10 分制对齐分（跨年可比）
  - 接收率 = Accept / (Accept + Reject)，Unknown(撤回/桌拒)不入分母
    说明：撤回(Withdraw)与桌拒(Desk-Reject)既非"评审后判定不录用"，也不属于缺失，
    因此不进入录用率分母；此为主口径，全部结果均以此为准。

输入：
  results/topic_model_2020_2026/papers_with_topics_2020_2026.csv
  results/yearly_unified/papers_unified_aligned_2020_2026.csv (若存在，用于对齐分)
输出：results/topic_model_2020_2026/topic_year_*.csv
      results/topic_model_2020_2026/topic_year_metrics_summary.json
"""
import csv, json, sys
from pathlib import Path
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(__file__).resolve().parents[1]
TM = BASE / "results/topic_model_2020_2026"
YU = BASE / "results/yearly_unified"
YEARS = [2020, 2021, 2022, 2023, 2024, 2025, 2026]


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def main():
    # ---- 载入 papers_with_topics（含 topic / rating / decision）----
    src = TM / "papers_with_topics_2020_2026.csv"
    rows = []
    with open(src, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r["year"] = int(r["year"])
            r["topic"] = int(r["topic"])
            rows.append(r)
    print(f"载入 {len(rows)} 篇（含主题）")

    # ---- 若有对齐分，建立 (year, forum) -> 对齐分 映射 ----
    aligned = {}
    af = YU / "papers_unified_aligned_2020_2026.csv"
    if af.exists():
        with open(af, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                v = fnum(r.get("avg_rating_unified") or r.get("avg_rating_aligned")
                         or r.get("avg_rating_unified_10pt"))
                if v is not None:
                    aligned[(int(r["year"]), r.get("forum_id"))] = v
        print(f"载入对齐分映射 {len(aligned)} 条（来自 {af.name}）")
    else:
        print("[WARN] 未找到对齐分文件，平均分将使用原始 avg_rating（跨年慎比）")

    # ---- 主题名 ----
    tname = {}
    statf = TM / "topic_statistics_aligned.csv"
    if not statf.exists():
        statf = TM / "topic_statistics_2020_2026.csv"
    with open(statf, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            tname[int(r["topic"])] = r.get("topic_name", "")

    # ---- 聚合 topic-year ----
    cell = defaultdict(lambda: {"papers": 0, "ratings": [], "accept": 0,
                                "reject": 0, "unknown": 0})
    year_total_assigned = Counter()   # 去 outlier 的当年论文数（热度分母）
    year_total_all = Counter()        # 含 outlier 的当年论文数

    for r in rows:
        y, t = r["year"], r["topic"]
        year_total_all[y] += 1
        if t == -1:
            continue
        year_total_assigned[y] += 1
        c = cell[(t, y)]
        c["papers"] += 1
        v = aligned.get((y, r.get("forum_id")))
        if v is None:
            v = fnum(r.get("avg_rating"))
        if v is not None:
            c["ratings"].append(v)
        dc = (r.get("decision_category") or "").strip()
        if dc == "Accept":
            c["accept"] += 1
        elif dc == "Reject":
            c["reject"] += 1
        else:
            c["unknown"] += 1

    # ---- 产长表 ----
    long_rows = []
    topics = sorted({t for (t, y) in cell})
    for t in topics:
        for y in YEARS:
            c = cell.get((t, y))
            if not c or c["papers"] == 0:
                long_rows.append({
                    "topic": t, "topic_name": tname.get(t, ""), "year": y,
                    "papers": 0, "share_of_year_papers": 0.0,
                    "mean_rating_unified_10pt": "", "rating_n": 0,
                    "accept": 0, "reject": 0, "unknown": 0,
                    "acceptance_rate_known_only": "",
                })
                continue
            known = c["accept"] + c["reject"]
            denom_assigned = year_total_assigned.get(y, 0)
            long_rows.append({
                "topic": t, "topic_name": tname.get(t, ""), "year": y,
                "papers": c["papers"],
                "share_of_year_papers": round(c["papers"] / denom_assigned, 6) if denom_assigned else 0.0,
                "mean_rating_unified_10pt": round(sum(c["ratings"]) / len(c["ratings"]), 4) if c["ratings"] else "",
                "rating_n": len(c["ratings"]),
                "accept": c["accept"], "reject": c["reject"], "unknown": c["unknown"],
                "acceptance_rate_known_only": round(c["accept"] / known, 4) if known else "",
            })

    with open(TM / "topic_year_metrics.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(long_rows[0].keys()))
        w.writeheader(); w.writerows(long_rows)
    print(f"写出 topic_year_metrics.csv（{len(long_rows)} 行 = {len(topics)} 主题 × 7 年）")

    # ---- 三张透视表 ----
    def pivot(key, fname, fmt="%.4f"):
        with open(TM / fname, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["topic", "topic_name"] + [str(y) for y in YEARS])
            for t in topics:
                vals = []
                for y in YEARS:
                    c = cell.get((t, y))
                    if not c or c["papers"] == 0:
                        vals.append("")
                        continue
                    if key == "share":
                        d = year_total_assigned.get(y, 0)
                        vals.append(round(c["papers"] / d, 6) if d else 0.0)
                    elif key == "rating":
                        vals.append(round(sum(c["ratings"]) / len(c["ratings"]), 4) if c["ratings"] else "")
                    elif key == "acc_known":
                        known = c["accept"] + c["reject"]
                        vals.append(round(c["accept"] / known, 4) if known else "")
                    elif key == "acc_all":
                        vals.append(round(c["accept"] / c["papers"], 4) if c["papers"] else "")
                w.writerow([t, tname.get(t, "")] + vals)

    pivot("share", "topic_year_share_pivot.csv")
    pivot("rating", "topic_year_rating_pivot.csv")
    pivot("acc_known", "topic_year_acceptance_pivot.csv")
    print("写出 topic_year_share/rating/acceptance_pivot.csv")

    # ---- 概览：Top15 主题逐年热度/均分/接收率 ----
    top15 = sorted(topics, key=lambda t: sum(cell[(t, y)]["papers"] for y in YEARS if (t, y) in cell),
                   reverse=True)[:15]
    overview = []
    for t in top15:
        rec = {"topic": t, "topic_name": tname.get(t, "")}
        for y in YEARS:
            c = cell.get((t, y))
            if not c or c["papers"] == 0:
                rec[f"n_{y}"] = 0; rec[f"share_{y}"] = 0.0
                rec[f"rating_{y}"] = ""; rec[f"acc_{y}"] = ""
                continue
            known = c["accept"] + c["reject"]
            d = year_total_assigned.get(y, 0)
            rec[f"n_{y}"] = c["papers"]
            rec[f"share_{y}"] = round(c["papers"] / d, 6) if d else 0.0
            rec[f"rating_{y}"] = round(sum(c["ratings"]) / len(c["ratings"]), 4) if c["ratings"] else ""
            rec[f"acc_{y}"] = round(c["accept"] / known, 4) if known else ""
        overview.append(rec)

    summary = {
        "n_topics": len(topics),
        "years": YEARS,
        "outlier_count": sum(1 for r in rows if r["topic"] == -1),
        "year_total_assigned": {str(y): year_total_assigned.get(y, 0) for y in YEARS},
        "year_total_all": {str(y): year_total_all.get(y, 0) for y in YEARS},
        "top15_overview": overview,
        "notes": [
            "热度份额分母=当年已分配主题的论文数（不含 outlier）。",
            "平均分为 10 分制跨年对齐分（缺失回退到原始 avg_rating）。",
            "acceptance_rate_known_only = Accept/(Accept+Reject)，撤回与桌拒不入分母。",
        ],
    }
    (TM / "topic_year_metrics_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== Top15 主题逐年热度份额 ===")
    print(f"{'主题':<42}" + "".join(f"{y:>8}" for y in YEARS))
    for rec in overview:
        print(f"{rec['topic_name'][:42]:<42}" + "".join(f"{rec[f'share_{y}']:>8.4f}" for y in YEARS))
    print("\n=== Top15 主题逐年接收率(已知决定) ===")
    for rec in overview:
        vals = [f"{rec[f'acc_{y}']:.2f}" if rec[f'acc_{y}'] != "" else " -" for y in YEARS]
        print(f"{rec['topic_name'][:38]:<38}" + "".join(f"{v:>8}" for v in vals))
    print(f"\n汇总 -> {TM/'topic_year_metrics_summary.json'}")


if __name__ == "__main__":
    main()
