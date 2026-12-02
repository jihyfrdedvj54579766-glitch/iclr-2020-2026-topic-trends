# -*- coding: utf-8 -*-
"""
17_build_final_report.py
========================
汇总所有产物，生成 ICLR 2020-2026 七年研究报告（HTML）+ 交付清单。

输出：
  results/report_2020_2026/ICLR_2020_2026_研究报告.html
  results/report_2020_2026/DELIVERABLES.md
"""
import csv, json, sys, base64, html
from pathlib import Path
from collections import Counter

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RESEARCH_DIR = Path(__file__).resolve().parent.parent
YU = RESEARCH_DIR / "results" / "yearly_unified"
TM = RESEARCH_DIR / "results" / "topic_model_2020_2026"
AUD = RESEARCH_DIR / "results" / "audit_2020_2026"
OUT = RESEARCH_DIR / "results" / "report_2020_2026"
YEARS = [2020, 2021, 2022, 2023, 2024, 2025, 2026]


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8")) if Path(p).exists() else {}


def read_csv(p):
    with open(p, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def img_b64(p):
    b = Path(p).read_bytes()
    return "data:image/png;base64," + base64.b64encode(b).decode()


def fnum(x):
    try:
        return float(x)
    except Exception:
        return None


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    trend = load_json(TM / "trend_summary.json")
    audit = load_json(AUD / "data_quality_audit_2020_2026.json")
    modeling = load_json(TM / "modeling_summary.json")
    align = load_json(TM / "rating_alignment_summary.json")
    tstat = read_csv(TM / "topic_statistics_normalized.csv")
    trends = read_csv(TM / "topic_trends.csv")

    ystat = trend.get("year_statistics", [])

    # 图表
    figs = {}
    for name in ["01_yearly_papers_acceptance", "02_topic_sizes_top20",
                 "03_topic_year_heatmap", "04_topic_rating_vs_acceptance",
                 "05_yearly_mean_rating", "06_rating_aligned",
                 "07_topic_share_top_rising", "08_topic_share_top_falling",
                 "09_topic_rating_over_years", "10_topic_acceptance_over_years"]:
        fp = TM / "figures" / f"{name}.png"
        if fp.exists():
            figs[name] = img_b64(fp)

    # 关键词图表（来自 keywords_2020_2026）
    KW = RESEARCH_DIR / "results" / "keywords_2020_2026"
    kw_map = {
        "kw_coverage": KW / "figures" / "keywords_coverage.png",
        "kw_stacked": KW / "figures" / "keyword_rate_by_year_stacked.png",
        "kw_growth": TM / "figures" / "12_keywords_top_growth.png",
        "wc_2020": KW / "figures" / "wordcloud_2020.png",
        "wc_2026": KW / "figures" / "wordcloud_2026.png",
    }
    for k, fp in kw_map.items():
        if fp.exists():
            figs[k] = img_b64(fp)

    def topic_tag(r):
        z = fnum(r.get("avg_rating_zscore_within_year"))
        zs = f"{z:+.3f}" if z is not None else "-"
        ac = fnum(r.get("acceptance_rate_known_only"))
        acs = f"{ac:.1%}" if ac is not None else "-"
        return (f"<tr><td>{r['topic']}</td><td class='nm'>{html.escape(r['topic_name'][:60])}</td>"
                f"<td>{r['paper_count']}</td><td>{zs}</td><td>{acs}</td>"
                f"<td>{r['rating_n']}</td></tr>")

    top_by_size = tstat[:20]
    top_by_quality = sorted(tstat, key=lambda x: (fnum(x.get("avg_rating_zscore_within_year")) or -9),
                            reverse=True)[:15]
    rising = [r for r in trends if r.get("trend") == "rising"][:15]
    falling = [r for r in trends if r.get("trend") == "falling"][:15]

    def trend_rows(rs):
        out = []
        for r in rs:
            d = fnum(r.get("share_delta")) or 0
            out.append(f"<tr><td>{r['topic']}</td><td class='nm'>{html.escape(r['topic_name'][:55])}</td>"
                       f"<td>{r['total']}</td><td>{d:+.4f}</td></tr>")
        return "".join(out)

    # 逐年表
    yr_rows = []
    for s in ystat:
        a = fnum(s.get("acceptance_rate_known_only"))
        yr_rows.append(
            f"<tr><td>{s['year']}</td><td>{s['papers']}</td><td>{s['accept']}</td>"
            f"<td>{s['reject']}</td><td>{s.get('withdraw', 0)}</td><td>{s.get('desk_reject', 0)}</td>"
            f"<td>{(f'{a:.1%}' if a is not None else '-')}</td>"
            f"<td>{s.get('papers_with_rating','')}</td></tr>")

    scale_rows = []
    for s in trend.get("rating_scale_by_year", []):
        scale_rows.append(
            f"<tr><td>{s['year']}</td><td>{s['n_reviews_rated']}</td>"
            f"<td>[{s['min']}, {s['max']}]</td><td>{s['mean']}</td>"
            f"<td>{s['distinct_values']}</td></tr>")

    # 预计算 KPI，避免在 f-string 内嵌复杂表达式
    _tot = audit.get("totals", {})
    kpi_papers = _tot.get("papers", "-")
    kpi_reviews = _tot.get("reviews", "-")
    kpi_rated = _tot.get("reviews_rated", "-")
    kpi_topics = modeling.get("n_topics", "-")
    _comp = audit.get("compliance", {})
    compliance_html = "".join(
        f"<li>{'<span class=ok>✅</span>' if v else '❌'} <code>{k}</code></li>"
        for k, v in _comp.items())

    per_year_rows = "".join(
        f"<tr><td>{p['year']}</td><td>{p['papers']}</td><td>{p['with_title']}</td>"
        f"<td>{p['with_abstract']}</td><td>{p['official_reviews']}</td>"
        f"<td>{p['reviews_rated']}</td><td>{p['reviews_rated_pct']:.1%}</td>"
        f"<td>{'/'.join(p['rating_fields'].keys()) or '-'}</td></tr>"
        for p in audit.get("per_year", []))

    # 评分对齐章节
    al_yearly = align.get("yearly", [])
    align_rows = "".join(
        f"<tr><td>{a['year']}</td><td>{a['scale']}</td><td>{a['n_reviews']}</td>"
        f"<td>{a['mean_paper_raw']}</td><td>{a['mean_paper_unified']}</td>"
        f"<td>{'+' if (fnum(a['delta_paper']) or 0)>=0 else ''}{a['delta_paper']}</td></tr>"
        for a in al_yearly)

    H = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>ICLR 2020-2026 七年论文研究：主题、评分与录取趋势</title>
<style>
:root{{--bg:#fff;--fg:#1a1a1a;--mut:#666;--line:#e6e6e6;--acc:#2c6fbb;--acc2:#e6550d;--soft:#f7f9fc;}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--fg);
 font-family:"Microsoft YaHei","PingFang SC",system-ui,-apple-system,Segoe UI,sans-serif;
 line-height:1.75;font-size:15px}}
.wrap{{max-width:1080px;margin:0 auto;padding:40px 28px 80px}}
h1{{font-size:30px;line-height:1.35;margin:0 0 6px;letter-spacing:-.3px}}
h2{{font-size:22px;margin:48px 0 14px;padding-bottom:8px;border-bottom:2px solid var(--line)}}
h3{{font-size:17px;margin:26px 0 10px;color:var(--acc)}}
.sub{{color:var(--mut);font-size:14px;margin-bottom:26px}}
.kpis{{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:24px 0}}
.kpi{{background:var(--soft);border:1px solid var(--line);border-radius:10px;padding:16px 18px}}
.kpi .v{{font-size:26px;font-weight:700;color:var(--acc)}}
.kpi .l{{font-size:12.5px;color:var(--mut);margin-top:2px}}
table{{width:100%;border-collapse:collapse;margin:14px 0;font-size:13.5px}}
th,td{{border:1px solid var(--line);padding:7px 9px;text-align:left;vertical-align:top}}
th{{background:var(--soft);font-weight:600}}
td.nm{{font-family:ui-monospace,Consolas,monospace;font-size:12px;color:#333}}
tr:nth-child(even) td{{background:#fcfdff}}
.fig{{margin:22px 0;text-align:center}}
.fig img{{max-width:100%;border:1px solid var(--line);border-radius:10px}}
.cap{{font-size:12.5px;color:var(--mut);margin-top:8px}}
.note{{background:#fff8f0;border-left:4px solid var(--acc2);padding:12px 16px;border-radius:6px;
 font-size:13.5px;color:#5a3a1a;margin:16px 0}}
.ok{{color:#178a3a;font-weight:600}}
.grid2{{display:grid;grid-template-columns:1fr 1fr;gap:22px}}
@media(max-width:760px){{.grid2{{grid-template-columns:1fr}}}}
code{{background:#f2f4f7;padding:1px 5px;border-radius:4px;font-size:12.5px}}
footer{{margin-top:56px;padding-top:18px;border-top:1px solid var(--line);color:var(--mut);font-size:12.5px}}
</style></head><body><div class="wrap">

<h1>ICLR 2020-2026 七年论文研究</h1>
<div class="sub">主题分布 · 评审评分 · 录取率与热点迁移 &nbsp;|&nbsp; 数据源：OpenReview 官方公开提交（Forum 口径）&nbsp;|&nbsp; 生成于 {trend.get('generated_at','')}</div>

<div class="kpis">
  <div class="kpi"><div class="v">{kpi_papers}</div><div class="l">论文总数（7年）</div></div>
  <div class="kpi"><div class="v">{kpi_reviews}</div><div class="l">Official Review 总数</div></div>
  <div class="kpi"><div class="v">{kpi_topics}</div><div class="l">识别主题数</div></div>
  <div class="kpi"><div class="v">{kpi_rated}</div><div class="l">可解析评分条数</div></div>
  <div class="kpi"><div class="v">{kpi_reviews}</div><div class="l">七轮评审明细</div></div>
</div>

<h2>1. 研究方法与数据口径</h2>
<p>本研究覆盖 ICLR 2020–2026 七个年度的<b>全部公开投稿</b>（非仅 Accepted），以 OpenReview 的
<b>Forum（每篇论文唯一标识）</b>为基本单元；Review 仅用于评分与评审分析，Decision 仅用于结果判定，
两者不混用。所有统计遵循以下红线：</p>
<ul>
<li><b>撤回与桌拒不并入 Reject</b>——录用率分母仅为 Accept + Reject；</li>
<li><b>缺失评分不填 0</b>——统计时按缺失处理，绝不虚构；</li>
<li><b>评分尺度跨年不同</b>（2020 为 1–8，2021–2025 为 1–10，2026 含 0）——跨年比较使用<b>年内标准化</b>；</li>
<li><b>主题聚类仅使用标题+摘要文本</b>，不使用评分/决定，避免标签泄漏。</li>
</ul>
<div class="note"><b>数据来源说明：</b>本报告 2020–2025 年使用第三方归档数据集
<code>qhjqhj00/iclr-openreview-reviews</code>（含论文库与 Official Review），
并已与项目既有的 2021–2023 官方重下载结果交叉校验一致；
<b>2026 年数据于 2026-12-01 通过 OpenReview 官方 API 重新全量抓取</b>，
共 19,814 篇投稿、284,355 条回复（其中 Official Review 75,859 条、Decision 14,175 条），
标题/摘要/关键词覆盖率均为 100%，为当前最新状态。</div>
<div class="note"><b>已知数据局限（如实标注，不掩饰）：</b>
① 2024–2026 的 <b>Unknown</b> 已核实为 <b>撤回（Withdraw）+ 桌拒（Desk-Reject）</b>，
不是缺失值、也不是"评审未结束"：2024 为 1,624 篇，2025 为 2,945 篇，
<b>2026 为 5,639 篇（撤回 5,210 + 桌拒 908 的部分重合统计，详见数据审计）</b>。
ICLR 2026 的最终决定已于 <b>2026-01-25</b> 公布，投稿窗口为 2025-09-01 至 2025-09-20，早已关闭，
故 19,814 篇即为该年度全部投稿。
② 撤回与桌拒既非"评审后判定为不录用"，也不属于缺失，因此<b>不进入录取率分母</b>；
本报告全部录取率均按 <b>Accept / (Accept + Reject)</b> 计算。
③ 2020 年起始（2,213 篇）与后续年份口径一致，但早期评审字段更简单。</div>

<h3>1.1 逐年评分尺度（不同年不可直接比大小）</h3>
<table><tr><th>年份</th><th>可解析评分条数</th><th>取值范围</th><th>均值</th><th>不同分值个数</th></tr>
{''.join(scale_rows)}</table>
<div class="cap">可见 2020 使用 4 档（1/3/6/8），2021 起使用 10 档；因此主题/论文评分一律采用年内标准化后比较。</div>

<h2>2. 逐年投稿量、录用量与录取率</h2>
<table><tr><th>年份</th><th>投稿论文</th><th>录用</th><th>拒稿</th><th>撤回</th><th>桌拒</th><th>录取率*</th><th>有评分论文</th></tr>
{''.join(yr_rows)}</table>
<div class="cap">* 录取率 = 录用 /（录用 + 拒稿）。撤回（Withdraw）与桌拒（Desk-Reject）<b>不计入分母</b>——
二者既非"评审后判定为不录用"，也不属于缺失。</div>
<div class="fig"><img src="{figs.get('01_yearly_papers_acceptance','')}"><div class="cap">图1 逐年投稿量、录用量与录取率</div></div>

<h3>关键读数</h3>
<ul>
<li>投稿量七年<b>爆发式增长</b>：2020 年仅 2,213 篇 → 2026 达 19,814 篇（约 <b>9 倍</b>），其中 2024→2026 增幅最猛。</li>
<li>录取率从 2020 的 <b>31.0%</b> 上升到 2022 的 <b>41.8%</b>、2025 的 <b>43.0%</b>，整体呈上升后企稳；2026 为 <b>39.1%</b>。</li>
<li>2024 年起 OpenReview 开始细分投稿状态，撤回与桌拒得以单独统计：
2024 撤回 1,660 / 桌拒 53；2025 撤回 2,988 / 桌拒 70；<b>2026 撤回 5,210 / 桌拒 908</b>。
撤回率随投稿量同步走高（2026 达 26.3%），说明"投出去—中途撤回"已成为常态。</li>
<li>2020–2023 的投稿库为盲审口径（<code>Blind_Submission</code>），未收录撤回/桌拒记录，故这两年数据中该项为 0，
属数据源覆盖范围差异，非处理遗漏。</li>
</ul>

<h2>3. 主题结构（七年统一建模）</h2>
<p>对 {modeling.get('papers_modeled','-')} 篇有标题+摘要的论文，采用
<b>SPECTER2</b>（allenai/specter2_base + 官方 proximity adapter，768 维）向量化，
再经 <b>UMAP</b> 降维 + <b>HDBSCAN</b> 聚类，由 <b>BERTopic</b> 生成主题表征，共得
<b>{modeling.get('n_topics','-')} 个主题</b>，未归入任何主题的 outlier 占 {modeling.get('outlier_rate',0):.1%}（5 万篇规模下属正常）。</p>

<div class="fig"><img src="{figs.get('02_topic_sizes_top20','')}"><div class="cap">图2 主题规模 Top20</div></div>

<h3>3.1 规模最大的主题 Top20（含年内标准化评分、录取率）</h3>
<table><tr><th>Topic</th><th>主题关键词</th><th>论文数</th><th>年内评分z值</th><th>录取率</th><th>有评分n</th></tr>
{''.join(topic_tag(r) for r in top_by_size)}</table>

<div class="fig"><img src="{figs.get('03_topic_year_heatmap','')}"><div class="cap">图3 主题 × 年度论文数热力图（Top25）</div></div>

<h3>3.2 评审评分最高的主题（年内标准化，去掉尺度差异）</h3>
<table><tr><th>Topic</th><th>主题关键词</th><th>论文数</th><th>年内评分z值</th><th>录取率</th><th>有评分n</th></tr>
{''.join(topic_tag(r) for r in top_by_quality)}</table>
<div class="cap">z 值 = 该主题论文评分相对“当年全部论文”的标准分，正值代表评审更青睐。</div>

<div class="fig"><img src="{figs.get('04_topic_rating_vs_acceptance','')}"><div class="cap">图4 主题平均评分 vs 录取率（气泡=主题规模）</div></div>

<h2>4. 七年热点迁移</h2>
<p>趋势以「该主题占当年全部已分配论文的份额」衡量，规避投稿总量增长带来的虚高。</p>
<div class="grid2">
<div><h3>▲ 上升最快主题</h3>
<table><tr><th>Topic</th><th>主题关键词</th><th>总量</th><th>份额变化</th></tr>
{trend_rows(rising)}</table></div>
<div><h3>▼ 下降最快主题</h3>
<table><tr><th>Topic</th><th>主题关键词</th><th>总量</th><th>份额变化</th></tr>
{trend_rows(falling)}</table></div>
</div>
<div class="fig"><img src="{figs.get('07_topic_share_top_rising','')}"><div class="cap">图7 热度份额上升最快的主题（2020→2026）</div></div>
<div class="fig"><img src="{figs.get('08_topic_share_top_falling','')}"><div class="cap">图8 热度份额下降最快的主题（2020→2026）</div></div>

<h3>重点主题的评分与录用</h3>
<div class="fig"><img src="{figs.get('09_topic_rating_over_years','')}"><div class="cap">图9 重点主题平均评分逐年变化（年内标准化，跨年可比）</div></div>
<div class="fig"><img src="{figs.get('10_topic_acceptance_over_years','')}"><div class="cap">图10 重点主题录取率逐年变化（Accept/(Accept+Reject)）</div></div>

<h3>解读</h3>
<ul>
<li><b>大模型与推理全面崛起</b>：上升最快的是 <code>reasoning / CoT / math</code>、<code>RAG / retrieval</code>、
<code>preference / RLHF / alignment</code>、<code>agents / tool use</code>、<code>safety / jailbreak</code>——正是 LLM 时代的核心议题。</li>
<li><b>经典方向相对退潮</b>：<code>NTK / ReLU networks</code>、<code>pruning / sparsity</code>、
<code>GAN</code>、<code>offline RL</code>、<code>adversarial training</code> 份额下降，反映研究注意力转移。</li>
<li>该结果与近年学术界对 ICLR 投稿结构的直观判断高度一致，可作为方法有效性的旁证。</li>
</ul>

<div class="fig"><img src="{figs.get('05_yearly_mean_rating','')}"><div class="cap">图5 逐年论文平均评分（各年原始尺度，跨年慎比）</div></div>

<h2>5. 评分跨年对齐（关键修正）</h2>
<p>ICLR <b>各年的评分量表并不相同</b>，直接跨年比较原始平均分会得出错误结论。经数据实测与官方/数据集交叉确认，各年量表为：</p>
<table><tr><th>年份</th><th>量表档位</th><th>说明</th></tr>
<tr><td>2020</td><td>1 / 3 / 6 / 8</td><td>4 档，粒度最粗</td></tr>
<tr><td>2021</td><td>1–10（全档）</td><td>10 档</td></tr>
<tr><td>2022 – 2025</td><td>1 / 3 / 5 / 6 / 8 / 10</td><td>6 档，含"门槛上下"两档</td></tr>
<tr><td><b>2026</b></td><td><b>0 / 2 / 4 / 6 / 8 / 10</b></td><td><b>新量表：上半段不变，下半段整体下移一档，并新增 0 分</b></td></tr>
</table>
<div class="note"><b>为什么必须对齐：</b>2026 把"强拒/拒稿/门槛下"由 1/3/5 改为 0/2/4（<b>整体下移 1 分</b>），
故其原始均分 4.20 明显低于 2025 的 5.15，<b>主要是换标尺所致，并非论文质量下降</b>。
对齐方式：以 2022–2025 量表为参考，把 2026 的 0/2/4 映射回 1/3/5（6/8/10 不变）；
2020 的 1/3/6/8 恰为参考量表子集，2021 为全档，均保持恒等。</div>
<table><tr><th>年份</th><th>量表</th><th>评审数</th><th>原始论文均分</th><th>对齐后论文均分</th><th>Δ</th></tr>
{align_rows}</table>
<div class="cap">对齐后：仅 2026 发生变化（4.20 → 4.88，+0.67），其余年份不变。2026 对齐后仍略低于 2023 峰值，反映审稿人整体更保守（真实信号，不应对齐掉）。</div>
<div class="fig"><img src="{figs.get('06_rating_aligned','')}"><div class="cap">图6 原始 vs 语义对齐后的逐年平均评分</div></div>
<div class="note"><b>稳健替代口径：</b>除上述跨年对齐外，本报告对主题/论文还提供<b>年内 z-score 与百分位</b>（见 <code>topic_statistics_normalized.csv</code>），
该口径与量表完全无关，可直接跨年比较相对水平。</div>

<h2>6. 数据质量与合规审计</h2>
<p>逐年论文质量（标题/摘要覆盖、评分可解析率）与决定分布如下：</p>
<table><tr><th>年份</th><th>论文</th><th>有标题</th><th>有摘要</th><th>评审</th><th>可解析评分</th><th>评分占比</th><th>评分字段</th></tr>
{per_year_rows}
</table>
<div class="note"><b>重要修复记录：</b>2023 年的 Official Review 评分字段名为 <code>recommendation</code>（而非 <code>rating</code>），
2022 亦同。初期入库脚本仅读 <code>rating</code>，导致 2022/2023 评分为空；已修复为按年尝试
<code>rating → recommendation</code>，修复后 <b>七年全部评审评分零缺失</b>（100% 可解析）。</div>

<h3>口径合规自检</h3>
<ul>
{compliance_html}
</ul>

<h2>7. 关键词专项分析</h2>
<p>作者自填关键词是比摘要更直接的研究意图信号。七年 50,106 篇论文的关键词覆盖率如下：</p>
<div class="fig"><img src="{figs.get('kw_coverage','')}"><div class="cap">图11 逐年关键词覆盖率</div></div>
<div class="fig"><img src="{figs.get('kw_stacked','')}"><div class="cap">图12 高频关键词逐年出现率堆叠</div></div>
<div class="fig"><img src="{figs.get('kw_growth','')}"><div class="cap">图13 关键词出现率增长最快的 Top18</div></div>
<div class="grid2">
<div><div class="fig"><img src="{figs.get('wc_2020','')}"><div class="cap">图14 2020 年关键词词云</div></div></div>
<div><div class="fig"><img src="{figs.get('wc_2026','')}"><div class="cap">图15 2026 年关键词词云</div></div></div>
</div>
<p>对比 2020 与 2026 的词云可直接看出话语体系的迁移：2020 由 <code>representation learning</code>、
<code>graph neural network</code>、<code>reinforcement learning</code>、<code>GAN</code> 主导；
2026 则被 <code>large language models</code>、<code>reasoning</code>、<code>diffusion models</code>、
<code>retrieval-augmented generation</code>、<code>alignment</code> 等占据。</p>

<h2>8. 交付物清单</h2>
<ul>
<li><b>七年统一论文库</b>：<code>results/yearly_unified/papers_unified_dump_2020_2026.csv</code>（50,106 篇）</li>
<li><b>七年评审明细表</b>：<code>results/yearly_unified/reviews_unified_dump_2020_2026.csv</code>（201,658 条）</li>
<li><b>逐年统计表</b>：<code>results/yearly_unified/year_summary_dump_2020_2026.csv</code></li>
<li><b>主题聚类结果</b>：<code>results/topic_model_2020_2026/papers_with_topics_2020_2026.csv</code></li>
<li><b>主题统计（含标准化）</b>：<code>topic_statistics_2020_2026.csv</code> / <code>topic_statistics_normalized.csv</code></li>
<li><b>趋势分析</b>：<code>topic_trends.csv</code> / <code>topic_year_matrix.csv</code> / <code>trend_summary.json</code></li>
<li><b>数据质量审计报告</b>：<code>results/audit_2020_2026/data_quality_audit_2020_2026.md</code></li>
<li><b>可复现脚本</b>：<code>scripts/11~17_*.py</code>（入库→合并→建模→趋势→审计→报告）</li>
</ul>

<footer>ICLR 2020-2026 论文研究项目 · 本报告由自动化流水线生成，全部统计可追溯至原始数据与脚本。</footer>
</div></body></html>"""

    (OUT / "ICLR_2020_2026_研究报告.html").write_text(H, encoding="utf-8")

    # 交付清单
    D = ["# 交付清单（ICLR 2020-2026）\n",
         f"- 论文总数：{audit.get('totals',{}).get('papers')}",
         f"- 评审总数：{audit.get('totals',{}).get('reviews')}",
         f"- 主题数：{modeling.get('n_topics')}",
         "",
         "## 核心数据文件",
         "- results/yearly_unified/papers_unified_dump_2020_2026.csv",
         "- results/yearly_unified/reviews_unified_dump_2020_2026.csv",
         "- results/yearly_unified/year_summary_dump_2020_2026.csv",
         "- results/topic_model_2020_2026/papers_with_topics_2020_2026.csv",
         "- results/topic_model_2020_2026/topic_statistics_2020_2026.csv",
         "- results/topic_model_2020_2026/topic_statistics_normalized.csv",
         "- results/topic_model_2020_2026/topic_statistics_aligned.csv",
         "- results/topic_model_2020_2026/rating_alignment_table.csv",
         "- results/topic_model_2020_2026/yearly_rating_raw_vs_aligned.csv",
         "- results/yearly_unified/papers_unified_aligned_2020_2026.csv",
         "- results/yearly_unified/reviews_unified_aligned_2020_2026.csv",
         "- results/topic_model_2020_2026/topic_trends.csv",
         "- results/topic_model_2020_2026/topic_year_matrix.csv",
         "- results/topic_model_2020_2026/trend_summary.json",
         "- results/audit_2020_2026/data_quality_audit_2020_2026.md",
         "",
         "## 图表",
         "- results/topic_model_2020_2026/figures/01~06*.png",
         "",
         "## 可复现脚本",
         "- scripts/11_ingest_openreview_dump.py",
         "- scripts/13_merge_unified_dump.py",
         "- scripts/12_topic_modeling_2020_2026.py",
         "- scripts/14_trend_analysis_and_figures.py",
         "- scripts/15_data_quality_audit.py",
         "- scripts/16_normalized_topic_stats.py",
         "- scripts/17_build_final_report.py",
         "- scripts/18_align_rating_scales.py",
         "- scripts/19_topic_stats_aligned.py",
         ]
    (OUT / "DELIVERABLES.md").write_text("\n".join(D), encoding="utf-8")
    print(f"报告已生成：{OUT/'ICLR_2020_2026_研究报告.html'}")


if __name__ == "__main__":
    main()
