# -*- coding: utf-8 -*-
"""
28_keywords_analysis.py
=======================
关键词专项分析（呼应作业对 "keywords" 的要求）：
  1. 覆盖率：逐年有 keywords 的论文比例、平均关键词数
  2. 词频：全局 Top-N 关键词、逐年 Top-N 关键词
  3. 趋势：把关键词拆成"规范化 token"，算每个 token 的逐年占比份额，找上升/下降词
  4. 词云：全局词云 + 逐年词云（7 张）
  5. 与主题呼应：把高频关键词映射回 BERTopic 主题（若有）

输入：results/yearly_unified/dump_{year}_papers.csv
输出：results/keywords_2020_2026/
       coverage_by_year.csv
       keyword_freq_overall.csv
       keyword_freq_by_year.csv
       keyword_trends.csv
       figures/wordcloud_all.png
       figures/wordcloud_{year}.png
       keywords_summary.json
"""
import csv, json, re, sys, math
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
from wordcloud import WordCloud

BASE = Path(__file__).resolve().parents[1]
YU = BASE / "results/yearly_unified"
OUT = BASE / "results/keywords_2020_2026"
FIG = OUT / "figures"
YEARS = [2020, 2021, 2022, 2023, 2024, 2025, 2026]

FONT_CANDIDATES = [
    "/System/Library/Fonts/PingFang.ttc",               # macOS
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",  # Linux
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "./fonts/msyh.ttc",                                  # 用户自备
    "C:/Windows/Fonts/msyh.ttc",                         # Windows
    "C:/Windows/Fonts/simhei.ttf",
]
for FONT in FONT_CANDIDATES:
    if Path(FONT).exists():
        font_manager.fontManager.addfont(FONT)
        plt.rcParams["font.sans-serif"] = [font_manager.FontProperties(fname=FONT).get_name()]
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 130

# 停用词（太泛、无区分度）
STOP = {
    "deep learning", "machine learning", "neural network", "neural networks",
    "artificial intelligence", "ai", "ml", "dl", "model", "models", "method",
    "methods", "learning", "network", "networks", "algorithm", "algorithms",
    "data", "training", "representation", "representations", "framework",
    "analysis", "generalization", "optimization", "efficient", "benchmark",
    "transformer", "transformers", "large language models", "large language model",
    "llm", "llms",
}
# 近似同义归并（把常见写法统一）
NORMALIZE = {
    "llm": "large language model",
    "llms": "large language model",
    "large language models": "large language model",
    "language models": "language model",
    "convolutional neural networks": "convolutional neural network",
    "cnn": "convolutional neural network",
    "cnns": "convolutional neural network",
    "gnn": "graph neural network",
    "gnns": "graph neural network",
    "graph neural networks": "graph neural network",
    "reinforcement learning (rl)": "reinforcement learning",
    "rl": "reinforcement learning",
    "diffusion model": "diffusion models",
    "diffusion probabilistic models": "diffusion models",
    "score-based generative models": "diffusion models",
    "vision-language models": "vision-language model",
    "vision language models": "vision-language model",
    "vlms": "vision-language model",
    "vlm": "vision-language model",
    "in-context learning (icl)": "in-context learning",
    "icl": "in-context learning",
    "chain-of-thought (cot)": "chain-of-thought",
    "chain of thought": "chain-of-thought",
    "cot": "chain-of-thought",
    "retrieval augmented generation (rag)": "retrieval-augmented generation",
    "retrieval-augmented generation (rag)": "retrieval-augmented generation",
    "rag": "retrieval-augmented generation",
}


def split_keywords(s):
    """把 'a; b; c' 拆成规范化后的词条列表（保留短语，小写）。"""
    if not s:
        return []
    parts = re.split(r"[;；|]", s)
    out = []
    for p in parts:
        p = p.strip().strip(".").lower()
        p = re.sub(r"\s+", " ", p)
        if not p or len(p) < 2:
            continue
        p = NORMALIZE.get(p, p)
        if p in STOP:
            continue
        out.append(p)
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)

    # ---------- 读数据 ----------
    cov = []
    overall = Counter()
    by_year = defaultdict(Counter)
    papers_by_year = Counter()
    kw_count_by_year = defaultdict(int)
    has_kw_by_year = Counter()

    for y in YEARS:
        fp = YU / f"dump_{y}_papers.csv"
        n = 0
        with open(fp, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                n += 1
                kws = split_keywords(r.get("keywords"))
                if kws:
                    has_kw_by_year[y] += 1
                    kw_count_by_year[y] += len(kws)
                    for k in set(kws):
                        overall[k] += 1
                        by_year[y][k] += 1
        papers_by_year[y] = n
        cov.append({
            "year": y, "papers": n,
            "papers_with_keywords": has_kw_by_year[y],
            "coverage_pct": round(has_kw_by_year[y] / n, 4) if n else 0,
            "avg_keywords_per_paper": round(kw_count_by_year[y] / has_kw_by_year[y], 3) if has_kw_by_year[y] else 0,
            "distinct_keywords": len(by_year[y]),
            "total_keyword_instances": sum(by_year[y].values()),
        })

    with open(OUT / "coverage_by_year.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(cov[0].keys()))
        w.writeheader(); w.writerows(cov)

    print("=== 关键词覆盖率 ===")
    for c in cov:
        print(f"  {c['year']}: {c['papers_with_keywords']}/{c['papers']} "
              f"= {c['coverage_pct']:.1%}, 平均 {c['avg_keywords_per_paper']} 个/篇, "
              f"去重 {c['distinct_keywords']}")

    # ---------- 全局词频 ----------
    # 排序键固定为 (-频次, 关键词字典序)，保证同频词次序可复现（Counter.most_common 对并列项不稳定）
    with open(OUT / "keyword_freq_overall.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["rank", "keyword", "paper_count", "share_of_all_papers"])
        tot = sum(papers_by_year.values())
        for i, (k, c) in enumerate(sorted(overall.items(), key=lambda kv: (-kv[1], kv[0])), 1):
            w.writerow([i, k, c, round(c / tot, 5)])

    # ---------- 逐年词频 ----------
    with open(OUT / "keyword_freq_by_year.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["year", "rank", "keyword", "paper_count", "share_within_year"])
        for y in YEARS:
            denom = papers_by_year[y]
            for i, (k, c) in enumerate(sorted(by_year[y].items(), key=lambda kv: (-kv[1], kv[0])), 1):
                w.writerow([y, i, k, c, round(c / denom, 5)])

    # ---------- 趋势：局部份额份额 ----------
    # 每个关键词在当年的"出现率"（出现在多少篇论文中/当年论文数）
    rate = {y: {} for y in YEARS}
    for y in YEARS:
        denom = papers_by_year[y]
        for k, c in by_year[y].items():
            rate[y][k] = c / denom

    # 只分析出现总数 >= 20 的词，避免长尾噪声
    cand = [k for k, c in overall.items() if c >= 20]
    trend = []
    for k in cand:
        rs = [rate[y].get(k, 0.0) for y in YEARS]
        early = sum(rs[:3]) / 3      # 2020-2022
        late = sum(rs[-3:]) / 3      # 2024-2026
        trend.append({
            "keyword": k,
            "total": overall[k],
            "rate_2020": round(rs[0], 5), "rate_2021": round(rs[1], 5),
            "rate_2022": round(rs[2], 5), "rate_2023": round(rs[3], 5),
            "rate_2024": round(rs[4], 5), "rate_2025": round(rs[5], 5),
            "rate_2026": round(rs[6], 5),
            "rate_early_2020_2022": round(early, 5),
            "rate_late_2024_2026": round(late, 5),
            "rate_delta": round(late - early, 5),
            "rate_ratio": round(late / early, 3) if early > 0 else "",
        })
    trend.sort(key=lambda x: x["rate_delta"], reverse=True)
    with open(OUT / "keyword_trends.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(trend[0].keys()))
        w.writeheader(); w.writerows(trend)

    print("\n=== 关键词出现率上升 Top15（2020-22 → 2024-26）===")
    for r in trend[:15]:
        print(f"  {r['keyword'][:44]:44s} {r['rate_early_2020_2022']:.3f} -> "
              f"{r['rate_late_2024_2026']:.3f}  (Δ{r['rate_delta']:+.3f})")
    print("\n=== 关键词出现率下降 Top15 ===")
    for r in trend[-15:]:
        print(f"  {r['keyword'][:44]:44s} {r['rate_early_2020_2022']:.3f} -> "
              f"{r['rate_late_2024_2026']:.3f}  (Δ{r['rate_delta']:+.3f})")

    # ---------- 词云 ----------
    def make_wc(freq, path, title):
        # wordcloud 需要 float 权重
        wc = WordCloud(
            font_path=FONT, width=1600, height=900, background_color="white",
            max_words=160, colormap="viridis", prefer_horizontal=0.92,
            min_font_size=10, random_state=42,
        ).generate_from_frequencies({k: float(v) for k, v in freq.items()})
        plt.figure(figsize=(11, 6.2))
        plt.imshow(wc, interpolation="bilinear")
        plt.axis("off")
        plt.title(title, fontsize=15)
        plt.tight_layout()
        plt.savefig(path, dpi=140)
        plt.close()

    make_wc(overall, FIG / "wordcloud_all.png", "ICLR 2020–2026 关键词词云（全期）")
    for y in YEARS:
        if by_year[y]:
            make_wc(by_year[y], FIG / f"wordcloud_{y}.png", f"ICLR {y} 关键词词云")
    print(f"\n词云已输出到 {FIG}")

    # ---------- 逐年 Top20 关键词堆叠柱状图 ----------
    top30 = [k for k, _ in overall.most_common(30)]
    fig, ax = plt.subplots(figsize=(12, 8))
    import numpy as np
    bottom = np.zeros(len(YEARS))
    cmap = plt.get_cmap("tab20", len(top30))
    for i, k in enumerate(top30):
        vals = np.array([rate[y].get(k, 0.0) for y in YEARS])
        ax.bar([str(y) for y in YEARS], vals, bottom=bottom, label=k[:30], color=cmap(i % 20))
        bottom += vals
    ax.set_ylabel("关键词出现率（可叠加）")
    ax.set_title("ICLR 2020–2026 高频关键词出现率逐年演变（Top30 堆叠）")
    ax.legend(fontsize=7, ncol=2, loc="upper left", bbox_to_anchor=(1.0, 1.0))
    fig.tight_layout()
    fig.savefig(FIG / "keyword_rate_by_year_stacked.png")
    plt.close(fig)

    # ---------- 覆盖率图 ----------
    fig, ax = plt.subplots(figsize=(9, 5))
    pct = [c["coverage_pct"] * 100 for c in cov]
    ax.bar([str(y) for y in YEARS], pct, color="#3182bd")
    for i, v in enumerate(pct):
        ax.annotate(f"{v:.1f}%", (i, v), xytext=(0, 4), textcoords="offset points",
                    ha="center", fontsize=9)
    ax.set_ylim(0, 108); ax.set_ylabel("有 keywords 的论文比例 (%)")
    ax.set_title("ICLR 2020–2026 关键词字段覆盖率")
    fig.tight_layout(); fig.savefig(FIG / "keywords_coverage.png"); plt.close(fig)

    # ---------- 汇总 ----------
    summary = {
        "coverage_by_year": cov,
        "top50_keywords_overall": [{"keyword": k, "count": c} for k, c in overall.most_common(50)],
        "rising_keywords": trend[:20],
        "falling_keywords": trend[-20:],
        "n_distinct_keywords_total": len(overall),
        "notes": [
            "关键词已做小写化、空白规整、常见同义归并（如 llm->large language model）。",
            "已剔除过泛停用词（deep learning / machine learning 等）。",
            "出现率 = 当年含该关键词的论文数 / 当年论文总数，规避各年论文总量差异。",
            "覆盖率不足 100% 的年份（2020-2023）缺失关键词未做填充。",
        ],
    }
    (OUT / "keywords_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n汇总：{OUT/'keywords_summary.json'}")


if __name__ == "__main__":
    main()
