# -*- coding: utf-8 -*-
"""
11_ingest_openreview_dump.py
============================
把第三方 GitHub 数据集 (qhjqhj00/iclr-openreview-reviews) 解析为与项目
既有口径一致的年表，补齐 2020 / 2024 / 2026（以及校验 2021/2022/2023/2025）。

数据来源：
  data/raw/iclr_openreview_dump/iclr.tar.bz2
  解压后：data/iclr_{year}/papers.jsonl, reviews.jsonl

口径（严格遵守交接文档）：
  - 一篇论文 = 一个 Forum（submission note 的 id/forum）
  - Review 只用于评分与评审分析；Decision 只用于结果分析
  - Unknown Decision 不并入 Reject；缺失评分不填 0
  - 评分尺度跨年不同，单独保留 rating_raw 与 rating_numeric，不做跨年直接比较

输出：results/yearly_unified/dump_{year}_papers.csv
      results/yearly_unified/dump_{year}_reviews.csv
      results/yearly_unified/dump_ingest_report.json
"""

import bz2
import csv
import json
import re
import sys
import tarfile
from pathlib import Path
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RESEARCH_DIR = Path(__file__).resolve().parent.parent
DUMP_DIR = RESEARCH_DIR / "data" / "raw" / "iclr_openreview_dump"
TARBALL = DUMP_DIR / "iclr.tar.bz2"
EXTRACT_DIR = DUMP_DIR / "extracted"
OUT_DIR = RESEARCH_DIR / "results" / "yearly_unified"
OUT_DIR.mkdir(parents=True, exist_ok=True)

RATING_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)")

# 逐年评分字段候选（实测）：
#   2020/2021 -> rating；2022/2023 -> recommendation；2024-2026 -> rating
# 依次尝试，取第一个有非空值的字段。technical_novelty_and_significance 是
# 另一个评分子维度，不能当作 overall rating，故不列入默认候选。
RATING_FIELD_CANDIDATES = ("rating", "recommendation")


def val(x):
    """v2 content 字段是 {"value": ...}；v1 是裸值。统一取值。"""
    if isinstance(x, dict):
        return x.get("value")
    return x


def pick_rating_field(content):
    """返回 (field_name, raw_text)；未找到时 (None, None)。"""
    for f in RATING_FIELD_CANDIDATES:
        if f in content:
            v = val(content.get(f))
            if v not in (None, ""):
                return f, v
    return None, None


def parse_rating(raw):
    if raw is None:
        return None
    s = str(raw)
    m = RATING_RE.match(s)
    if not m:
        return None
    try:
        return float(m.group(1))
    except Exception:
        return None


def classify_decision(text):
    """归一化决定；保留 Unknown，不并入 Reject。"""
    t = (text or "").strip().lower()
    if not t:
        return "Unknown"
    if "withdraw" in t:
        return "Withdraw"
    if "desk reject" in t or "desk_reject" in t:
        return "Desk_Reject"
    if "accept" in t:
        return "Accept"
    if "reject" in t:
        return "Reject"
    return "Unknown"


def ensure_extracted():
    """解压 tarball（若尚未解压），返回 data 根目录。"""
    marker = EXTRACT_DIR / "data"
    if marker.exists() and any(marker.glob("iclr_*")):
        return marker
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)
    print("解压 tarball ...")
    with bz2.open(TARBALL, "rb") as f, tarfile.open(fileobj=f, mode="r:") as tar:
        tar.extractall(EXTRACT_DIR)
    print("解压完成")
    return marker


def load_papers(path):
    """papers.jsonl -> forum_id -> {title, abstract, keywords, authors}"""
    out = {}
    if not path.exists():
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            n = json.loads(line)
            fid = n.get("id") or n.get("forum")
            c = n.get("content") or {}
            out[fid] = {
                "forum_id": fid,
                "title": (val(c.get("title")) or "").strip(),
                "abstract": (val(c.get("abstract")) or "").strip(),
                "keywords": val(c.get("keywords")) or [],
                "authors": val(c.get("authors")) or [],
                "venueid": val(c.get("venueid")) or val(c.get("venue")) or "",
            }
    return out


def resolve_year_dir(data_root, year):
    """优先使用本地重新爬取的年度目录，回退到第三方归档。

    2026 已用 scripts/refresh/crawl_with_replies.py 重新抓取（截止目前最新状态），
    放在 data/refresh_2026/iclr_2026/，优先于 tarball 内的 2026-05-08 快照。
    """
    refreshed = RESEARCH_DIR / "data" / "refresh_2026" / f"iclr_{year}"
    if (refreshed / "papers.jsonl").exists():
        print(f"[{year}] 使用重爬数据源: {refreshed}")
        return refreshed, True
    return data_root / f"iclr_{year}", False


def process_year(data_root, year):
    pdir, is_fresh = resolve_year_dir(data_root, year)
    papers_file = pdir / "papers.jsonl"
    reviews_file = pdir / "reviews.jsonl"
    data_source_tag = ("local-refresh:openreview-api-crawl" if is_fresh
                       else "github:qhjqhj00/iclr-openreview-reviews")
    if not papers_file.exists():
        print(f"[WARN] {year} 缺少 papers.jsonl")
        return [], [], {}

    papers = load_papers(papers_file)

    # 聚合 reviews / decision / withdraw
    agg = defaultdict(lambda: {
        "ratings": [], "rating_raw": [], "confidence": [],
        "decisions": [], "kinds": Counter(), "n_official": 0,
        "rating_fields": Counter(),
        "withdraw": False, "desk_reject": False,
    })

    n_rev = 0
    if reviews_file.exists():
        with open(reviews_file, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                n_rev += 1
                kind = r.get("_kind") or ""
                forum = r.get("_paper_forum") or r.get("forum")
                content = r.get("content") or {}
                a = agg[forum]
                a["kinds"][kind] += 1

                if kind == "Official_Review":
                    a["n_official"] += 1
                    fld, rr = pick_rating_field(content)
                    if rr not in (None, ""):
                        num = parse_rating(rr)
                        if num is not None:
                            a["ratings"].append(num)
                            a["rating_raw"].append(str(rr))
                            a["rating_fields"][fld] += 1
                    conf = val(content.get("confidence"))
                    if conf not in (None, ""):
                        a["confidence"].append(str(conf))

                if kind == "Decision":
                    d = val(content.get("decision"))
                    if d:
                        a["decisions"].append(str(d))

                # withdraw / desk reject 事件
                invs = " ".join(r.get("invitations") or []) + " " + (r.get("invitation") or "")
                if "Withdraw" in invs:
                    a["withdraw"] = True
                if "Desk_Reject" in invs:
                    a["desk_reject"] = True

    rows = []
    for fid, p in papers.items():
        a = agg.get(fid, defaultdict(int))
        dec_text = a["decisions"][0] if a["decisions"] else ""
        cat = classify_decision(dec_text)

        # 最终状态判定：venueid 的语义逐年不同，必须自适应。
        #   2020–2023：venueid 统一为 "ICLR.cc/{year}/Conference"，不区分录用/拒稿，
        #              状态只能靠 Decision 文本判断（撤回/桌拒另由 reply 标记）。
        #   2024–2026：venueid 细分为 Conference / Rejected_Submission /
        #              Withdrawn_Submission / Desk_Rejected_Submission，此时 venueid
        #              是权威来源——撤回与桌拒是论文 note 自身的状态变更，不会产生
        #              reply，靠 invitation 检测会全部漏掉。
        # 因此仅当 venueid 带有细分后缀时才采信，否则退回 Decision 文本判定。
        venueid = str(p.get("venueid") or "")
        suffix = venueid.rsplit("/", 1)[-1] if "/" in venueid else ""
        if suffix == "Withdrawn_Submission":
            cat = "Withdraw"
            a["withdraw"] = True
        elif suffix == "Desk_Rejected_Submission":
            cat = "Desk_Reject"
            a["desk_reject"] = True
        elif suffix == "Rejected_Submission":
            cat = "Reject"
        elif suffix == "Conference" and year >= 2024:
            # 2024+ 无后缀即表示已录用
            cat = "Accept"
        else:
            # 2020–2023 或 venueid 缺失：沿用 Decision 文本 + reply 标记
            if a["withdraw"] and cat == "Unknown":
                cat = "Withdraw"
            if a["desk_reject"] and cat == "Unknown":
                cat = "Desk_Reject"

        ratings = a["ratings"]
        rows.append({
            "year": year,
            "forum_id": fid,
            "title": p["title"],
            "abstract": p["abstract"],
            "keywords": "; ".join(p["keywords"]) if isinstance(p["keywords"], list) else str(p["keywords"]),
            "authors": "; ".join(p["authors"]) if isinstance(p["authors"], list) else str(p["authors"]),
            "venue": f"ICLR {year}",
            "decision": dec_text,
            "decision_category": cat,
            "submission_type": "Withdrawn" if a["withdraw"] else (
                "Desk_Rejected" if a["desk_reject"] else "Normal"),
            "review_count": a["n_official"],
            "review_ratings": str(ratings),
            "avg_rating": round(sum(ratings) / len(ratings), 4) if ratings else "",
            "rating_scale_note": "评分尺度跨年不同，原始值见 rating_raw",
            "has_reviews": a["n_official"] > 0,
            "has_decision": cat in ("Accept", "Reject"),
            "data_source": data_source_tag,
            "data_completeness": "full_submission",
        })

    # 评审明细
    rrows = []
    if reviews_file.exists():
        with open(reviews_file, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                if r.get("_kind") != "Official_Review":
                    continue
                content = r.get("content") or {}
                fld, rr = pick_rating_field(content)
                rrows.append({
                    "year": year,
                    "forum_id": r.get("_paper_forum") or r.get("forum"),
                    "note_id": r.get("id"),
                    "invitation": (r.get("invitations") or [r.get("invitation") or ""])[0],
                    "rating_field": fld or "",
                    "rating_raw": str(rr) if rr is not None else "",
                    "rating_numeric": parse_rating(rr) if rr is not None else "",
                    "confidence": str(val(content.get("confidence")) or ""),
                    "cdate": r.get("cdate", ""),
                })

    fld_dist = Counter()
    for a in agg.values():
        fld_dist.update(a["rating_fields"])
    n_with_rating = sum(1 for r in rrows if r["rating_numeric"] != "")
    stats = {
        "year": year,
        "papers": len(rows),
        "replies_total": n_rev,
        "official_reviews": sum(a["n_official"] for a in agg.values()),
        "reviews_with_numeric_rating": n_with_rating,
        "rating_field_distribution": dict(fld_dist),
        "with_title": sum(1 for r in rows if r["title"]),
        "with_abstract": sum(1 for r in rows if r["abstract"]),
        "with_review": sum(1 for r in rows if r["has_reviews"]),
        "accept": sum(1 for r in rows if r["decision_category"] == "Accept"),
        "reject": sum(1 for r in rows if r["decision_category"] == "Reject"),
        "unknown": sum(1 for r in rows if r["decision_category"] == "Unknown"),
    }
    print(f"[{year}] papers={stats['papers']} reviews={stats['official_reviews']} "
          f"rated={n_with_rating} fields={dict(fld_dist)} "
          f"accept={stats['accept']} reject={stats['reject']} unknown={stats['unknown']}")

    # 写 CSV
    if rows:
        p = OUT_DIR / f"dump_{year}_papers.csv"
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader(); w.writerows(rows)
    if rrows:
        p = OUT_DIR / f"dump_{year}_reviews.csv"
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rrows[0].keys()))
            w.writeheader(); w.writerows(rrows)

    return rows, rrows, stats


def main():
    years = [int(a) for a in sys.argv[1:]] or [2020, 2021, 2022, 2023, 2024, 2025, 2026]
    if not TARBALL.exists():
        print(f"[FAIL] 未找到 {TARBALL}")
        sys.exit(1)
    data_root = ensure_extracted()

    report = []
    for y in years:
        _, _, st = process_year(data_root, y)
        if st:
            report.append(st)

    (OUT_DIR / "dump_ingest_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    tot = sum(r["papers"] for r in report)
    print(f"\n共处理 {tot} 篇论文，报告：{OUT_DIR/'dump_ingest_report.json'}")


if __name__ == "__main__":
    main()
