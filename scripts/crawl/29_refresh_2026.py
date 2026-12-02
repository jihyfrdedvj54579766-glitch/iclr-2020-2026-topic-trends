# -*- coding: utf-8 -*-
"""
29_refresh_2026.py
==================
非破坏性地尝试刷新 ICLR 2026 数据（原 dump 快照日期为 2026-05-08）。

设计原则（严格遵守用户要求）：
  * 绝不覆盖已有数据 —— 所有新数据写入独立目录：
        data/refresh_2026/iclr_2026/papers.jsonl
        data/refresh_2026/iclr_2026/reviews.jsonl
  * 先做一次极小连通性探测，失败即明确报错，不批量瞎跑。
  * 支持两种模式：
        (A) 匿名模式（--anon）：与 qhjqhj00/fetch_iclr.py 完全一致，
            baseurl=https://api2.openreview.net，invitation=.../-/Submission
        (B) 登录模式（--login）：用 openreview-py 凭据登录后拉取
            凭据来源：环境变量 OPENREVIEW_USERNAME / OPENREVIEW_PASSWORD

用法：
    python 29_refresh_2026.py --anon
    OPENREVIEW_USERNAME=xx OPENREVIEW_PASSWORD=yy python 29_refresh_2026.py --login
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import openreview

BASE = Path(__file__).resolve().parents[2]
OUT_DIR = BASE / "data" / "refresh_2026" / "iclr_2026"
YEAR = 2026
V2_BASE = "https://api2.openreview.net"
SUBMISSION_INV = f"ICLR.cc/{YEAR}/Conference/-/Submission"
REPLY_KINDS = ("Official_Review", "Meta_Review", "Decision", "Official_Comment")


def note_to_dict(note):
    if hasattr(note, "to_json"):
        return note.to_json()
    return {k: getattr(note, k) for k in vars(note) if not k.startswith("_")}


def reply_kind(invitation):
    for k in REPLY_KINDS:
        if (invitation or "").endswith("/" + k):
            return k
    return None


def probe_connectivity(client):
    """极小请求：只取 1 条，判断是否被挑战拦截。"""
    try:
        notes = client.get_notes(invitation=SUBMISSION_INV, limit=1)
        return True, f"OK，返回 {len(notes)} 条"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:220]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--anon", action="store_true", help="匿名模式（同 qhjqhj00）")
    ap.add_argument("--login", action="store_true", help="登录模式（需环境变量凭据）")
    ap.add_argument("--max", type=int, default=0, help="最多拉取条数，0=全部")
    args = ap.parse_args()

    if args.login:
        u = os.environ.get("OPENREVIEW_USERNAME")
        p = os.environ.get("OPENREVIEW_PASSWORD")
        if not u or not p:
            print("[FAIL] 登录模式需要环境变量 OPENREVIEW_USERNAME / OPENREVIEW_PASSWORD。")
            sys.exit(2)
        print(f"[INFO] 登录模式，用户 {u[:3]}***")
        client = openreview.api.OpenReviewClient(baseurl=V2_BASE, username=u, password=p)
    else:
        print("[INFO] 匿名模式（与 qhjqhj00/fetch_iclr.py 一致）")
        client = openreview.api.OpenReviewClient(baseurl=V2_BASE)

    print(f"[PROBE] 连通性探测：{SUBMISSION_INV} ...")
    ok, msg = probe_connectivity(client)
    print(f"[PROBE] {'✅' if ok else '❌'} {msg}")

    if not ok:
        print("\n[ABORT] 连通性探测失败，未写入任何文件。")
        print("可能原因：OpenReview 人机挑战（ChallengeRequiredError, HTTP 403）")
        print("  1) 匿名请求 /notes 类端点被官方反爬挑战拦截；")
        print("  2) 需要浏览器通过 https://openreview.net/challenge 解挑战；")
        print("  3) 或改用登录凭据（--login）。")
        sys.exit(1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    papers_path = OUT_DIR / "papers.jsonl"
    reviews_path = OUT_DIR / "reviews.jsonl"
    print(f"[FETCH] get_all_notes(details='replies') ...")
    t0 = time.time()
    notes = client.get_all_notes(invitation=SUBMISSION_INV, details="replies")
    print(f"[FETCH] 取回 {len(notes)} 篇，用时 {time.time()-t0:.1f}s")
    if args.max:
        notes = notes[:args.max]

    n_rev = 0
    kinds = {}
    with papers_path.open("w", encoding="utf-8") as fp_p, reviews_path.open("w", encoding="utf-8") as fp_r:
        for note in notes:
            fp_p.write(json.dumps(note_to_dict(note), ensure_ascii=False) + "\n")
            replies = ((getattr(note, "details", None) or {}).get("replies")) or []
            for rep in replies:
                invs = rep.get("invitations") or []
                kind = next((reply_kind(i) for i in invs if reply_kind(i)), None)
                if not kind:
                    continue
                rep_out = dict(rep)
                rep_out["_year"] = YEAR
                rep_out["_kind"] = kind
                rep_out["_paper_forum"] = note.id
                fp_r.write(json.dumps(rep_out, ensure_ascii=False) + "\n")
                n_rev += 1
                kinds[kind] = kinds.get(kind, 0) + 1
    print(f"\n[OK] 已写入（未覆盖任何旧数据）：")
    print(f"     {papers_path}  ({len(notes)} 篇)")
    print(f"     {reviews_path}  ({n_rev} 条回复)  明细={kinds}")


if __name__ == "__main__":
    main()
