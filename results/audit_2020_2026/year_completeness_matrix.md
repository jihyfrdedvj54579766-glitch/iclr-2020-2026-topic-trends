# ICLR 2020–2026 逐年论文口径完备性核对

> 判定依据：RAW `papers.jsonl` 的 `content.venue` / `content.venueid` / `invitations`（只读，不改数据）

| 年份 | 库内总数 | 录用 | 拒稿/投稿 | 撤回 | 桌拒 | 未知 | 是否含撤回 | 是否含桌拒 | 口径判定 |
|---|---|---|---|---|---|---|---|---|---|
| 2020 | 2213 | 0 | 0 | 0 | 0 | 2213 | ❌ | ❌ | 盲审口径（无 venue 标注） |
| 2021 | 2594 | 859 | 0 | 0 | 0 | 1735 | ❌ | ❌ | 盲审口径（不含撤回/桌拒） |
| 2022 | 2617 | 1094 | 1523 | 0 | 0 | 0 | ❌ | ❌ | 盲审口径（不含撤回/桌拒） |
| 2023 | 3792 | 1573 | 2219 | 0 | 0 | 0 | ❌ | ❌ | 盲审口径（不含撤回/桌拒） |
| 2024 | 7404 | 2260 | 3431 | 1660 | 53 | 0 | ✅ | ✅ | 全量口径（含撤回/桌拒） |
| 2025 | 11672 | 3703 | 4911 | 2988 | 70 | 0 | ✅ | ✅ | 全量口径（含撤回/桌拒） |
| 2026 | 19814 | 5352 | 8376 | 5178 | 908 | 0 | ✅ | ✅ | 全量口径（含撤回/桌拒） |

## 每年 venue 原始取值

### ICLR 2020（n=2213）
| 数量 | venue |
|---|---|
| 2213 | None |

### ICLR 2021（n=2594）
| 数量 | venue |
|---|---|
| 1735 | None |
| 692 | ICLR 2021 Poster |
| 114 | ICLR 2021 Spotlight |
| 53 | ICLR 2021 Oral |

### ICLR 2022（n=2617）
| 数量 | venue |
|---|---|
| 1523 | ICLR 2022 Submitted |
| 864 | ICLR 2022 Poster |
| 175 | ICLR 2022 Spotlight |
| 55 | ICLR 2022 Oral |

### ICLR 2023（n=3792）
| 数量 | venue |
|---|---|
| 2219 | Submitted to ICLR 2023 |
| 1202 | ICLR 2023 poster |
| 281 | ICLR 2023 notable top 25% |
| 90 | ICLR 2023 notable top 5% |

### ICLR 2024（n=7404）
| 数量 | venue |
|---|---|
| 3431 | Submitted to ICLR 2024 |
| 1807 | ICLR 2024 poster |
| 1660 | ICLR 2024 Conference Withdrawn Submission |
| 367 | ICLR 2024 spotlight |
| 86 | ICLR 2024 oral |
| 53 | ICLR 2024 Conference Desk Rejected Submission |

### ICLR 2025（n=11672）
| 数量 | venue |
|---|---|
| 4911 | Submitted to ICLR 2025 |
| 3110 | ICLR 2025 Poster |
| 2988 | ICLR 2025 Conference Withdrawn Submission |
| 380 | ICLR 2025 Spotlight |
| 213 | ICLR 2025 Oral |
| 70 | ICLR 2025 Conference Desk Rejected Submission |

### ICLR 2026（n=19814）
| 数量 | venue |
|---|---|
| 8376 | Submitted to ICLR 2026 |
| 5178 | ICLR 2026 Conference Withdrawn Submission |
| 5128 | ICLR 2026 Poster |
| 908 | ICLR 2026 Conference Desk Rejected Submission |
| 224 | ICLR 2026 Oral |
