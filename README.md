# ICLR 2020–2026 论文研究热点挖掘与主题演变分析

用 7 年 **50,106 篇** ICLR 投稿论文与 **201,658 条**评审记录，通过无监督文本聚类自动发现 **251 个研究主题**，
量化每个主题的**热度、平均分、接收率**在 2020→2026 的演变，还原"LLM 时代"研究版图的迁移过程。

> 本仓库只收录**复现所需的最小文件集**，不含原始数据转储（512 MB）、向量缓存与可重新生成的中间表。
> 完整原始数据来源见下文「数据获取」；**想知道仓库里放了什么、没放什么、为什么，见
> [`PACKAGE_CONTENTS.md`](PACKAGE_CONTENTS.md)。**

**关于数据体积**：`results/` 下的论文表含完整摘要（摘要占体积约 80%），而摘要正是
SPECTER2 + BERTopic 聚类的输入，**不能截断**。因此本仓库对大表只做**无损 gzip 压缩**（`*.csv.gz`），
只保留聚类输出与逐年 dump；像 `papers_unified_dump`、`reviews_unified_dump` 这类**可由脚本秒级重建**的
派生物不随包发布。复现前先跑一次解压脚本即可：

```bash
python scripts/00_unpack_data.py     # 把 *.csv.gz 解压成脚本期望的 .csv
```

---

## 一、核心结论

### 1. 投稿量七年增长约 9 倍，录取率稳定在 31%–43%

| 年份 | 投稿 | 录用 | 拒稿 | 撤回 | 桌拒 | 录取率 |
|---|---|---|---|---|---|---|
| 2020 | 2,213 | 687 | 1,526 | 0 | 0 | **31.0%** |
| 2021 | 2,594 | 859 | 1,735 | 0 | 0 | 33.1% |
| 2022 | 2,617 | 1,094 | 1,523 | 0 | 0 | 41.8% |
| 2023 | 3,792 | 1,573 | 2,219 | 0 | 0 | 41.5% |
| 2024 | 7,404 | 2,260 | 3,431 | 1,660 | 53 | 39.7% |
| 2025 | 11,672 | 3,703 | 4,911 | 2,988 | 70 | **43.0%** |
| 2026 | 19,814 | 5,351 | 8,345 | 5,210 | 908 | 39.1% |

**录取率口径（全项目唯一口径）**：

```
录取率 = Accept / (Accept + Reject)
```

撤回（Withdraw）与桌面拒稿（Desk Reject）**全程不进入分母**——它们既不是"评审后被判定不录用"，
也不属于数据缺失，放进去会系统性低估录取率。

### 2. 研究版图从"模型结构"迁移到"大模型能力"

**上升最快（份额，早期 2020–22 → 后期 2024–26）**

| 主题 | 早期 | 后期 | 变化 |
|---|---|---|---|
| 偏好对齐 / 奖励建模 (T6) | 0.10% | 1.96% | **+1.86pp（19.5×）** |
| 安全 / 越狱攻击 (T5) | 0.25% | 1.94% | +1.69pp |
| 扩散模型 (T7) | 0.42% | 1.74% | +1.31pp |
| 智能体 / GUI (T11) | 0.06% | 1.32% | **+1.26pp（22.3×）** |
| 文生图 (T15) | 0.09% | 1.29% | +1.20pp |
| 具身智能 / 机器人 (T1) | 1.50% | 2.56% | +1.06pp |

**下降最快**

| 主题 | 早期 | 后期 | 变化 |
|---|---|---|---|
| 对抗攻击 (T2) | 6.77% | 1.82% | **−4.96pp** |
| 图神经网络 (T0) | 5.91% | 3.21% | −2.70pp |
| 离线强化学习 (T8) | 3.10% | 1.09% | −2.00pp |
| ReLU 网络 / NTK (T17) | 2.57% | 0.66% | −1.91pp |
| GAN (T78) | 1.82% | 0.12% | −1.71pp |

若把 30 个 LLM 相关主题簇合并统计，其份额从 **2.13%（2020）→ 22.81%（2026）**，是版图迁移最直接的证据。

### 3. 热门 ≠ 容易中

2026 年各新兴主题的接收率与全会议 39.1% 基本持平，热度并未带来录取优势：

| 主题 | 2026 份额 | 2026 均分（10 分制） | 2026 接收率 |
|---|---|---|---|
| 具身智能 / 机器人 (T1) | 3.38% | 5.06 | 46.8% |
| 安全 / 越狱 (T5) | 2.60% | 4.85 | 38.0% |
| 智能体 / GUI (T11) | 2.30% | 4.97 | 45.2% |
| 偏好对齐 (T6) | 2.00% | 5.02 | 41.8% |
| 图神经网络 (T0) | 1.72% | 4.81 | 30.0% |

---

## 二、必须声明的数据口径

这些口径决定了数字能不能跨年比较，是本项目最重要的方法学约定。

### 1. 基本单元 = Forum，不是 Note

OpenReview 上同一篇论文可能有多个 Note（不同版本、不同 invitation）。
本项目一律以 **forum_id** 去重，**50,106 就是 50,106 篇不同的论文**，不存在重复计数。

### 2. Review 只用于评分，Decision 只用于结果

两者来自不同 invitation，绝不混用：
- **评分**：只取 `Official_Review` 里的 rating / recommendation 字段
- **录用结果**：只取 `Decision` 的最终判定 + 论文自身的 `venueid` 状态

### 3. Unknown Decision 绝不并入 Reject

2020–2023 的原始归档里存在少量无法判定结果的论文，标记为 `Unknown`，
**单独统计、不进入录取率分母**，也不当作拒稿。

### 4. 缺失评分绝不填 0

没有评分的论文在算均分时直接排除，`rating_n` 字段记录实际参与计算的样本数。
填 0 会让均分被系统性拉低。

### 5. 评分尺度七年变过三次，跨年必须对齐

| 年份 | 评分档位 |
|---|---|
| 2020 | 1 / 3 / 6 / 8 |
| 2021 | 1–10 连续 |
| 2022–2025 | 1 / 3 / 5 / 6 / 8 / 10 |
| **2026** | **0 / 2 / 4 / 6 / 8 / 10**（新量表，整体下移 1 分） |

2026 换了新量表，直接用原始分会得出"2026 论文质量暴跌"的错误结论。
本项目做语义对齐：**0/2/4 → 1/3/5**，其余档位平移。
对齐后 2026 均分从 **4.203 → 4.875（Δ = +0.672）**，与 2025 的 5.150 落在同一水平。

### 6. 聚类只用标题 + 摘要

**绝不使用评分与录用结果作为聚类特征**，否则会造成标签泄漏，
得出的"高分区主题"只是把已录用论文重新分组，毫无信息量。

### 7. 2020–2023 与 2024–2026 的采集口径不同

- **2020–2023**：`venueid` 为 `Blind_Submission`，第三方归档只含盲审阶段论文，
  **不含**撤回与桌拒记录（这也是上表里 2020–2023 撤回/桌拒为 0 的原因）
- **2024–2026**：`venueid` 为 `Submission`，为全量投稿，**包含**撤回与桌拒

这个差异不影响录取率（因为撤回/桌拒不进分母），但影响"投稿总量"的理解：
2020–2023 的投稿数实际是"进入盲审的论文数"。

### 8. 撤回 / 桌拒的判定方式

撤回与桌拒**不会产生 reply**，它们是论文 Note 自身 `venueid` 的状态变更。
因此 2024+ 一律用 `venueid` 后缀判定：

```
Withdrawn_Submission      → Withdraw
Desk_Rejected_Submission  → Desk_Reject
Rejected_Submission       → Reject
Conference（且 year>=2024）→ Accept
```

2026 有 **477 篇**属于"决定公布后又撤稿"——decision 文本仍写着 Accept/Reject，
但 `venueid` 已变为 `Withdrawn`。本项目一律以 **最终 venueid** 为准，归入 Withdraw。

> 注意：2022/2023 的 `venueid` 全为 `ICLR.cc/2022/Conference`，不带结论后缀，
> 所以 `suffix == "Conference"` 只在 `year >= 2024` 时才判为 Accept，否则会把全部论文误判为录用。

---

## 三、快速开始

### 环境准备

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

`requirements.txt` 分三组：
- **A 组（统计与图表）**：复现全部结果所需，轻量、无需 GPU；
- **B 组（主题建模）**：仅重跑 `12_topic_modeling` 时需要，含 torch / bertopic，首次运行会从 HuggingFace 下载
  `allenai/specter2_base` 与 `allenai/specter2`（proximity adapter），约 500 MB；
- **C 组（爬取）**：仅重爬数据时需要。

国内网络建议先设置镜像：

```bash
export HF_ENDPOINT=https://hf-mirror.com
```

### 用已有结果直接看结论（不需要跑模型）

`results/` 已包含全部最终结果表（大表为 `.csv.gz`），`deliverables/` 里有 HTML / Word / PDF / PPTX 四份成品，
可以直接查看。

### 完整复现

本仓库已附带**逐年论文/评审表**（`results/yearly_unified/dump_20XX_*.csv.gz`）与**聚类结果**
（`results/topic_model_2020_2026/papers_with_topics_2020_2026.csv.gz`，因体积较大以 6 个 `.partNN`
分片发布，`00_unpack_data.py` 会自动还原），因此**无需重新爬取、无需 GPU**，
即可完整复现全部统计与图表：

```bash
# 0) 解压随包数据
python scripts/00_unpack_data.py

# 1) 合并七年统一库（输出 50,106 篇 / 201,658 条评审）
python scripts/13_merge_unified_dump.py

# 2) 评分跨年对齐
python scripts/18_align_rating_scales.py

# 3) 主题级聚合与趋势
python scripts/19_topic_stats_aligned.py
python scripts/16_normalized_topic_stats.py
python scripts/30_topic_year_metrics.py
python scripts/31_topic_trend_figures.py

# 4) 年度趋势与图表
python scripts/14_trend_analysis_and_figures.py

# 5) 关键词分析（词云、覆盖率、增长率）
python scripts/28_keywords_analysis.py

# 6) 数据质量审计
python scripts/15_data_quality_audit.py

# 7) 生成 HTML 总报告
python scripts/17_build_final_report.py
```

以上步骤在本机实测约 **1–2 分钟**，输出与仓库内结果**逐字节一致**。

### 从零重跑（可选，需要原始数据 + GPU）

只有当你要**重新聚类**或**重新爬取**时才需要：

```bash
# A) 解析原始 dump（需先按「数据获取」准备 data/）
python scripts/11_ingest_openreview_dump.py     # 解析 → 逐年 CSV

# B) 重新聚类（GPU 强烈推荐；CPU 约需数小时）
python scripts/12_topic_modeling_2020_2026.py --min-topic-size 40

# C) 之后继续上面的第 2 步往后
```

实测耗时（RTX 显卡）：向量化约 **738 秒**，聚类约 **119 秒**。

---

## 四、数据获取

### 复现包已含处理后的数据（推荐）

**本仓库已附带解析好的逐年论文/评审表**（`results/yearly_unified/dump_20XX_*.csv.gz`），
因此复现统计与图表**无需任何额外下载**，直接跑「完整复现」的 11 个脚本即可。

只有当你需要**从原始数据重新解析**或**重新爬取**时，才需要下面两步。

### 2020–2025：第三方公开归档（仅从零重跑时需要）

本机直连 OpenReview 官方 API 会被 Cloudflare 拦截（403），因此历史数据采用公开归档：

- 仓库：**[qhjqhj00/iclr-openreview-reviews](https://github.com/qhjqhj00/iclr-openreview-reviews)**
- 文件：`iclr.tar.bz2`（约 512 MB），解压后按 `iclr_2020` … `iclr_2025` 分年存放

下载后放到：

```
data/raw/iclr_openreview_dump/iclr.tar.bz2
```

`scripts/11_ingest_openreview_dump.py` 会自动解压并解析。

**该归档的 `fetch_iclr.py` 为第三方代码，版权归原作者，本仓库未收录，请从原仓库获取。**

### 2026：自行重新爬取

2026 数据在归档中不完整（快照停在 2026-05-08），因此本项目**自行重新爬取**，
脚本在 `scripts/crawl/`。两条路线见 [`docs/CRAWLING.md`](docs/CRAWLING.md)。

爬取结果放到：

```
data/refresh_2026/iclr_2026/papers.jsonl
data/refresh_2026/iclr_2026/reviews.jsonl
```

`11_ingest_openreview_dump.py` 会**优先**使用这个目录（存在即覆盖归档中的 2026 数据）。

---

## 五、目录说明

```
.
├── README.md                  ← 你正在读的文件
├── requirements.txt
├── scripts/
│   ├── 00_unpack_data.py                解压随包数据（复现第一步）
│   ├── 11_ingest_openreview_dump.py     解析原始 dump → 逐年 CSV
│   ├── 13_merge_unified_dump.py         合并七年 → 统一库
│   ├── 12_topic_modeling_2020_2026.py   SPECTER2 + BERTopic 无监督聚类
│   ├── 18_align_rating_scales.py        评分跨年语义对齐
│   ├── 19_topic_stats_aligned.py        主题级对齐评分聚合
│   ├── 16_normalized_topic_stats.py     年内 z-score 标准化
│   ├── 30_topic_year_metrics.py         主题 × 年份：热度/均分/接收率
│   ├── 31_topic_trend_figures.py        主题趋势图
│   ├── 14_trend_analysis_and_figures.py 年度趋势汇总 + 图 1–6
│   ├── 28_keywords_analysis.py          关键词词云/覆盖率/增长率
│   ├── 15_data_quality_audit.py         数据质量审计
│   ├── 17_build_final_report.py         生成 HTML 总报告
│   └── crawl/                  ← 2026 数据爬取（详见 docs/CRAWLING.md）
├── results/
│   ├── yearly_unified/         ← 逐年论文/评审表（.csv.gz）
│   ├── topic_model_2020_2026/  ← 聚类结果、主题统计、趋势表、图表
│   ├── keywords_2020_2026/     ← 关键词频次、趋势、词云
│   └── audit_2020_2026/        ← 数据质量与口径审计
├── deliverables/               ← 四份成品：HTML / DOCX / PDF / PPTX
└── docs/
    ├── CRAWLING.md             ← 两套爬取方案怎么选、怎么用
    └── FILE_GUIDE.md           ← 每个文件是什么、怎么来的、复现怎么操作
```

**数据文件约定**：`.csv.gz` 为压缩存储；跑 `scripts/00_unpack_data.py` 后会生成同名 `.csv`。
`papers_with_topics_2020_2026.csv`（聚类输出）与 14 个逐年 dump 是**必需输入**，必须随包发布；
`papers_unified_dump`、`reviews_unified_dump`、`papers_unified_aligned`、`reviews_unified_aligned`
是脚本 13 / 18 的**派生物**，不随包发布，跑一遍脚本即可重建。

---

## 六、主要产出

| 文件 | 说明 |
|---|---|
| `deliverables/ICLR_2020_2026_研究报告.html` | 8 章完整报告，图片 base64 内联，单文件可直接打开 |
| `deliverables/....docx` | 同一份报告的 Word 版（9 表 / 15 图） |
| `deliverables/....pdf` | 20 页 PDF |
| `deliverables/ICLR_2020_2026研究汇报.pptx` | 14 页汇报幻灯片 |
| `results/topic_model_2020_2026/topic_year_metrics.csv` | 核心表：1,757 行，覆盖 251 主题 × 7 年 |
| `results/topic_model_2020_2026/topic_trends.csv` | 主题升降榜（早期 vs 后期份额对比） |
| `results/keywords_2020_2026/keyword_trends.csv` | 关键词增长率榜（1,027 条） |

---

## 七、已知限制

1. **Outlier 占 31.6%**（15,849 / 50,106）。这是 5 万篇规模、251 簇下的正常水平。
   outlier 多为交叉学科长尾论文，不影响主流趋势判断，但会稀释"份额"的绝对值。
2. **2020–2023 缺撤回/桌拒记录**（源数据本身不含），已在口径说明中声明。
3. **2026 数据抓取于 2026-12-01**。ICLR 2026 的所有决定已发布，但若官方后续修改状态，数字可能微调。
4. **主题编号是本次聚类的结果**，重跑聚类后编号会变（BERTopic 不保证稳定 ID）。
   引用主题请同时写明 `topic_id` 与 `topic_name`。
   **因此：只要你不重跑 `12_topic_modeling`，直接用随包的 `papers_with_topics_2020_2026.csv.gz`，
   主题编号就与本文档完全一致。**
5. **本仓库随包的 `papers_with_topics_2020_2026.csv.gz` 摘要完整**（未截断），
   可直接作为聚类输入重新向量化，不会因数据裁剪产生偏差。

---

## 八、许可与致谢

- 本项目代码：MIT License
- ICLR 论文与评审数据：版权归原作者与 OpenReview 所有，仅用于学术研究
- 历史数据归档：[qhjqhj00/iclr-openreview-reviews](https://github.com/qhjqhj00/iclr-openreview-reviews)（第三方，MIT）
- 文本向量化：[allenai/specter2](https://huggingface.co/allenai/specter2)（Apache-2.0）