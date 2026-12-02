# -*- coding: utf-8 -*-
"""
31_topic_trend_figures.py
=========================
作业要求"需 2020-2026 各年都做，还要做随年份的变化"，本脚本专门产出
主题随年份变化的可视化：

  figures/07_topic_share_top_rising.png     上升主题热度份额逐年折线
  figures/08_topic_share_top_falling.png    下降主题热度份额逐年折线
  figures/09_topic_rating_over_years.png    重点主题平均分逐年折线
  figures/10_topic_acceptance_over_years.png重点主题接收率逐年折线
  figures/11_unknown_vs_known_rate.png      两种口径录取率对比
  figures/12_keywords_top_growth.png        关键词增长榜
"""
import csv, json, sys
from pathlib import Path
from collections import defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np

BASE = Path(__file__).resolve().parents[1]
TM = BASE / "results/topic_model_2020_2026"
KW = BASE / "results/keywords_2020_2026"
FIG = TM / "figures"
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


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def load_metrics():
    fp = TM / "topic_year_metrics.csv"
    data = defaultdict(dict)
    names = {}
    with open(fp, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            t = int(r["topic"]); y = int(r["year"])
            names[t] = r["topic_name"]
            data[t][y] = r
    return data, names


def main():
    data, names = load_metrics()

    # ---------- 07/08 上升/下降主题 ----------
    tr = []
    with open(TM / "topic_trends.csv", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            tr.append(r)
    tr = [r for r in tr if int(r["topic"]) != -1]

    def plot_top(rows, fname, title, color):
        fig, ax = plt.subplots(figsize=(10, 6))
        cmap = plt.get_cmap("tab10")
        for i, r in enumerate(rows):
            t = int(r["topic"])
            ys = [fnum(data[t].get(y, {}).get("share_of_year_papers")) or 0.0 for y in YEARS]
            ax.plot(YEARS, ys, "o-", color=cmap(i % 10), lw=1.8,
                    label=f"T{t} {r['topic_name'][:28]}")
        ax.set_xlabel("年份"); ax.set_ylabel("该主题占当年论文的份额")
        ax.set_title(title)
        ax.legend(fontsize=8, loc="upper left")
        ax.grid(alpha=0.25)
        fig.tight_layout(); fig.savefig(FIG / fname); plt.close(fig)

    top_rising = sorted(tr, key=lambda r: float(r["share_delta"] or 0), reverse=True)[:6]
    top_falling = sorted(tr, key=lambda r: float(r["share_delta"] or 0))[:6]
    plot_top(top_rising, "07_topic_share_top_rising.png",
             "上升最快主题：热度份额逐年变化（2020→2026）", "#d62728")
    plot_top(top_falling, "08_topic_share_top_falling.png",
             "下降最快主题：热度份额逐年变化（2020→2026）", "#3182bd")

    # ---------- 09 重点主题平均分逐年 ----------
    focus = [0, 1, 6, 10, 7, 9]   # 推理/rag/偏好/agent/安全/offline RL
    fig, ax = plt.subplots(figsize=(10, 6))
    cmap = plt.get_cmap("tab10")
    for i, t in enumerate(focus):
        ys = [fnum(data[t].get(y, {}).get("mean_rating_unified_10pt")) for y in YEARS]
        xs = [y for y, v in zip(YEARS, ys) if v is not None]
        vv = [v for v in ys if v is not None]
        if vv:
            ax.plot(xs, vv, "o-", color=cmap(i % 10), lw=1.8,
                    label=f"T{t} {names.get(t,'')[:26]}")
    ax.set_xlabel("年份"); ax.set_ylabel("主题平均评分（10 分制对齐）")
    ax.set_title("重点主题平均评分随年份变化（已跨年对齐）")
    ax.legend(fontsize=8, loc="lower left"); ax.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(FIG / "09_topic_rating_over_years.png"); plt.close(fig)

    # ---------- 10 重点主题接收率逐年 ----------
    fig, ax = plt.subplots(figsize=(10, 6))
    for i, t in enumerate(focus):
        ys = [fnum(data[t].get(y, {}).get("acceptance_rate_known_only")) for y in YEARS]
        xs = [y for y, v in zip(YEARS, ys) if v is not None]
        vv = [v for v in ys if v is not None]
        if vv:
            ax.plot(xs, vv, "o-", color=cmap(i % 10), lw=1.8,
                    label=f"T{t} {names.get(t,'')[:26]}")
    ax.set_xlabel("年份"); ax.set_ylabel("主题接收率（Accept/(Accept+Reject)）")
    ax.set_title("重点主题接收率随年份变化")
    ax.legend(fontsize=8, loc="lower left"); ax.grid(alpha=0.25)
    fig.tight_layout(); fig.savefig(FIG / "10_topic_acceptance_over_years.png"); plt.close(fig)

    # ---------- 11 录取率（唯一口径：Accept/(Accept+Reject)） ----------
    rate_known, unknown_share = [], []
    with open(BASE / "results/yearly_unified/dump_ingest_report.json", encoding="utf-8") as f:
        ingest = {r["year"]: r for r in json.load(f)}
    for y in YEARS:
        r = ingest[y]
        known = r["accept"] + r["reject"]
        rate_known.append(r["accept"] / known if known else 0)
        tot = r["papers"]
        unknown_share.append((tot - known) / tot if tot else 0)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    ax.plot(YEARS, [v * 100 for v in rate_known], "o-", color="#d62728",
            label="录取率 = Accept / (Accept + Reject)")
    for i, y in enumerate(YEARS):
        ax.annotate(f"{rate_known[i]*100:.1f}%", (y, rate_known[i]*100),
                    xytext=(0, 8), textcoords="offset points", ha="center",
                    fontsize=9, color="#d62728")
    ax.set_xlabel("年份"); ax.set_ylabel("录取率 (%)")
    ax.set_title("ICLR 2020–2026 录取率\n口径：Accept/(Accept+Reject)，撤回与桌拒不进入分母")
    ax.legend(fontsize=9, loc="lower left"); ax.grid(alpha=0.25)
    ax.set_ylim(0, 55)
    fig.tight_layout(); fig.savefig(FIG / "11_unknown_vs_known_rate.png"); plt.close(fig)

    # ---------- 12 关键词增长榜 ----------
    ktf = KW / "keyword_trends.csv"
    if ktf.exists():
        kr = []
        with open(ktf, encoding="utf-8-sig", newline="") as f:
            for r in csv.DictReader(f):
                kr.append(r)
        topk = sorted(kr, key=lambda r: float(r["rate_delta"] or 0), reverse=True)[:18]
        fig, ax = plt.subplots(figsize=(10, 7))
        labs = [r["keyword"][:38] for r in topk][::-1]
        vals = [float(r["rate_delta"]) * 100 for r in topk][::-1]
        ax.barh(labs, vals, color="#31a354")
        for i, v in enumerate(vals):
            ax.text(v, i, f" +{v:.1f}pp", va="center", fontsize=8)
        ax.set_xlabel("关键词出现率变化（百分点，2020-22 → 2024-26）")
        ax.set_title("关键词增长榜 Top18：LLM 时代的新热点")
        fig.tight_layout(); fig.savefig(FIG / "12_keywords_top_growth.png"); plt.close(fig)

    print(f"已输出图表到 {FIG}")


if __name__ == "__main__":
    main()
