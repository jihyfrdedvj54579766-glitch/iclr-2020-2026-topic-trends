# -*- coding: utf-8 -*-
"""
00_unpack_data.py
=================
把随包发布的压缩数据（*.csv.gz / *.json.gz）就地解压成普通 *.csv / *.json，
供后续脚本（11~31）直接读取。

为什么需要这一步
----------------
`results/` 下的论文表包含完整摘要（摘要占体积近 80%），却又必须原样保留——
它是 SPECTER2 + BERTopic 聚类的直接输入，任何截断都会改变聚类结果。
因此发布时只做无损压缩（gzip），而不是裁剪内容。
本脚本负责把压缩包还原成脚本期望的原始文件名。

分片说明
--------
最大的单文件 `papers_with_topics_2020_2026.csv.gz`（27 MB）在部分网络环境下
单次上传不稳定，因此发布时被切成若干 `*.csv.gz.partNN` 分片（每个约 5 MB）。
本脚本会自动把这些分片按序号拼接还原成完整 `.gz`，再做解压，对使用者透明。

用法
----
    python scripts/00_unpack_data.py            # 合并分片 + 解压所有缺失的 .gz
    python scripts/00_unpack_data.py --force    # 已存在也覆盖解压

幂等：已还原/已解压的文件默认跳过，可反复执行。
"""
import argparse
import gzip
import re
import shutil
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(__file__).resolve().parents[1]

PART_RE = re.compile(r"^(?P<base>.+)\.part(?P<idx>\d+)$")


def merge_parts(force=False):
    """把 xxx.gz.partNN 分片按序号合并还原成 xxx.gz。"""
    groups = {}
    for p in BASE.rglob("*.part*"):
        if not p.is_file():
            continue
        m = PART_RE.match(p.name)
        if not m:
            continue
        groups.setdefault(p.parent / m.group("base"), []).append((int(m.group("idx")), p))

    merged = skipped = 0
    for target, parts in sorted(groups.items()):
        if target.exists() and not force:
            skipped += 1
            continue
        parts.sort(key=lambda t: t[0])
        with open(target, "wb") as out:
            for _, part in parts:
                with open(part, "rb") as f:
                    shutil.copyfileobj(f, out)
        merged += 1
        print(f"  合并 {len(parts)} 个分片 -> {target.relative_to(BASE)}")
    return merged, skipped


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="覆盖已存在的解压/合并文件")
    args = ap.parse_args()

    # 第一步：还原分片
    merged, mskip = merge_parts(force=args.force)
    if merged or mskip:
        print(f"分片合并：还原 {merged} 组，跳过 {mskip} 组（已存在）。")

    targets = sorted(BASE.rglob("*.gz"))
    if not targets:
        print("未发现任何 .gz 文件，无需解压。")
        return

    done = skip = 0
    for gz in targets:
        out = gz.with_suffix("")  # 去掉 .gz 后缀
        if out.exists() and not args.force:
            skip += 1
            continue
        out.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(gz, "rb") as f_in, open(out, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        done += 1
        print(f"  解压 {gz.relative_to(BASE)} -> {out.relative_to(BASE)}")

    print(f"\n完成：解压 {done} 个，跳过 {skip} 个（已存在）。")
    if skip:
        print("如需强制覆盖，请加 --force。")
    print("\n接下来按顺序运行（详见 docs/FILE_GUIDE.md「复现步骤」）：")
    print("  scripts/13_merge_unified_dump.py       # 合并七年统一库（从逐年 dump 重建）")
    print("  scripts/18_align_rating_scales.py      # 评分跨年语义对齐")
    print("  scripts/19_topic_stats_aligned.py      # 主题级对齐评分")
    print("  scripts/16_normalized_topic_stats.py   # 年内标准化主题统计")
    print("  scripts/30_topic_year_metrics.py       # 主题 × 年份指标")
    print("  scripts/31_topic_trend_figures.py      # 主题趋势图")
    print("  scripts/14_trend_analysis_and_figures.py")
    print("  scripts/28_keywords_analysis.py")
    print("  scripts/15_data_quality_audit.py")
    print("  scripts/17_build_final_report.py       # 生成 HTML 报告")
    print("  （重跑聚类才需要 scripts/12_topic_modeling_2020_2026.py，需 GPU + SPECTER2）")


if __name__ == "__main__":
    main()
