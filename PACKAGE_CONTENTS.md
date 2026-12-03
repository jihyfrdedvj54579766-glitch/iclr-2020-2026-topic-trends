# 复现包内容清单

> 这份清单回答一个问题：**这个仓库里放了什么、没放什么、为什么。**
> 一共 100 个文件，83 MB。

---

## 一、仓库里有什么

```
github_repro_pkg/
├── README.md                   核心结论 + 数据口径 + 复现步骤
├── requirements.txt            依赖，按 A/B/C 三组划分
├── LICENSE                     MIT + 第三方资源声明
├── .gitignore                  排除规则（凭据 / 派生物 / 缓存）
│
├── scripts/                    18 个分析脚本
│   ├── 00_unpack_data.py       ★ 解压随包数据（复现第一步）
│   ├── 11_ingest_...           解析原始 dump（仅从零重跑时用）
│   ├── 12_topic_modeling_...   BERTopic 聚类（仅重新聚类时用，需 GPU）
│   ├── 13_merge_unified_dump   合并七年统一库
│   ├── 14 / 15 / 16 / 17       趋势 / 审计 / 标准化 / 报告
│   ├── 18 / 19 / 30 / 31       评分对齐 / 主题聚合 / 年度指标 / 趋势图
│   └── crawl/                  5 个爬取脚本（含匿名版 + 账号密码版）
│
├── results/                    72 个结果文件
│   ├── yearly_unified/         逐年论文/评审表（14 个 .csv.gz）+ 汇总
│   ├── topic_model_2020_2026/  聚类结果、主题统计、趋势、图表
│   ├── keywords_2020_2026/     关键词频次、增长率、词云
│   └── audit_2020_2026/        数据质量与口径审计
│
├── deliverables/               4 份成品
│   ├── ICLR_2020_2026_研究报告.html
│   ├── ...研究热点挖掘与主题演变分析.docx
│   ├── ...研究热点挖掘与主题演变分析.pdf
│   └── ICLR_2020_2026研究汇报.pptx
│
└── docs/
    ├── CRAWLING.md             两套爬取方案对比 + 第三方出处声明
    └── FILE_GUIDE.md           文件导览（给接手的同学）
```

---

## 二、仓库里**没有**什么

| 不包含 | 大小 | 为什么不放 | 想要怎么办 |
|---|---|---|---|
| 原始数据归档 `iclr.tar.bz2` | 512 MB | 第三方公开仓库已有，重复放没必要 | 按 README「数据获取」下载 |
| 重爬的 2026 原始 jsonl | 1.1 GB | 已解析成 `dump_2026_*.csv.gz` 随包发布 | 需要原始数据才按 `CRAWLING.md` 重爬 |
| SPECTER2 模型缓存 | 约 500 MB | 首次运行自动从 HuggingFace 下载 | 设 `HF_ENDPOINT=https://hf-mirror.com` 加速 |
| 向量缓存 `.npy` | 数百 MB | 只重跑聚类才需要，且可由脚本重建 | 跑 `12_topic_modeling` 会生成 |
| `papers_unified_dump` | 84 MB | **脚本 13 秒级重建**，属派生物 | 跑 `13_merge_unified_dump.py` |
| `reviews_unified_dump` | 38 MB | 同上 | 同上 |
| `papers_unified_aligned` | 84 MB | **脚本 18 重建** | 跑 `18_align_rating_scales.py` |
| `reviews_unified_aligned` | 38 MB | 同上 | 同上 |
| `papers_rating_normalized` | 85 MB | **脚本 16 重建** | 跑 `16_normalized_topic_stats.py` |
| 投稿范围审计中间产物 | 341 MB | 早期探索，与作业结论无关 | 不需要 |
| `or_cookies.json` | — | **含真实会话凭据，绝不能公开** | 自己爬取时生成 |
| `.env` / `.pw_profile/` | — | 同上，含账号与登录态 | 自己创建 |

> 关键判断标准：**能被脚本快速重建的，就不进仓库。** 这样仓库小而干净，
> 同时又不会丢失任何能推导出结论的信息。

---

## 三、为什么要用 `.csv.gz`

`results/` 下的论文表含**完整摘要**，而摘要占论文表体积约 **80%**
（最长 4,999 字符、平均 1,345 字符）。

**摘要正是 SPECTER2 + BERTopic 聚类的输入** —— 一旦截断，复现者重跑聚类会得到
**完全不同的主题**，那就失去复现的意义了。

所以处理原则是：

- ❌ **不截断**（截断会改变计算结果）
- ❌ **不删列**（除非确认无任何脚本读取，如 `authors`）
- ✅ **只做 gzip 无损压缩**，配一键解压脚本

解压后与主项目数据**逐字节相同**。

### 关于最大单文件的分片

`papers_with_topics_2020_2026.csv.gz`（27 MB，含完整摘要，解压后 84 MB）在部分网络环境下
**单次上传不稳定**，因此随包发布为 6 个分片：

```
results/topic_model_2020_2026/papers_with_topics_2020_2026.csv.gz.part00
                                                            ... .part05
```

每个约 5 MB。`python scripts/00_unpack_data.py` 会**自动按序号拼接还原**成完整 `.gz`，
再解压成 `.csv`，对使用者完全透明——你无需手动 `cat` 合并。

> 分片合并后与原文件**逐字节一致**，解压内容也一致（已用 `cmp` + `gzip -dc | cmp` 双重校验）。

---

## 四、复现要跑哪些命令

```bash
# 第 0 步：解压随包数据（幂等，可重复执行）
python scripts/00_unpack_data.py

# 第 1~11 步：统计与图表（实测 78 秒，无需 GPU）
python scripts/13_merge_unified_dump.py
python scripts/18_align_rating_scales.py
python scripts/19_topic_stats_aligned.py
python scripts/16_normalized_topic_stats.py
python scripts/30_topic_year_metrics.py
python scripts/31_topic_trend_figures.py
python scripts/14_trend_analysis_and_figures.py
python scripts/28_keywords_analysis.py
python scripts/15_data_quality_audit.py
python scripts/17_build_final_report.py
```

以上全部跑完，输出与仓库内结果**逐字节一致**（已实测 16/16 通过）。

若只想**重新聚类**，才需要额外跑 `12_topic_modeling_2020_2026.py`（GPU，约 15 分钟）；
若只想**重新爬取**，才需要 `scripts/crawl/` 下的脚本。

---

## 五、第三方资源声明

| 资源 | 用途 | 许可 |
|---|---|---|
| [qhjqhj00/iclr-openreview-reviews](https://github.com/qhjqhj00/iclr-openreview-reviews) | 2020–2025 历史数据归档；匿名爬取思路参考 | MIT（本项目**未收录其源码**） |
| [allenai/specter2](https://huggingface.co/allenai/specter2) | 论文文本向量化 | Apache-2.0 |
| ICLR 论文与评审数据 | 研究对象 | 版权归原作者与 OpenReview，仅用于学术研究 |
