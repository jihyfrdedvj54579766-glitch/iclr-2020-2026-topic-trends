# -*- coding: utf-8 -*-
"""
在 Playwright 有头 Chrome 页面上下文内抓取 ICLR 2026 全量投稿 + 回复。

关键技巧：请求投稿列表时带 details=replies，服务端会把每篇论文的完整回复树
一并返回，避免为 2 万篇论文各发一次 /notes?forum= 请求（那样既慢又极易触发
clearance 失效）。

输出：
  data/refresh_2026/iclr_2026/papers.jsonl
  data/refresh_2026/iclr_2026/reviews.jsonl
  data/refresh_2026/refresh_report.json

用法：
  python crawl_with_replies.py --page-size 500
"""
import argparse
import json
import time
from collections import Counter
from pathlib import Path

from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent.parent
OUT_DIR = PROJECT / "data" / "refresh_2026" / "iclr_2026"
PROFILE = HERE / ".pw_profile"
CHALLENGE = ("https://openreview.net/challenge"
             "?redirect=https%3A%2F%2Fapi2.openreview.net%2Fnotes")
API = "https://api2.openreview.net"
INV = "ICLR.cc/2026/Conference/-/Submission"
REPLY_KINDS = ("Official_Review", "Meta_Review", "Decision", "Official_Comment")

JS_FETCH = """async (url) => {
    const r = await fetch(url, {credentials:'include'});
    const t = await r.text();
    return {status: r.status, body: t};
}"""


def wait_challenge_done(page, limit=180):
    deadline = time.time() + limit
    while time.time() < deadline:
        if "/challenge" not in page.url:
            page.wait_for_timeout(1200)
            return True
        page.wait_for_timeout(2000)
    return False


def bfetch(page, url, retries=5):
    for attempt in range(retries):
        res = page.evaluate(JS_FETCH, url)
        if res["status"] == 200:
            return json.loads(res["body"])
        if res["status"] in (403, 401):
            print(f"  [clearance] {res['status']}，重新解 challenge ...", flush=True)
            page.goto(CHALLENGE, wait_until="domcontentloaded", timeout=60000)
            if not wait_challenge_done(page):
                raise RuntimeError("challenge 未能通过")
            continue
        if res["status"] == 429:
            time.sleep(15 * (attempt + 1))
            continue
        raise RuntimeError(f"HTTP {res['status']}: {res['body'][:180]}")
    raise RuntimeError("fetch 重试耗尽")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--page-size", type=int, default=500)
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    papers, all_replies = [], []
    kinds = Counter()

    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            PROFILE, channel="chrome", headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()

        print("[1] 建立 clearance ...", flush=True)
        page.goto(CHALLENGE, wait_until="domcontentloaded", timeout=60000)
        wait_challenge_done(page)
        print("[1] ok ->", page.url[:70], flush=True)

        offset = 0
        print(f"[2] 抓取投稿 + 回复（page_size={args.page_size}, details=replies）...", flush=True)
        while True:
            url = (f"{API}/notes?invitation={INV}&limit={args.page_size}"
                   f"&offset={offset}&details=replies")
            j = bfetch(page, url)
            notes = j.get("notes", [])
            if not notes:
                break
            for n in notes:
                reps = ((n.get("details") or {}).get("replies")) or []
                # 回复从 details 里剥离，另存，避免 papers.jsonl 过大
                n.pop("details", None)
                papers.append(n)
                for r in reps:
                    invs = r.get("invitations") or []
                    kind = next((k for iv in invs for k in REPLY_KINDS
                                 if iv.endswith("/" + k)), None)
                    if not kind:
                        continue
                    r["_kind"] = kind
                    r["_paper_forum"] = n.get("id")
                    r["_year"] = 2026
                    all_replies.append(r)
                    kinds[kind] += 1
            offset += len(notes)
            print(f"    offset={offset:6d} papers={len(papers)} replies={len(all_replies)} "
                  f"({time.time()-t0:.0f}s)", flush=True)
            if len(notes) < args.page_size:
                break
            time.sleep(0.8)

        ctx.close()

    # ---- 写出 ----
    (OUT_DIR / "papers.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in papers), encoding="utf-8")
    (OUT_DIR / "reviews.jsonl").write_text(
        "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in all_replies), encoding="utf-8")

    def cget(n, k):
        c = n.get("content") or {}
        v = c.get(k)
        return v.get("value") if isinstance(v, dict) else v

    venues = Counter(str(cget(x, "venue") or "(none)") for x in papers)
    print("[3] venue 分布：", flush=True)
    for v, cnt in venues.most_common():
        print(f"      {cnt:6d}  {v}", flush=True)
    print("[3] reply kinds:", dict(kinds), flush=True)

    report = {
        "crawled_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "method": "playwright headed Chrome + in-page fetch, details=replies",
        "invitation": INV,
        "n_papers": len(papers),
        "n_replies": len(all_replies),
        "reply_kinds": dict(kinds),
        "venue_distribution": dict(venues),
        "elapsed_sec": round(time.time() - t0, 1),
    }
    rp = PROJECT / "data" / "refresh_2026" / "refresh_report.json"
    rp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[4] 报告 ->", rp, flush=True)


if __name__ == "__main__":
    main()