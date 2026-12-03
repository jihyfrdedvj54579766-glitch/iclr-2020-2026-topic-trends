# 文件导览（接手必读）

> 面向**需要接手这个项目的同学**。
> 读完这份文档，你应该能说清：每个文件是什么、从哪来、哪些真正和作业相关。

---

## 零、先搞清楚一件事：项目里有两套东西

本机项目根目录（`AI-Paper-Trends/`）下面其实混着**两个不同时期的项目**：

| | 旧项目（根目录） | **本次作业（真正要交的）** |
|---|---|---|
| 位置 | `AI-Paper-Trends/` 根目录 | `AI-Paper-Trends/research_2020_2026/` |
| 主题 | 只做了 ICLR **2025** | ICLR **2020–2026 七年** |
| 状态 | 早期探索，已停止维护 | **当前主线，所有结论以它为准** |
| 交付物 | 无 | HTML / DOCX / PDF / PPTX 四份 |

**如果你只关心交作业**，看 `research_2020_2026/` 就够了，根目录的旧文件可以先忽略。

> 本仓库（GitHub 复现包）**只收录作业主线里复现所需的文件**，已把 `research_2020_2026/`
> 下的关键脚本与结果平移到仓库根，因此下文出现的目录名（`scripts/`、`results/`、`deliverables/`）
> 在本仓库里都直接位于根目录。

下文第一～三节讲**作业主线**，第四节讲根目录旧项目的遗留文件。

---

## 一、作业主线：`research_2020_2026/`

```
research_2020_2026/
├── scripts/          ← 全部分析脚本（按编号顺序执行）
├── results/          ← 所有分析结果（CSV / JSON / 图片 / 成品）
├── data/             ← 原始数据（体积很大，不进 Git）
└── .venv/            ← Python 虚拟环境（不进 Git）
```

### 1.1 `scripts/` — 分析流水线

按编号顺序执行即可复现。**编号就是执行顺序**。

#### 数据入口

| 脚本 | 作用 |
|---|---|
| `00_unpack_data.py` | **复现第一步**。把随包的 `.csv.gz` 解压成脚本期望的 `.csv`。幂等，可反复执行。 |
| `11_ingest_openreview_dump.py` | **数据入口**（从零重跑时才用）。解析原始 dump → 逐年论文/评审 CSV。<br>会优先使用 `data/refresh_2026/`（重爬的 2026 数据），否则回落到第三方归档。 |
| `13_merge_unified_dump.py` | 合并七年 → 统一库。输出 **50,106 篇 / 201,658 条**，并做去重校验。 |

#### 主题建模

| 脚本 | 作用 |
|---|---|
| `12_topic_modeling_2020_2026.py` | **核心**。SPECTER2 向量化 → UMAP 降维 → HDBSCAN 聚类 → BERTopic 表征。<br>输出 251 个主题。**用 GPU 跑，约 15 分钟。** |
| `refresh/refresh_topic_decisions.py` | 用最新统一库覆盖主题文件里的 `decision` 字段。<br>用途：主题文件里的决定分类会过期，重跑 BERTopic 太贵（14 分钟），这个小脚本几秒搞定。 |

#### 评分处理

| 脚本 | 作用 |
|---|---|
| `18_align_rating_scales.py` | **关键修正**。评分跨年语义对齐（2026 新量表 0/2/4 → 1/3/5）。<br>对齐后 2026 均分 4.203 → 4.875。 |
| `19_topic_stats_aligned.py` | 把对齐分聚合到主题级。 |
| `16_normalized_topic_stats.py` | 年内 z-score / 百分位标准化，作为跨年比较的稳健替代口径。 |

#### 主题 × 年份分析（作业要求"随年份的变化"）

| 脚本 | 作用 |
|---|---|
| `30_topic_year_metrics.py` | **核心表**。输出 1,757 行，覆盖 251 主题 × 7 年的热度/均分/录取率。 |
| `31_topic_trend_figures.py` | 生成主题升降趋势图（图 7–12）。 |

#### 年度趋势与图表

| 脚本 | 作用 |
|---|---|
| `14_trend_analysis_and_figures.py` | 年度趋势汇总，生成图 1–6 和 `trend_summary.json`。 |
| `28_keywords_analysis.py` | 关键词专项：词云、覆盖率、增长率。 |
| `15_data_quality_audit.py` | 数据质量审计（重复、缺失、口径一致性）。 |

#### 报告生成

| 脚本 | 作用 |
|---|---|
| `17_build_final_report.py` | 生成 HTML 总报告（8 章，图片 base64 内联）。 |
| `20_html_to_docx_inline_images.py` | HTML → Word（**主项目内**，未收入复现包；需 `html-for-docx` 环境）。 |

#### 爬取（`scripts/crawl/`）

| 脚本 | 作用 | 需要账号 |
|---|---|---|
| `crawl_with_replies.py` | **推荐**。有头 Chrome 过 Turnstile + 页内 fetch + `details=replies`。抓 ICLR 2026 全量。 | 否 |
| `29_refresh_2026.py` | 官方 SDK 路线，`--anon`（匿名）或 `--login`（账号密码）两种模式。 | `--login` 需要 |
| `refresh_topic_decisions.py` | 用最新统一库覆盖主题文件里的 `decision` 字段（几秒）。 | 否 |
| `pw_headed_cookie.py` | 单独导出 cookie，用于调试。<br>**输出含凭据，绝不外传。** | 否 |
| `00_check_openreview.py` | 连通性自检。 | 否 |

> 两条爬取路线的选择与原理见 [`CRAWLING.md`](CRAWLING.md)。

> 零散编号 `00a`–`00z`、`20`–`27` 是**数据核查与排查脚本**，
> 用来验证投稿范围、forum 集合、withdraw 异常等。**不影响主流程，可跳过。**

### 1.2 `results/` — 结果目录

这是**主项目**（`research_2020_2026/`）内的目录，体积很大；复现包里只挑了必需子集（见第三节）。

| 目录/文件（主项目内） | 体积 | 说明 |
|---|---|---|
| `yearly_unified/` | 428 MB | 七年统一库（论文/评审/年度汇总）。**体积大，不进 Git。** |
| `topic_model_2020_2026/` | 172 MB | 主题建模结果。 |
| `submission_audit/` | 341 MB | 投稿范围审计中间产物。不进 Git。 |
| `report_2020_2026/` | 13 MB | **四份成品交付物**。 |
| `keywords_2020_2026/` | 11 MB | 关键词分析结果。 |
| `deliverables/` | 6 MB | PPT 工程 + `.pptx`。 |
| `audit_2020_2026/` | 56 KB | 数据质量审计报告。 |

**复现包内 `results/` 的实际结构**（即上表的精简子集）：

```
results/
├── yearly_unified/            ← 逐年 dump（.csv.gz）、dump_ingest_report.json、year_summary
├── topic_model_2020_2026/     ← papers_with_topics（.csv.gz）+ 主题统计/趋势 + figures/
├── keywords_2020_2026/        ← 关键词频次/趋势 + figures/（词云）
└── audit_2020_2026/           ← 数据质量与口径审计
```

**核心结果文件**（`topic_model_2020_2026/` 下，进 Git）：

| 文件 | 说明 |
|---|---|
| `papers_with_topics_2020_2026.csv.gz` | 逐篇结果，含 `topic` 列与**完整摘要**（27 MB 压缩 / 84 MB 解压）。**进 Git 的是 6 个 `.partNN` 分片**（每个约 5 MB），`00_unpack_data.py` 自动还原，无需手动合并。 |
| `topic_statistics_2020_2026.csv` | 主题总览：论文数、均分、接收率。 |
| `topic_statistics_aligned.csv` | 同上，均分换为跨年对齐分。 |
| `topic_statistics_normalized.csv` | 同上，附加年内 z-score。 |
| `topic_trends.csv` | **主题升降榜**（早期 vs 后期份额）。 |
| `topic_year_metrics.csv` | **核心表**。1,757 行，主题 × 年份全指标。 |
| `trend_summary.json` | 年度趋势汇总（录取率、均分、评分尺度）。 |
| `modeling_summary.json` | 建模参数与结果摘要（251 主题、outlier 31.6%）。 |

**图（`topic_model_2020_2026/figures/`）**

| 图 | 内容 |
|---|---|
| `01_yearly_papers_acceptance.png` | 逐年投稿量与录取率 |
| `02_topic_sizes_top20.png` | 主题规模 Top20 |
| `03_topic_year_heatmap.png` | 主题 × 年份热力图 |
| `04_topic_rating_vs_acceptance.png` | 均分 vs 接收率散点 |
| `05_yearly_mean_rating.png` | 逐年均分 |
| `06_rating_aligned.png` | 评分对齐前后对比 |
| `07_topic_share_top_rising.png` | 上升最快主题 |
| `08_topic_share_top_falling.png` | 下降最快主题 |
| `09_topic_rating_over_years.png` | 重点主题均分逐年 |
| `10_topic_acceptance_over_years.png` | 重点主题接收率逐年 |
| `11_unknown_vs_known_rate.png` | 录取率（唯一口径） |
| `12_keywords_top_growth.png` | 关键词增长榜 |

### 1.3 `data/` — 原始数据（不进 Git）

| 目录 | 体积 | 说明 |
|---|---|---|
| `raw/iclr_openreview_dump/iclr.tar.bz2` | 512 MB | 第三方归档，含 2020–2025。 |
| `raw/iclr_openreview_dump/extracted/` | — | 解压后的分年数据。 |
| `refresh_2026/iclr_2026/` | 1.1 GB | **自行重爬的 2026 数据**。 |

---

## 二、四份成品交付物

位置：`deliverables/`（主项目内为 `research_2020_2026/results/report_2020_2026/`）

| 文件 | 内容 |
|---|---|
| `ICLR_2020_2026_研究报告.html` | 8 章完整报告，15 图 base64 内联，**单文件可直接双击打开**。 |
| `ICLR_2020_2026_研究热点挖掘与主题演变分析.docx` | 同内容的 Word 版（9 表 / 15 图）。 |
| `ICLR_2020_2026_研究热点挖掘与主题演变分析.pdf` | 20 页 PDF。 |
| `ICLR_2020_2026研究汇报.pptx` | 14 页汇报幻灯片。 |

PPT 工程在 `results/deliverables/ICLR_2020_2026_研究汇报/`：

- `STORY.md` — 叙事大纲与数据锚点
- `slides/01.slide` … `14.slide` — 逐页 DSL 源码
- `assets/` — 幻灯片用图

> `.slide` 是纯文本 DSL，改文案直接编辑即可，改完需重新渲染成 `.pptx`。

---

## 三、如果只是复现，最少需要哪些文件

按重要性排：

1. **看结论**：`deliverables/` 四份成品，什么都不用跑。
2. **看数据**：`results/topic_model_2020_2026/topic_year_metrics.csv` + `topic_trends.csv`
3. **重跑统计与图表（推荐，无需 GPU）**：`scripts/` + `results/yearly_unified/*.csv.gz` + `results/topic_model_2020_2026/papers_with_topics_2020_2026.csv.gz`
4. **从零重跑（需原始数据 + GPU）**：另需 `data/` 原始 dump + 重跑 `12_topic_modeling`
5. **重爬 2026**：`scripts/crawl/` + 见 `CRAWLING.md`

### 复现包的数据约定

GitHub 复现包（`github_repro_pkg/`）按上面的第 3 档组织，即**不重跑聚类也能完整复现所有统计与图表**：

- **随包发布**（必需输入）：
  - `results/yearly_unified/dump_20XX_papers.csv.gz` / `dump_20XX_reviews.csv.gz`（14 个逐年表）
  - `results/yearly_unified/dump_ingest_report.json`、`year_summary_dump_2020_2026.csv`
  - `results/topic_model_2020_2026/papers_with_topics_2020_2026.csv.gz`（聚类输出，含**完整摘要**）
- **不随包发布**（脚本秒级重建的派生物，跑一遍就有）：
  - `papers_unified_dump_2020_2026.csv`（脚本 13 生成）
  - `papers_unified_aligned_2020_2026.csv`、`reviews_unified_aligned_2020_2026.csv`（脚本 18 生成）
  - `reviews_unified_dump_2020_2026.csv`（脚本 13 生成）
  - `papers_rating_normalized.csv`（脚本 16 生成）

**复现步骤**：

```bash
python scripts/00_unpack_data.py            # 1) 解压随包数据
python scripts/13_merge_unified_dump.py     # 2) 重建七年统一库
python scripts/18_align_rating_scales.py    # 3) 评分跨年对齐
python scripts/19_topic_stats_aligned.py    # 4) 主题级对齐分
python scripts/16_normalized_topic_stats.py # 5) 年内标准化
python scripts/30_topic_year_metrics.py     # 6) 主题 × 年份核心表
python scripts/31_topic_trend_figures.py    # 7) 主题趋势图
python scripts/14_trend_analysis_and_figures.py  # 8) 年度趋势
python scripts/28_keywords_analysis.py      # 9) 关键词分析
python scripts/15_data_quality_audit.py     # 10) 质量审计
python scripts/17_build_final_report.py     # 11) HTML 报告
```

实测 1–2 分钟，输出与随包结果**逐字节一致**。

> 为什么大表是 `.csv.gz` 而不是直接删减？因为摘要占论文表体积约 80%，而摘要正是
> SPECTER2 + BERTopic 的聚类输入，**任何截断都会改变聚类结果**。所以只做无损压缩，不动内容。

---

## 四、根目录旧项目遗留文件

**可以忽略，但列出来免得你困惑。**

| 文件/目录 | 说明 |
|---|---|
| `src/` | 旧版 ICLR 2025 分析代码（`get_papers.py`、`analyze.py` 等）。 |
| `scripts/`（根目录的） | 旧版主题图谱脚本（`build_topic_atlas.py` 等）。 |
| `notebooks/` | 旧版 Jupyter 教程。 |
| `main.py` | 旧版入口。 |
| `fetch_reviews_bulk.py` | 旧版评审抓取。 |
| `compare_topics.py`、`export_all_topics.py`、`inspect_topic_groups.py` | 旧版主题对比辅助脚本。 |
| `data/`（根目录的） | 旧版 ICLR 2025 数据。 |
| `models/` | SPECTER2 模型缓存。**新旧项目共用，别删。** |
| `README.md`、`README_cn.md` | 旧版项目说明（讲的是 2025）。 |
| `README_*.txt` | 旧版中文说明（部分文件名乱码，是编码问题）。 |
| `ICLR 2025 论文研究热点挖掘项目交接说明.txt` | 旧版交接文档。 |
| `project_file_inventory.csv`、`project_tree.txt` | 自动生成的文件清单。 |
| `requirements.txt`（根目录的） | 旧版依赖，**本项目用 `github_repro_pkg/requirements.txt`**。 |

---

## 五、接手建议

**第一天**：读 `README.md` → 打开 HTML 报告 → 跑一遍 `topic_year_metrics.csv` 的透视表感受数据。

**第二天**：读 `docs/CRAWLING.md`，理解数据是怎么来的、为什么必须重爬 2026。

**上手改**：改 `slides/*.slide` 最安全（纯文本）。改分析逻辑从 `30_topic_year_metrics.py` 入手（它只依赖已有结果，几十秒就能跑完）。

**小心三个坑**：
1. 重跑 `12_topic_modeling_2020_2026.py` 会**重新编号主题**，所有引用 `topic_id` 的地方都要跟着更新。
2. 任何脚本改动后，四份成品都要**重新生成**，否则数字会打架。
3. `or_cookies.json` 含真实凭据，任何时候都不要提交到 Git。