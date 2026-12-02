# -*- coding: utf-8 -*-
"""
18_align_rating_scales.py
=========================
跨年评分对齐：ICLR 各年评分量表不同，原始分不可直接跨年比较。

各年实际量表（本项目数据实测）：
  2020        : 1, 3, 6, 8                       （4 档）
  2021        : 1..10                            （10 档）
  2022-2025   : 1, 3, 5, 6, 8, 10                （6 档）
  2026        : 0, 2, 4, 6, 8, 10                （6 档，新量表，见下）

对齐思路（锚定"接收门槛"两侧语义档位，映射到统一 10 分制）：
  - 2022-2025 作为参考量表（1/3/5/6/8/10），其分值与统一分一一对应。
  - 2020 的 1/3/6/8 恰为参考量表的子集 -> 恒等映射 1->1,3->3,6->6,8->8。
  - 2021 的 1..10 已含参考档位 -> 恒等映射。
  - 2026 新量表 0/2/4/6/8/10 与 2025 的 1/3/5/6/8/10 相比，
    上半段 6/8/10 不变，下半段整体下移 1 档并新增更低的 0：
        0 -> 1（强拒）、2 -> 3（拒稿）、4 -> 5（弱拒/门槛下）
    依据：HF 数据集 manifest 明确 rating_scale=[0,2,4,6,8,10] 且
          matches_iclr2025_design=false；两处公开报道亦确认此新量表。

另提供与量表无关的稳健口径：年内百分位（见脚本 16）。

输出：
  results/topic_model_2020_2026/rating_alignment_table.csv
  results/yearly_unified/reviews_unified_aligned_2020_2026.csv
  results/yearly_unified/papers_unified_aligned_2020_2026.csv
  results/topic_model_2020_2026/yearly_rating_raw_vs_aligned.csv
  results/topic_model_2020_2026/figures/06_rating_aligned.png
"""
import csv, json, sys
from pathlib import Path
from collections import defaultdict, Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

RESEARCH_DIR = Path(__file__).resolve().parent.parent
YU = RESEARCH_DIR / "results" / "yearly_unified"
TM = RESEARCH_DIR / "results" / "topic_model_2020_2026"
FIG_DIR = TM / "figures"
YEARS = [2020, 2021, 2022, 2023, 2024, 2025, 2026]

# 中文字体：跨平台探测，找不到就退回 matplotlib 默认
for fp in [
    "/System/Library/Fonts/PingFang.ttc",               # macOS
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",  # Linux
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "./fonts/msyh.ttc",
    "C:/Windows/Fonts/msyh.ttc",                         # Windows
    "C:/Windows/Fonts/simhei.ttf",
]:
    if Path(fp).exists():
        font_manager.fontManager.addfont(fp)
        plt.rcParams["font.sans-serif"] = [font_manager.FontProperties(fname=fp).get_name()]
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 130

# 各年 原始分 -> 统一 10 分制
ALIGN = {
    2020: {1: 1, 3: 3, 6: 6, 8: 8},
    2021: {1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 6, 7: 7, 8: 8, 9: 9, 10: 10},
    2022: {1: 1, 3: 3, 5: 5, 6: 6, 8: 8, 10: 10},
    2023: {1: 1, 3: 3, 5: 5, 6: 6, 8: 8, 10: 10},
    2024: {1: 1, 3: 3, 5: 5, 6: 6, 8: 8, 10: 10},
    2025: {1: 1, 3: 3, 5: 5, 6: 6, 8: 8, 10: 10},
    2026: {0: 1, 2: 3, 4: 5, 6: 6, 8: 8, 10: 10},
}
# 语义标签（用于展示；2026 标签按量表结构推断）
LABELS = {
    "strong_reject": "强拒绝", "reject": "拒稿", "weak_reject": "弱拒/门槛下",
    "weak_accept": "弱接受/门槛上", "accept": "接受", "strong_accept": "强接受",
}
SEMANTIC = {
    2020: {1: "reject", 3: "weak_reject", 6: "weak_accept", 8: "accept"},
    2021: {1: "strong_reject", 2: "strong_reject", 3: "reject", 4: "reject",
           5: "weak_reject", 6: "weak_accept", 7: "accept", 8: "accept",
           9: "strong_accept", 10: "strong_accept"},
    2022: {1: "strong_reject", 3: "reject", 5: "weak_reject", 6: "weak_accept",
           8: "accept", 10: "strong_accept"},
    2023: {1: "strong_reject", 3: "reject", 5: "weak_reject", 6: "weak_accept",
           8: "accept", 10: "strong_accept"},
    2024: {1: "strong_reject", 3: "reject", 5: "weak_reject", 6: "weak_accept",
           8: "accept", 10: "strong_accept"},
    2025: {1: "strong_reject", 3: "reject", 5: "weak_reject", 6: "weak_accept",
           8: "accept", 10: "strong_accept"},
    2026: {0: "strong_reject", 2: "reject", 4: "weak_reject", 6: "weak_accept",
           8: "accept", 10: "strong_accept"},
}


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def main():
    FIG_DIR.mkdir(parents=True, exist_ok=True)

    # ---------- 1) 对齐表 ----------
    tab = []
    for y in YEARS:
        for raw in sorted(ALIGN[y]):
            tab.append({
                "year": y, "raw_score": raw,
                "unified_10": ALIGN[y][raw],
                "semantic_level": SEMANTIC[y][raw],
                "semantic_label_cn": LABELS[SEMANTIC[y][raw]],
            })
    with open(TM / "rating_alignment_table.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(tab[0].keys()))
        w.writeheader(); w.writerows(tab)

    # ---------- 2) 评审明细加统一分 ----------
    rev_in = YU / "reviews_unified_dump_2020_2026.csv"
    rev_out = YU / "reviews_unified_aligned_2020_2026.csv"
    per_paper = defaultdict(list)          # (year,forum) -> [unified]
    yr_raw = defaultdict(list); yr_uni = defaultdict(list)
    n_unmapped = Counter()
    fields = None
    rows_out = []
    with open(rev_in, encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        fields = list(rdr.fieldnames) + ["rating_unified"]
        for r in rdr:
            y = int(r["year"])
            v = fnum(r.get("rating_numeric"))
            if v is None:
                r["rating_unified"] = ""
            else:
                m = ALIGN.get(y, {})
                # 精确匹配；2026 若出现 5 之类非量表值，则就近取整到合法档
                if int(v) in m and float(int(v)) == v:
                    u = m[int(v)]
                else:
                    legal = sorted(m.keys())
                    nearest = min(legal, key=lambda k: abs(k - v))
                    u = m[nearest]
                    n_unmapped[f"{y}:{v}->{nearest}"] += 1
                r["rating_unified"] = u
                per_paper[(y, r["forum_id"])].append(u)
                yr_raw[y].append(v); yr_uni[y].append(u)
            rows_out.append(r)
    with open(rev_out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(rows_out)
    if n_unmapped:
        print("非量表分值就近映射：", dict(n_unmapped))

    # ---------- 3) 论文表加统一均分 ----------
    pap_in = YU / "papers_unified_dump_2020_2026.csv"
    pap_out = YU / "papers_unified_aligned_2020_2026.csv"
    pap_rows = []
    with open(pap_in, encoding="utf-8-sig", newline="") as f:
        rdr = csv.DictReader(f)
        fields = list(rdr.fieldnames) + ["avg_rating_unified"]
        for r in rdr:
            y = int(r["year"]); key = (y, r["forum_id"])
            vals = per_paper.get(key, [])
            r["avg_rating_unified"] = round(sum(vals) / len(vals), 4) if vals else ""
            pap_rows.append(r)
    with open(pap_out, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader(); w.writerows(pap_rows)

    # ---------- 4) 逐年 原始 vs 对齐 ----------
    out_rows = []
    for y in YEARS:
        rv = yr_raw[y]; uv = yr_uni[y]
        praw = [fnum(r.get("avg_rating")) for r in pap_rows if int(r["year"]) == y]
        praw = [v for v in praw if v is not None]
        puni = [fnum(r.get("avg_rating_unified")) for r in pap_rows if int(r["year"]) == y]
        puni = [v for v in puni if v is not None]
        out_rows.append({
            "year": y,
            "scale": "/".join(str(k) for k in sorted(ALIGN[y])),
            "n_reviews": len(rv),
            "mean_review_raw": round(sum(rv) / len(rv), 4) if rv else "",
            "mean_review_unified": round(sum(uv) / len(uv), 4) if uv else "",
            "delta_review": round((sum(uv) - sum(rv)) / len(rv), 4) if rv else "",
            "n_papers_with_rating": len(praw),
            "mean_paper_raw": round(sum(praw) / len(praw), 4) if praw else "",
            "mean_paper_unified": round(sum(puni) / len(puni), 4) if puni else "",
            "delta_paper": round((sum(puni) - sum(praw)) / len(praw), 4) if praw else "",
        })
    with open(TM / "yearly_rating_raw_vs_aligned.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        w.writeheader(); w.writerows(out_rows)

    print("逐年 原始 vs 对齐 平均分（论文级）：")
    for r in out_rows:
        print(f"  {r['year']} 量表[{r['scale']:>22}] 原始={r['mean_paper_raw']:.3f} "
              f"对齐={r['mean_paper_unified']:.3f} Δ={r['delta_paper']:+.3f}")

    # ---------- 5) 出图 ----------
    yrs = [str(r["year"]) for r in out_rows]
    raw = [r["mean_paper_raw"] or 0 for r in out_rows]
    uni = [r["mean_paper_unified"] or 0 for r in out_rows]
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.plot(yrs, raw, "o--", color="#999", label="原始平均分（未对齐，跨年不可比）")
    ax.plot(yrs, uni, "o-", color="#2c6fbb", label="语义对齐后平均分（统一10分制）")
    for i, (a, b) in enumerate(zip(raw, uni)):
        ax.annotate(f"{a:.2f}", (i, a), xytext=(0, -14), textcoords="offset points",
                    ha="center", fontsize=7.5, color="#777")
        ax.annotate(f"{b:.2f}", (i, b), xytext=(0, 8), textcoords="offset points",
                    ha="center", fontsize=7.5, color="#2c6fbb")
    ax.set_title("ICLR 逐年论文平均评分：原始 vs 跨年语义对齐")
    ax.set_ylabel("平均评分")
    ax.legend(fontsize=9)
    ax.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(FIG_DIR / "06_rating_aligned.png"); plt.close(fig)

    # 汇总
    summary = {
        "alignment_table": tab,
        "yearly": out_rows,
        "unmapped_note": dict(n_unmapped),
        "caveats": [
            "2026 采用新量表 0/2/4/6/8/10（官方与数据集 manifest 均已确认）；"
            "其 6/8/10 与既往一致，0/2/4 对应既往 1/3/5（门槛下移一档）。",
            "对齐只修正‘标尺’差异；若某年审稿人整体更保守，属真实信号，不应对齐掉。",
            "另提供与量表无关的年内百分位口径（见 16 号脚本）作为稳健参照。",
        ],
    }
    (TM / "rating_alignment_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n对齐完成 -> {TM/'yearly_rating_raw_vs_aligned.csv'}")
    print(f"图表 -> {FIG_DIR/'06_rating_aligned.png'}")


if __name__ == "__main__":
    main()
