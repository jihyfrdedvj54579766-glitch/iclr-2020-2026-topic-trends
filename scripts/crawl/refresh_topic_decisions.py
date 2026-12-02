# -*- coding: utf-8 -*-
"""
refresh_topic_decisions.py
==========================
用最新统一库（papers_unified_dump_2020_2026.csv）覆盖
papers_with_topics_2020_2026.csv 里的 decision 相关字段。

为什么需要：
  主题建模脚本（12）在产出 papers_with_topics 时会把当时的 decision_category
  一并写入。若之后修正了状态判定口径（例如改用 venueid 权威判定撤回/桌拒），
  这些分类会变成陈旧值，导致下游 trend_summary / 报告表格仍显示旧数字。
  重新跑 BERTopic 代价高（约 14 分钟），而主题分配本身没变，
  因此只刷新分类字段即可，主题归属保持原样。

用法：
  python refresh_topic_decisions.py
"""
import csv
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
TM = BASE / "results" / "topic_model_2020_2026"
UNIFIED = BASE / "results" / "yearly_unified" / "papers_unified_dump_2020_2026.csv"
TARGET = TM / "papers_with_topics_2020_2026.csv"

FIELDS = ("decision", "decision_category", "submission_type",
          "has_decision", "data_source")


def main():
    if not UNIFIED.exists():
        sys.exit(f"[FAIL] 缺少统一库 {UNIFIED}")
    if not TARGET.exists():
        sys.exit(f"[FAIL] 缺少 {TARGET}")

    # 统一库： (year, forum_id) -> 分类字段
    truth = {}
    with open(UNIFIED, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            truth[(str(r["year"]), r["forum_id"])] = r
    print(f"统一库 {len(truth)} 篇")

    rows = []
    changed = missing = 0
    with open(TARGET, encoding="utf-8-sig", newline="") as f:
        rd = csv.DictReader(f)
        fieldnames = rd.fieldnames
        for r in rd:
            key = (str(r["year"]), r["forum_id"])
            t = truth.get(key)
            if not t:
                missing += 1
                rows.append(r)
                continue
            for fld in FIELDS:
                if fld in t and r.get(fld) != t[fld]:
                    if fld == "decision_category" and r.get(fld) != t[fld]:
                        changed += 1
                    r[fld] = t[fld]
            rows.append(r)

    with open(TARGET, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    print(f"刷新完成：{len(rows)} 行，分类变更 {changed} 处，未匹配 {missing} 篇")

    # 校验年度分布
    from collections import Counter
    for y in ("2020", "2021", "2022", "2023", "2024", "2025", "2026"):
        c = Counter(r["decision_category"] for r in rows if r["year"] == y)
        kn = c["Accept"] + c["Reject"]
        rate = f"{c['Accept']/kn*100:.2f}%" if kn else "-"
        print(f"  {y}: Accept={c['Accept']:>5} Reject={c['Reject']:>5} "
              f"Withdraw={c['Withdraw']:>5} Desk={c['Desk_Reject']:>4} rate={rate}")


if __name__ == "__main__":
    main()