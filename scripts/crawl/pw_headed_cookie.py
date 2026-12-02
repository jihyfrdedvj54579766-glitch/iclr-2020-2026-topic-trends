# -*- coding: utf-8 -*-
"""
有头 Chrome 过 Turnstile -> 导出 cookie 到 or_cookies.json。
Turnstile 会识别无头浏览器，所以必须有头。只依赖 playwright，不依赖 requests。
"""
import json
import os
import time

from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
PROFILE_DIR = os.path.join(HERE, ".pw_profile_h")
OUT = os.path.join(HERE, "or_cookies.json")
CHALLENGE = "https://openreview.net/challenge?redirect=https%3A%2F%2Fapi2.openreview.net%2Fnotes"
NOTES = ("https://api2.openreview.net/notes"
         "?invitation=ICLR.cc/2026/Conference/-/Submission&limit=2")


def main():
    os.makedirs(PROFILE_DIR, exist_ok=True)
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(
            PROFILE_DIR, channel="chrome", headless=False,
            viewport={"width": 1280, "height": 900},
            args=["--disable-blink-features=AutomationControlled"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        print("[1] 打开 challenge 页 ...", flush=True)
        page.goto(CHALLENGE, wait_until="domcontentloaded", timeout=60000)

        deadline = time.time() + 150
        jumped = False
        while time.time() < deadline:
            if "/challenge" not in page.url:
                jumped = True
                print("[2] 已跳转 ->", page.url[:100], flush=True)
                break
            try:
                st = (page.inner_text("#status") or "").strip()
            except Exception:
                st = ""
            print(f"    ...{st[:50]!r}", flush=True)
            page.wait_for_timeout(3000)
        if not jumped:
            print("[2] 未跳出 challenge", flush=True)

        # 在浏览器上下文里测 /notes（带同源 cookie）
        probe = page.evaluate("""async (u) => {
            const r = await fetch(u, {credentials:'include'});
            const t = await r.text();
            return {status:r.status, body:t.slice(0,200)};
        }""", NOTES)
        print("[3] 浏览器内 /notes ->", json.dumps(probe, ensure_ascii=False)[:350], flush=True)

        cookies = ctx.cookies()
        ctx.close()

    print(f"[4] cookie 总数 {len(cookies)}", flush=True)
    for c in cookies:
        print(f"    {c.get('domain',''):34s} {c['name']:26s} len={len(c.get('value',''))}", flush=True)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"saved_at": time.strftime("%Y-%m-%d %H:%M:%S"), "cookies": cookies},
                  f, ensure_ascii=False, indent=2)
    print("[5] saved ->", OUT, flush=True)


if __name__ == "__main__":
    main()