# -*- coding: utf-8 -*-
"""
14_trend_analysis_and_figures.py
================================
基于主题建模结果做七年趋势分析并出图。

输入：
  results/topic_model_2020_2026/papers_with_topics_2020_2026.csv
  results/yearly_unified/reviews_unified_dump_2020_2026.csv
输出：
  results/topic_model_2020_2026/trend_summary.json
  results/topic_model_2020_2026/rating_scale_by_year.csv
  results/topic_model_2020_2026/topic_year_matrix.csv
  results/topic_model_2020_2026/topic_trends.csv
  results/topic_model_2020_2026/figures/*.png

口径：
  - 评分尺度跨年不同 -> 逐年统计范围与均值，并给出"年内相对分位"以支持跨年对比
  - Unknown Decision 不计入录用率分母
  - Outlier(Topic -1) 单独列出，不当作主题
"""
import csv, json, sys
from pathlib import Path
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

RESEARCH_DIR = Path(__file__).resolve().parent.parent
TM_DIR = RESEARCH_DIR / "results" / "topic_model_2020_2026"
IN_PAPERS = TM_DIR / "papers_with_topics_2020_2026.csv"
IN_REVIEWS = RESEARCH_DIR / "results" / "yearly_unified" / "reviews_unified_dump_2020_2026.csv"
FIG_DIR = TM_DIR / "figures"
YEARS = [2020, 2021, 2022, 2023, 2024, 2025, 2026]

# 中文字体：跨平台探测，找不到就退回 matplotlib 默认（图例中文可能显示为方框，但不会报错）
FONT_CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",               # macOS
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",  # Linux
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "./fonts/msyh.ttc",                                  # 用户自备（放项目根 fonts/ 下）
    "C:/Windows/Fonts/msyh.ttc",                         # Windows
    "C:/Windows/Fonts/simhei.ttf",
]
for fp in FONT_CANDIDATES:
    if Path(fp).exists():
        font_manager.fontManager.addfont(fp)
        plt.rcParams["font.sans-serif"] = [font_manager.FontProperties(fname=fp).get_name()]
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 130


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    rows = []
    with open(IN_PAPERS, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            r["year"] = int(r["year"])
            r["topic"] = int(r["topic"])
            r["avg_rating_f"] = fnum(r.get("avg_rating"))
            rows.append(r)
    print(f"载入 {len(rows)} 篇（含主题）")

    # ---------- 1) 逐年评分尺度 ----------
    scale_rows = []
    rev_by_year = defaultdict(list)
    with open(IN_REVIEWS, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            v = fnum(r.get("rating_numeric"))
            if v is not None:
                rev_by_year[int(r["year"])].append(v)
    for y in YEARS:
        vs = rev_by_year.get(y, [])
        if vs:
            vs_sorted = sorted(vs)
            n = len(vs_sorted)
            scale_rows.append({
                "year": y, "n_reviews_rated": n,
                "min": min(vs), "max": max(vs),
                "mean": round(sum(vs) / n, 4),
                "p25": vs_sorted[int(n * 0.25)], "p50": vs_sorted[n // 2],
                "p75": vs_sorted[int(n * 0.75)],
                "distinct_values": len(set(vs)),
            })
        else:
            scale_rows.append({"year": y, "n_reviews_rated": 0, "min": "", "max": "",
                               "mean": "", "p25": "", "p50": "", "p75": "", "distinct_values": 0})
    with open(TM_DIR / "rating_scale_by_year.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(scale_rows[0].keys()))
        w.writeheader(); w.writerows(scale_rows)
    print("评分尺度：")
    for s in scale_rows:
        print(f"  {s['year']}: n={s['n_reviews_rated']} range=[{s['min']},{s['max']}] "
              f"mean={s['mean']} distinct={s['distinct_values']}")

    # ---------- 2) 逐年论文/录用 ----------
    year_stat = {}
    for y in YEARS:
        yr = [r for r in rows if r["year"] == y]
        cats = Counter(r.get("decision_category") for r in yr)
        known = cats.get("Accept", 0) + cats.get("Reject", 0)
        rated = [r["avg_rating_f"] for r in yr if r["avg_rating_f"] is not None]
        year_stat[y] = {
            "year": y, "papers": len(yr),
            "accept": cats.get("Accept", 0), "reject": cats.get("Reject", 0),
            "unknown": cats.get("Unknown", 0), "withdraw": cats.get("Withdraw", 0),
            "desk_reject": cats.get("Desk_Reject", 0),
            "acceptance_rate_known_only": round(cats.get("Accept", 0) / known, 4) if known else None,
            "papers_with_rating": len(rated),
            "mean_paper_rating": round(sum(rated) / len(rated), 4) if rated else None,
        }

    # ---------- 3) 主题×年度矩阵 ----------
    topic_ids = sorted({r["topic"] for r in rows})
    matrix = {t: Counter() for t in topic_ids}
    tname = {}
    for r in rows:
        matrix[r["topic"]][r["year"]] += 1
    # 主题名（从 topic_statistics 读）
    statf = TM_DIR / "topic_statistics_2020_2026.csv"
    if statf.exists():
        with open(statf, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                tname[int(r["topic"])] = r.get("topic_name", "")
    with open(TM_DIR / "topic_year_matrix.csv", "w", encoding="utf-8-sig", newline="") as f:
        cols = ["topic", "topic_name"] + [str(y) for y in YEARS] + ["total"]
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        for t in topic_ids:
            row = {"topic": t, "topic_name": tname.get(t, ""), "total": sum(matrix[t].values())}
            for y in YEARS:
                row[str(y)] = matrix[t][y]
            w.writerow(row)

    # ---------- 4) 主题趋势（新兴/衰退） ----------
    # 以"该主题占当年全部已分配论文的份额"衡量，避免总量增长带来的虚高
    assigned_by_year = Counter()
    for r in rows:
        if r["topic"] != -1:
            assigned_by_year[r["year"]] += 1
    trend_rows = []
    for t in topic_ids:
        if t == -1:
            continue
        shares = []
        for y in YEARS:
            denom = assigned_by_year.get(y, 0)
            shares.append(matrix[t][y] / denom if denom else 0.0)
        early = sum(shares[:3]) / 3      # 2020-2022
        late = sum(shares[-3:]) / 3      # 2024-2026
        trend_rows.append({
            "topic": t,
            "topic_name": tname.get(t, ""),
            "total": sum(matrix[t].values()),
            "share_early_2020_2022": round(early, 5),
            "share_late_2024_2026": round(late, 5),
            "share_delta": round(late - early, 5),
            "share_ratio": round(late / early, 3) if early > 0 else "",
            "trend": "rising" if late - early > 0.001 else ("falling" if late - early < -0.001 else "stable"),
        })
    trend_rows.sort(key=lambda x: x["share_delta"], reverse=True)
    with open(TM_DIR / "topic_trends.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(trend_rows[0].keys()))
        w.writeheader(); w.writerows(trend_rows)
    print("\n上升最快主题 Top5：")
    for r in trend_rows[:5]:
        print(f"  T{r['topic']} {r['topic_name'][:40]:40s} Δ={r['share_delta']:+.4f}")
    print("下降最快主题 Top5：")
    for r in trend_rows[-5:]:
        print(f"  T{r['topic']} {r['topic_name'][:40]:40s} Δ={r['share_delta']:+.4f}")

    # ---------- 5) 出图 ----------
    # 5.1 逐年论文数与录用率
    fig, ax1 = plt.subplots(figsize=(9, 5))
    ys = [st["papers"] for st in year_stat.values()]
    accs = [st["accept"] for st in year_stat.values()]
    rate = [st["acceptance_rate_known_only"] or 0 for st in year_stat.values()]
    ax1.bar([str(y) for y in YEARS], ys, color="#9ecae1", label="投稿论文数")
    ax1.bar([str(y) for y in YEARS], accs, color="#3182bd", label="录用论文数")
    ax1.set_ylabel("论文数")
    ax2 = ax1.twinx()
    ax2.plot([str(y) for y in YEARS], rate, "o-", color="#e6550d", label="录用率(已知决定)")
    for i, v in enumerate(rate):
        ax2.annotate(f"{v:.1%}", (i, v), textcoords="offset points", xytext=(0, 7),
                     ha="center", fontsize=8, color="#e6550d")
    ax2.set_ylabel("录用率")
    ax1.set_title("ICLR 2020-2026 逐年投稿量、录用量与录用率")
    h1, l1 = ax1.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax1.legend(h1 + h2, l1 + l2, loc="upper left", fontsize=8)
    fig.tight_layout(); fig.savefig(FIG_DIR / "01_yearly_papers_acceptance.png"); plt.close(fig)

    # 5.2 主题规模 Top20
    top = sorted([r for r in trend_rows], key=lambda x: x["total"], reverse=True)[:20]
    fig, ax = plt.subplots(figsize=(10, 7))
    labels = [f"T{r['topic']} {r['topic_name'][:38]}" for r in top][::-1]
    vals = [r["total"] for r in top][::-1]
    ax.barh(labels, vals, color="#31a354")
    for i, v in enumerate(vals):
        ax.text(v, i, f" {v}", va="center", fontsize=8)
    ax.set_title("ICLR 2020-2026 主题规模 Top20（含 outlider 之外）")
    ax.set_xlabel("论文数")
    fig.tight_layout(); fig.savefig(FIG_DIR / "02_topic_sizes_top20.png"); plt.close(fig)

    # 5.3 主题×年度热力图（Top25 主题 × 7 年）
    top25 = [r["topic"] for r in sorted(trend_rows, key=lambda x: x["total"], reverse=True)[:25]]
    data = [[matrix[t][y] for y in YEARS] for t in top25]
    fig, ax = plt.subplots(figsize=(9, 9))
    im = ax.imshow(data, aspect="auto", cmap="YlGnBu")
    ax.set_xticks(range(len(YEARS))); ax.set_xticklabels(YEARS)
    ax.set_yticks(range(len(top25)))
    ax.set_yticklabels([f"T{t} {tname.get(t,'')[:32]}" for t in top25], fontsize=7)
    for i in range(len(top25)):
        for j in range(len(YEARS)):
            ax.text(j, i, data[i][j], ha="center", va="center", fontsize=6,
                    color="white" if data[i][j] > max(max(r) for r in data) * 0.55 else "black")
    ax.set_title("ICLR 主题 × 年度论文数热力图（Top25）")
    fig.colorbar(im, ax=ax, shrink=0.6, label="论文数")
    fig.tight_layout(); fig.savefig(FIG_DIR / "03_topic_year_heatmap.png"); plt.close(fig)

    # 5.4 主题平均评分 vs 录用率（气泡=规模）
    tstat = {}
    if statf.exists():
        with open(statf, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                tstat[int(r["topic"])] = r
    xs, ys2, sizes, names = [], [], [], []
    for t in top25:
        s = tstat.get(t)
        if not s: continue
        ar = fnum(s.get("avg_rating")); acc = fnum(s.get("acceptance_rate_known_only"))
        if ar is None or acc is None: continue
        xs.append(ar); ys2.append(acc)
        sizes.append(fnum(s.get("paper_count")) or 10)
        names.append(f"T{t}")
    fig, ax = plt.subplots(figsize=(9, 6))
    sc = ax.scatter(xs, ys2, s=[v / 3 for v in sizes], alpha=0.6, color="#756bb1")
    for x, y2, n in zip(xs, ys2, names):
        ax.annotate(n, (x, y2), fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.set_xlabel("主题平均评分"); ax.set_ylabel("主题录用率(已知决定)")
    ax.set_title("主题平均评分 vs 录用率（气泡=主题规模，Top25）")
    fig.tight_layout(); fig.savefig(FIG_DIR / "04_topic_rating_vs_acceptance.png"); plt.close(fig)

    # 5.5 逐年平均评分（原始尺度）
    fig, ax = plt.subplots(figsize=(8, 5))
    mr = [year_stat[y]["mean_paper_rating"] or 0 for y in YEARS]
    ax.plot([str(y) for y in YEARS], mr, "o-", color="#d62728")
    for i, v in enumerate(mr):
        ax.annotate(f"{v:.2f}", (i, v), xytext=(0, 7), textcoords="offset points", ha="center", fontsize=8)
    ax.set_title("ICLR 逐年论文平均评分（按各年原始尺度，跨年慎比）")
    ax.set_ylabel("平均评分"); ax.set_ylim(min(mr) - 0.5, max(mr) + 0.5)
    fig.tight_layout(); fig.savefig(FIG_DIR / "05_yearly_mean_rating.png"); plt.close(fig)

    # ---------- 汇总 ----------
    summary = {
        "n_papers": len(rows),
        "n_topics": len([t for t in topic_ids if t != -1]),
        "n_outlier": sum(1 for r in rows if r["topic"] == -1),
        "year_statistics": [year_stat[y] for y in YEARS],
        "rating_scale_by_year": scale_rows,
        "rising_topics": trend_rows[:10],
        "falling_topics": trend_rows[-10:],
        "largest_topics": sorted(trend_rows, key=lambda x: x["total"], reverse=True)[:10],
        "notes": [
            "评分尺度跨年不同，逐年独立统计；跨年比较需谨慎，建议看年内相对水平。",
            "录用率分母为 Accept+Reject，不含 Unknown。",
            "Outlier(Topic -1) 不当作主题。",
            "主题趋势以‘占当年已分配论文的份额’衡量，规避总量增长影响。",
        ],
    }
    (TM_DIR / "trend_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n趋势汇总与图表已输出到 {TM_DIR}")


if __name__ == "__main__":
    main()
