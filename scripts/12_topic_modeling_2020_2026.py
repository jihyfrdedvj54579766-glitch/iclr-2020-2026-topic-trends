# -*- coding: utf-8 -*-
"""
12_topic_modeling_2020_2026.py
==============================
七年（2020-2026）统一主题建模。

流程：
  1. 读取 results/yearly_unified/papers_unified_2020_2026.csv
  2. 只用 title/abstract 文本（不使用评分与决定，避免标签泄漏）
  3. SPECTER2 (allenai/specter2_base + allenai/specter2 adapter) 向量化
  4. UMAP + HDBSCAN + BERTopic 聚类
  5. 聚类后统计各主题论文数、平均评分、录用率、年度分布

关键口径：
  - 跨年统一建模，得到全局 Topic ID
  - 缺失评分不填 0；未知决定不计入录用率分母
  - Outlier(Topic -1) 单独统计，不当作主题
  - 产出每年独立主题规模与跨年趋势

用法：
  python 12_topic_modeling_2020_2026.py [--min-topic-size 30] [--sample N]
"""

import argparse
import csv
import json
import sys
import time
from pathlib import Path
from collections import Counter, defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

RESEARCH_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = RESEARCH_DIR.parent
# 优先使用更完整的 7 年统一库；缺失时回退到本地资产库
IN_CSV = RESEARCH_DIR / "results" / "yearly_unified" / "papers_unified_dump_2020_2026.csv"
if not IN_CSV.exists():
    IN_CSV = RESEARCH_DIR / "results" / "yearly_unified" / "papers_unified_2020_2026.csv"
OUT_DIR = RESEARCH_DIR / "results" / "topic_model_2020_2026"

# 让 transformers / huggingface_hub 使用项目本地模型缓存（离线可用）
HF_CACHE = PROJECT_ROOT / "models" / "huggingface"
if HF_CACHE.exists():
    import os
    os.environ.setdefault("HF_HOME", str(HF_CACHE))
    os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(HF_CACHE / "hub"))
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-topic-size", type=int, default=30)
    ap.add_argument("--n-neighbors", type=int, default=15)
    ap.add_argument("--n-components", type=int, default=5)
    ap.add_argument("--sample", type=int, default=0, help="仅取前 N 篇做冒烟测试")
    ap.add_argument("--backend", choices=["specter2", "tfidf"], default="specter2")
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("=" * 78)
    print("ICLR 2020-2026 七年统一主题建模")
    print("=" * 78)

    # ---------- 载入 ----------
    rows = []
    with open(IN_CSV, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if not (r.get("title") or "").strip():
                continue
            if not (r.get("abstract") or "").strip():
                continue
            rows.append(r)
    if args.sample:
        rows = rows[: args.sample]
    print(f"参与建模的论文（有标题+摘要）：{len(rows)}")

    docs = [r["title"].strip() + "\n" + r["abstract"].strip() for r in rows]

    # ---------- 向量化 ----------
    t0 = time.time()
    if args.backend == "specter2":
        import numpy as np
        import torch
        from adapters import AutoAdapterModel
        from transformers import AutoTokenizer
        from huggingface_hub import snapshot_download

        base_model_id = "allenai/specter2_base"
        adapter_id = "allenai/specter2"
        batch_size, max_length = 16, 512

        print(f"加载 SPECTER2 base: {base_model_id}")
        tokenizer = AutoTokenizer.from_pretrained(base_model_id)
        model = AutoAdapterModel.from_pretrained(base_model_id)
        print(f"解析 Adapter: {adapter_id}")
        adapter_path = snapshot_download(repo_id=adapter_id)
        model.load_adapter(str(adapter_path), load_as="specter2", set_active=True)
        # 显式激活 adapter（否则 transformers/adapters 可能不启用，退化为 base 模型）
        try:
            model.set_active_adapters("specter2")
        except Exception:
            pass
        active = getattr(model, "active_adapters", None)
        try:
            active = model.active_adapters
        except Exception:
            pass
        print(f"active adapters: {active}")
        if not active or "specter2" not in str(active):
            raise RuntimeError("SPECTER2 adapter 未激活，拒绝以 base 模型继续（会造成向量口径错误）")
        device = "cuda" if torch.cuda.is_available() else "cpu"
        print(f"device: {device}")
        model.to(device)
        model.eval()

        texts = [r["title"].strip() + tokenizer.sep_token + r["abstract"].strip() for r in rows]
        batches = []
        with torch.no_grad():
            for start in range(0, len(texts), batch_size):
                bt = texts[start:start + batch_size]
                tok = tokenizer(bt, padding=True, truncation=True,
                                max_length=max_length, return_tensors="pt",
                                return_token_type_ids=False)
                tok = {k: v.to(device) for k, v in tok.items()}
                out = model(**tok)
                vec = out.last_hidden_state[:, 0, :]
                vec = torch.nn.functional.normalize(vec, p=2, dim=1)
                batches.append(vec.cpu().numpy())
                done = min(start + len(bt), len(texts))
                print(f"  编码 {done}/{len(texts)}", end="\r")
        print()
        embeddings = np.vstack(batches)
    else:
        from sklearn.feature_extraction.text import TfidfVectorizer
        print("使用 TF-IDF 后备向量化（快速、无 GPU 依赖）")
        vec = TfidfVectorizer(max_features=20000, ngram_range=(1, 2), min_df=2,
                              sublinear_tf=True, stop_words="english")
        embeddings = vec.fit_transform(docs).toarray()

    print(f"向量化完成，shape={embeddings.shape}，用时 {time.time()-t0:.0f}s")

    # ---------- 聚类 ----------
    from umap import UMAP
    from hdbscan import HDBSCAN
    from bertopic import BERTopic
    from sklearn.feature_extraction.text import CountVectorizer

    umap_model = UMAP(n_neighbors=args.n_neighbors, n_components=args.n_components,
                      min_dist=0.0, metric="cosine", random_state=42, low_memory=True)
    hdb = HDBSCAN(min_cluster_size=args.min_topic_size, min_samples=1,
                  metric="euclidean", cluster_selection_method="eom")
    vectorizer = CountVectorizer(ngram_range=(1, 2), min_df=1, max_df=0.95,
                                 stop_words="english")
    topic_model = BERTopic(umap_model=umap_model, hdbscan_model=hdb,
                           vectorizer_model=vectorizer, calculate_probabilities=False,
                           verbose=True)
    print("开始 BERTopic 聚类 ...")
    t1 = time.time()
    topics, _ = topic_model.fit_transform(docs, embeddings=embeddings)
    print(f"聚类完成，用时 {time.time()-t1:.0f}s")

    info = topic_model.get_topic_info()
    n_outlier = int((info.loc[info["Topic"] == -1, "Count"].sum()) if -1 in set(info["Topic"]) else 0)
    n_topics = len([x for x in info["Topic"] if x != -1])
    print(f"主题数（不含 outlier）：{n_topics} | Outlier(Topic -1)：{n_outlier}")
    print(f"Outlier 比例：{n_outlier/len(rows):.1%}")

    # ---------- 逐篇结果 + 主题统计 ----------
    for r, tp in zip(rows, topics):
        r["topic"] = int(tp)
    for i, t in enumerate(topics):
        rows[i]["topic"] = int(t)
    with open(OUT_DIR / "papers_with_topics_2020_2026.csv", "w",
              encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    # 主题级统计
    agg = defaultdict(lambda: {"count": 0, "ratings": [], "accept": 0, "reject": 0,
                               "unknown": 0, "withdraw": 0, "desk": 0,
                               "years": Counter()})
    for r in rows:
        t = r["topic"]
        a = agg[t]
        a["count"] += 1
        a["years"][r["year"]] += 1
        if r.get("avg_rating") not in ("", None):
            try:
                a["ratings"].append(float(r["avg_rating"]))
            except ValueError:
                pass
        c = r.get("decision_category")
        if c == "Accept":
            a["accept"] += 1
        elif c == "Reject":
            a["reject"] += 1
        elif c == "Withdraw":
            a["withdraw"] += 1
        elif c == "Desk_Reject":
            a["desk"] += 1
        else:
            a["unknown"] += 1

    topic_names = {}
    for _, row in info.iterrows():
        topic_names[int(row["Topic"])] = row.get("Name", "")

    stats = []
    for t, a in sorted(agg.items()):
        known = a["accept"] + a["reject"]
        stats.append({
            "topic": t,
            "topic_name": topic_names.get(t, "Outlier" if t == -1 else ""),
            "paper_count": a["count"],
            "share": round(a["count"] / len(rows), 5),
            "avg_rating": round(sum(a["ratings"]) / len(a["ratings"]), 4) if a["ratings"] else "",
            "rating_n": len(a["ratings"]),
            "accept": a["accept"],
            "reject": a["reject"],
            "unknown_decision": a["unknown"],
            "withdraw": a["withdraw"],
            "desk_reject": a["desk"],
            "acceptance_rate_known_only": round(a["accept"] / known, 4) if known else "",
            "acceptance_denominator": known,
            "year_distribution": json.dumps(dict(a["years"]), ensure_ascii=False),
        })
    with open(OUT_DIR / "topic_statistics_2020_2026.csv", "w",
              encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(stats[0].keys()))
        w.writeheader(); w.writerows(stats)

    # 汇总
    summary = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "backend": args.backend,
        "papers_modeled": len(rows),
        "n_topics": n_topics,
        "n_outlier": n_outlier,
        "outlier_rate": round(n_outlier / len(rows), 4),
        "min_topic_size": args.min_topic_size,
        "n_neighbors": args.n_neighbors,
        "n_components": args.n_components,
        "papers_assigned": len(rows) - n_outlier,
        "assignment_sum_check": sum(s["paper_count"] for s in stats),
        "notes": [
            "聚类仅使用标题+摘要文本，未使用评分与决定，避免标签泄漏。",
            "跨年统一建模得到全局 Topic ID，可比较年度分布。",
            "Outlier 为 Topic -1，不当作主题。",
            "缺失评分未填 0；Unknown Decision 不计入录用率分母。",
        ],
    }
    (OUT_DIR / "modeling_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n" + "=" * 78)
    print("完成")
    print(f"逐篇主题: {OUT_DIR/'papers_with_topics_2020_2026.csv'}")
    print(f"主题统计: {OUT_DIR/'topic_statistics_2020_2026.csv'}")
    print(f"汇总    : {OUT_DIR/'modeling_summary.json'}")
    print("=" * 78)
    print(f"主题数={n_topics}  outlier={n_outlier}  已分配={len(rows)-n_outlier}")
    # 一致性校验：逐篇计数 vs 主题统计计数
    print(f"计数校验：逐篇分配 {len(rows)-n_outlier} == 主题统计和 "
          f"{sum(s['paper_count'] for s in stats if s['topic']!=-1)}")


if __name__ == "__main__":
    main()
