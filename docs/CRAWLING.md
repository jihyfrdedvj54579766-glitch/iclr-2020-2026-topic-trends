# 2026 数据爬取指南

> 适用范围：只需要重新抓取 **ICLR 2026** 的最新数据。
> 2020–2025 直接用第三方归档即可，见主 README 的「数据获取」一节。

---

## 一、为什么不能直接调 API

OpenReview 官方 API 的 `/notes` 类端点启用了 **Cloudflare Turnstile 人机验证**。
直接请求会返回：

```json
{"name": "ChallengeRequiredError",
 "message": "Challenge verification required",
 "status": 403}
```

受影响的范围比想象中广：

- `https://api2.openreview.net/notes`
- `https://api.openreview.net/notes`
- **官方 SDK `openreview-py` 同样被拦**（它底层也是打这些端点）

也就是说，"用官方 SDK 就没事"是行不通的。必须先在真实浏览器里通过一次验证，
拿到 `openreview.clearanceToken`，后续请求才被放行。

---

## 二、两套方案怎么选

| | 方案 A：匿名 + 浏览器 | 方案 B：账号登录 |
|---|---|---|
| 脚本 | `crawl_with_replies.py` | `29_refresh_2026.py --login` |
| 需要账号 | **不需要** | 需要 OpenReview 账号 |
| 能否绕过 Turnstile | 需要手动过验证 | 仍然可能遇到挑战 |
| 稳定性 | 高（本项实测成功抓全量） | 取决于网络与账号状态 |
| 推荐场景 | **默认首选** | 方案 A 失败时备选 |

**结论：优先用方案 A。** 本项目 2026 的 19,814 篇投稿就是这么抓到的。
方案 B 需要把密码写进环境变量，凭据管理成本更高，且官方并未因此豁免人机验证。

> 方案 A 的思路（也是第三方 `qhjqhj00/fetch_iclr.py` 的思路）：
> **不绕过验证，而是在浏览器里"正常地"访问**——让真实 Chrome 完成 Turnstile，
> 然后直接在页面上下文里发 `fetch`，浏览器会自动带上同源 cookie。

---

## 三、方案 A：匿名 + 有头浏览器（推荐）

### 3.1 安装依赖

```bash
pip install playwright
playwright install chrome
```

`playwright install chrome` 会安装真实 Chrome（不是 Chromium）。
**这一步不能省**——Turnstile 会识别无头浏览器和自动化特征，
用 `channel="chrome"` + `headless=False` 是本方案能成功的关键。

### 3.2 运行

```bash
python scripts/crawl/crawl_with_replies.py --page-size 500
```

脚本会弹出 Chrome 窗口并自动打开验证页。

**需要人工介入的时刻**：如果页面出现 Turnstile 勾选框或"请完成验证"提示，
**手动点一下**。通常几秒内会自动跳转，无需操作。

跳转成功后脚本会开始滚动抓取，输出形如：

```
[1] 建立 clearance ...
[1] ok -> https://api2.openreview.net/notes
[2] 抓取投稿 + 回复（page_size=500, details=replies）...
    offset=   500 papers=500 replies=7210 (8s)
    offset=  1000 papers=1000 replies=14233 (14s)
    ...
    offset= 19814 papers=19814 replies=284355 (282s)
[3] venue 分布：
      8345  Submitted
      5210  Withdrawn
      5127  Poster
       908  Desk Rejected
       224  Oral
[4] 报告 -> data/refresh_2026/refresh_report.json
```

### 3.3 核心技术点：`details=replies`

这是本方案能跑完的关键。

朴素做法是：先取投稿列表，再对每篇论文请求一次回复。
2 万篇就是 2 万次请求，既慢又极容易触发 clearance 失效。

正确做法是请求投稿列表时带上 `details=replies`，
服务端会把每篇论文的**完整回复树**一次性返回：

```python
url = (f"{API}/notes?invitation={INV}&limit={page_size}"
       f"&offset={offset}&details=replies")
```

请求数从 2 万次降到约 40 次。

### 3.4 403 自动恢复

`clearanceToken` 会失效。脚本内置了自动重解：

```python
if res["status"] in (403, 401):
    page.goto(CHALLENGE, wait_until="domcontentloaded")
    wait_challenge_done(page)
    continue
```

对 429（限流）则退避重试。

### 3.5 输出

```
data/refresh_2026/iclr_2026/papers.jsonl     19,814 行，每行一篇论文
data/refresh_2026/iclr_2026/reviews.jsonl    284,355 行，每行一条回复
data/refresh_2026/refresh_report.json        本次抓取的统计报告
```

`papers.jsonl` 里的 `details` 字段（回复树）会被剥离另存，避免主文件过大。

### 3.6 实测性能

- 全量 19,814 篇 + 284,355 条回复
- 耗时 **281.8 秒**（约 4.7 分钟）

---

## 四、方案 B：账号登录（备选）

### 4.1 运行

```bash
export OPENREVIEW_USERNAME="your@email.com"
export OPENREVIEW_PASSWORD="your_password"

python scripts/crawl/29_refresh_2026.py --login
```

匿名模式（不需要账号）：

```bash
python scripts/crawl/29_refresh_2026.py --anon
```

### 4.2 特点

- 底层用官方 `openreview-py`，代码更简洁
- **会先做连通性探测**：只请求 1 条，失败立即退出，不会盲目批量抓
- 匿名模式在多数网络环境下仍会遇到 403 挑战

### 4.3 安全提醒

- **凭据只从环境变量读取，绝不写进代码或配置文件**
- 不要把 `.env`、`or_cookies.json` 提交到 Git（`.gitignore` 已排除）
- 本仓库**不包含**任何真实账号信息

---

## 五、数据接入分析流程

抓完放到 `data/refresh_2026/iclr_2026/` 后，**不需要改任何路径**：

`scripts/11_ingest_openreview_dump.py` 会优先检查这个目录：

```python
def resolve_year_dir(data_root, year):
    refreshed = RESEARCH_DIR / "data" / "refresh_2026" / f"iclr_{year}"
    if (refreshed / "papers.jsonl").exists():
        print(f"[{year}] 使用重爬数据源: {refreshed}")
        return refreshed, True
    return data_root / f"iclr_{year}", False
```

存在即用重爬数据，不存在则回落到第三方归档。这样重抓不会破坏已有流程。

---

## 六、常见问题

**Q：窗口弹出来了，但一直卡在验证页**

Turnstile 可能需要手动点一下勾选框。如果反复失败，尝试：
- 确认用的是 `channel="chrome"` 而非默认 Chromium
- 确认 `headless=False`
- 换个网络（部分机房 IP 会被判定为高风险）

**Q：报 `challenge 未能通过`**

脚本等待上限 180 秒。手动完成验证后重跑即可。首次跑建议盯着窗口。

**Q：抓到一半报 403**

脚本会自动重解 challenge。若连续失败，可能是 IP 被临时限流，
等 10–30 分钟再跑。已抓到的数据在内存里，中断会丢失，建议用较小的 `--page-size` 分段验证。

**Q：`playwright install chrome` 很慢**

可以用国内镜像：

```bash
export PLAYWRIGHT_DOWNLOAD_HOST=https://npmmirror.com/mirrors/playwright
playwright install chrome
```

---

## 七、为什么抓完总量还是 19,814

这是被问到最多的问题。**不是没抓到新数据，而是论文数量本来就不会变。**

ICLR 2026 投稿窗口是 `2025-09-01 ~ 2025-09-20`，早已关闭。
重新抓取和旧快照的**论文集合完全相同**（同一批 forum_id），
变的是**状态字段**：

| venue 状态 | 旧快照（2026-05-08） | 重新抓取（2026-12-01） |
|---|---|---|
| Submitted | 8,376 | **8,345** |
| Withdrawn | 5,178 | **5,210** |
| Poster | 5,128 | **5,127** |

最新 `mdate` 从 `2026-05-08` 变为 `2026-11-18`，
说明确实抓到了更新的评审与决定数据——只是这些更新体现为**状态迁移**，而非新增论文。

**这也是为什么必须重抓**：旧快照停在 2026 年 5 月，
大量论文的决定、撤回状态都还没发生，用它算录取率会严重失真。

---

## 八、第三方代码出处声明

- 匿名抓取思路参考：**[qhjqhj00/iclr-openreview-reviews](https://github.com/qhjqhj00/iclr-openreview-reviews)** 的 `fetch_iclr.py`
- 该仓库为**第三方开源项目（MIT License）**，本项目未收录其源码
- 本项目在其思路基础上改进了三点：
  1. 用 `details=replies` 把请求数从 2 万降到约 40
  2. 增加 403 自动重解 challenge
  3. 增加 429 退避重试
- 2020–2025 的历史数据直接使用该仓库提供的 `iclr.tar.bz2` 归档