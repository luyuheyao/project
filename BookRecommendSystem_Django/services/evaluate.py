# -*- coding: utf-8 -*-
"""
离线评估实验
============
课程报告里需要用数据说话，这里实现标准的留出法（Hold-Out）评估 + 权重网格搜索。

评估流程：
1. 把每个用户"打高分（>=4 星）"的记录按 hold_ratio 随机抽出来当测试集，
   其余全部记录当训练集（训练阶段完全看不到测试集）；
2. 用训练集分别跑 5 种策略：热门榜 / 内容推荐 / ItemCF / UserCF / 混合推荐；
3. 看每种策略的 Top-N 里命中了多少测试集里的书。

指标：
    Precision@N = 命中数 / N
    Recall@N    = 命中数 / |测试集|
    F1          = 2PR / (P + R)
    HitRate     = 至少命中 1 本的用户占比
    Diversity   = 推荐列表里不同分类数 / N（衡量是否陷入信息茧房）

另外提供 optimize_weights()：在留出集上网格搜索混合权重，
避免"权重靠拍脑袋"，也是报告里超参数调优那一节的实验数据。
"""
import os
import random
import sys
from collections import defaultdict

# 允许直接 python services/evaluate.py 运行（把项目根目录加入模块搜索路径）
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bookmate_project.settings")
import django                                              # noqa: E402
django.setup()

import config                                              # noqa: E402
from repo import db                                     # noqa: E402
from services import rec_content                            # noqa: E402
from services.rec_cf import CFModel                         # noqa: E402

ALGOS = ["popularity", "content", "itemcf", "usercf", "hybrid"]
ALGO_LABELS = {
    "popularity": "热门榜（基线）",
    "content": "基于内容 TF-IDF",
    "itemcf": "基于物品协同过滤",
    "usercf": "基于用户协同过滤",
    "hybrid": "混合推荐（本系统）",
}
BAYES_M, BAYES_C = 7.0, 4.0


# ----------------------------------------------------------------------
# 小工具
# ----------------------------------------------------------------------
def _minmax(mapping):
    if not mapping:
        return {}
    lo, hi = min(mapping.values()), max(mapping.values())
    span = (hi - lo) or 1.0
    return {k: (v - lo) / span for k, v in mapping.items()}


def _popularity_from(rows, exclude):
    stat = defaultdict(lambda: [0, 0.0])
    for _u, b, s in rows:
        if b in exclude:
            continue
        stat[b][0] += 1
        stat[b][1] += s
    values = {b: (n * (t / n) + BAYES_M * BAYES_C) / (n + BAYES_M) for b, (n, t) in stat.items()}
    for row in db.query("SELECT id FROM books"):          # 训练集没出现过的书也要能进候选
        values.setdefault(row["id"], BAYES_C * 0.9)
    return _minmax({k: v for k, v in values.items() if k not in exclude})


def _top_n(scored, n):
    return [b for b, _ in sorted(scored.items(), key=lambda kv: -kv[1])[:n]]


# ----------------------------------------------------------------------
# 第一步：切分数据 + 算好每个用户在四种信号下的候选得分（只算一次，多个实验复用）
# ----------------------------------------------------------------------
def collect(seed=42, hold_ratio=0.3, min_user_ratings=6, like_threshold=4, pool=120):
    rows = [(r["user_id"], r["book_id"], float(r["score"]))
            for r in db.query("SELECT user_id, book_id, score FROM ratings")]
    if not rows:
        return None, "还没有评分数据，请先运行 scripts/init_db.py"

    by_user = defaultdict(list)
    for r in rows:
        by_user[r[0]].append(r)

    rng = random.Random(seed)
    train_rows, test_sets = [], {}
    for uid, rs in by_user.items():
        liked = [r for r in rs if r[2] >= like_threshold]
        if len(rs) < min_user_ratings or len(liked) < 2:
            train_rows.extend(rs)
            continue
        k = max(1, int(round(len(liked) * hold_ratio)))
        test_ids = {t[1] for t in rng.sample(liked, k)}
        test_sets[uid] = test_ids
        train_rows.extend([r for r in rs if r[1] not in test_ids])

    if not test_sets:
        return None, "满足条件的用户太少（每人至少需要 %d 条评分）" % min_user_ratings

    rec_content.index.build()
    cf = CFModel()
    cf.build(train_rows)

    train_by_user = defaultdict(dict)
    for u, b, s in train_rows:
        train_by_user[u][b] = s

    categories = {b["id"]: b["category"] for b in db.query("SELECT id, category FROM books")}
    per_user = {}
    for uid, test_ids in test_sets.items():
        exclude = set(train_by_user[uid].keys())
        prof_rows = [{"book_id": b, "score": s} for b, s in train_by_user[uid].items()]
        per_user[uid] = {
            "test_ids": test_ids,
            "signals": {
                "popularity": _popularity_from(train_rows, exclude),
                "content": {b: s for b, s, _ in rec_content.index.recommend(uid, pool, exclude, prof_rows)},
                "itemcf": {b: s for b, s, _ in cf.recommend_itemcf(uid, pool, exclude, rows=train_rows)},
                "usercf": {b: s for b, s, _ in cf.recommend_usercf(uid, pool, exclude, rows=train_rows)},
            },
        }

    meta = {
        "seed": seed, "hold_ratio": hold_ratio, "min_user_ratings": min_user_ratings,
        "like_threshold": like_threshold, "users_evaluated": len(test_sets),
        "train_ratings": len(train_rows), "total_ratings": len(rows),
        "test_items": sum(len(v) for v in test_sets.values()),
        "categories": categories,
    }
    return {"meta": meta, "per_user": per_user}, None


# ----------------------------------------------------------------------
# 第二步：给定权重，算出各策略指标
# ----------------------------------------------------------------------
def _metrics(per_user, top_n, weights):
    wc, wi, wp = weights
    stats = {a: {"hits": 0, "precision": 0.0, "recall": 0.0, "diversity": 0.0,
                 "hit_users": 0} for a in ALGOS}
    per_user_detail = []

    for uid, pack in sorted(per_user.items()):
        sig = pack["signals"]
        test_ids = pack["test_ids"]
        hybrid = {}
        for b in set(sig["content"]) | set(sig["itemcf"]) | set(sig["popularity"]):
            hybrid[b] = wc * sig["content"].get(b, 0.0) + wi * sig["itemcf"].get(b, 0.0) + wp * sig["popularity"].get(b, 0.0)

        candidates = dict(sig)
        candidates["hybrid"] = hybrid

        row = {"user_id": uid, "test_size": len(test_ids), "algos": {}}
        for algo, scored in candidates.items():
            rec_ids = _top_n(scored, top_n)
            hits = len(set(rec_ids) & test_ids)
            precision = hits / float(top_n)
            recall = hits / float(len(test_ids))
            f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
            n_cat = len({META_CATEGORIES.get(b, "?") for b in rec_ids}) if rec_ids else 0
            stats[algo]["hits"] += hits
            stats[algo]["precision"] += precision
            stats[algo]["recall"] += recall
            stats[algo]["diversity"] += (n_cat / float(len(rec_ids))) if rec_ids else 0.0
            if hits:
                stats[algo]["hit_users"] += 1
            row["algos"][algo] = {"hits": hits, "precision": round(precision, 4),
                                  "recall": round(recall, 4), "f1": round(f1, 4)}
        per_user_detail.append(row)

    n_users = len(per_user) or 1
    metrics = {}
    for algo in ALGOS:
        s = stats[algo]
        p, r = s["precision"] / n_users, s["recall"] / n_users
        metrics[algo] = {
            "label": ALGO_LABELS[algo],
            "precision": round(p, 4),
            "recall": round(r, 4),
            "f1": round((2 * p * r / (p + r)) if (p + r) else 0.0, 4),
            "hit_rate": round(s["hit_users"] / float(n_users), 4),
            "diversity": round(s["diversity"] / n_users, 4),
            "total_hits": s["hits"],
        }
    return metrics, per_user_detail


META_CATEGORIES = {}


def run(top_n=10, hold_ratio=0.3, seed=42, min_user_ratings=6, like_threshold=4):
    """完整评估：五种策略的指标对比。"""
    data, err = collect(seed=seed, hold_ratio=hold_ratio,
                        min_user_ratings=min_user_ratings, like_threshold=like_threshold)
    if err:
        return {"ok": False, "message": err}

    global META_CATEGORIES
    META_CATEGORIES = data["meta"]["categories"]

    w = config.REC
    weights = (w["w_content"], w["w_itemcf"], w["w_pop"])
    metrics, detail = _metrics(data["per_user"], top_n, weights)
    best = max(metrics.items(), key=lambda kv: kv[1]["f1"])[0]

    return {
        "ok": True,
        "config": {"top_n": top_n, "hold_ratio": hold_ratio, "seed": seed,
                   "min_user_ratings": min_user_ratings, "like_threshold": like_threshold,
                   "weights": {"content": weights[0], "itemcf": weights[1], "pop": weights[2]}},
        "dataset": {k: data["meta"][k] for k in
                    ("users_evaluated", "train_ratings", "total_ratings", "test_items")},
        "metrics": metrics,
        "best_algo": best,
        "per_user": detail[:20],
    }


# ----------------------------------------------------------------------
def optimize_weights(top_n=10, seed=42, hold_ratio=0.3, min_user_ratings=6, like_threshold=4):
    """
    网格搜索混合权重：在留出集上比较不同 (w_content, w_itemcf, w_pop) 组合的 F1。
    返回排序后的结果，第一名即推荐使用的权重。
    """
    data, err = collect(seed=seed, hold_ratio=hold_ratio,
                        min_user_ratings=min_user_ratings, like_threshold=like_threshold)
    if err:
        return {"ok": False, "message": err}

    global META_CATEGORIES
    META_CATEGORIES = data["meta"]["categories"]

    grid = []
    for wc in [round(x * 0.1, 2) for x in range(2, 11)]:          # 0.2 ~ 1.0
        for wi in [round(x * 0.1, 2) for x in range(0, 8)]:       # 0.0 ~ 0.7
            wp = round(1.0 - wc - wi, 2)
            if wp < -1e-9 or wp > 0.7 + 1e-9:
                continue
            grid.append((wc, wi, max(0.0, wp)))

    results = []
    for weights in grid:
        metrics, _ = _metrics(data["per_user"], top_n, weights)
        h = metrics["hybrid"]
        results.append({
            "weights": {"content": weights[0], "itemcf": weights[1], "pop": weights[2]},
            "f1": h["f1"], "precision": h["precision"], "recall": h["recall"],
            "hit_rate": h["hit_rate"], "diversity": h["diversity"],
        })

    results.sort(key=lambda x: (-x["f1"], -x["diversity"]))
    baseline = max(r for r in results if r["weights"]["content"] == 1.0)
    return {
        "ok": True,
        "grid_size": len(results),
        "best": results[0],
        "top10": results[:10],
        "worst": results[-1],
        "pure_content": baseline,
        "dataset": {k: data["meta"][k] for k in
                    ("users_evaluated", "train_ratings", "total_ratings", "test_items")},
        "config": {"top_n": top_n, "seed": seed, "hold_ratio": hold_ratio},
    }


if __name__ == "__main__":
    import json
    print("=== 五策略对比 ===")
    print(json.dumps(run(), ensure_ascii=False, indent=2))
    print("\n=== 权重网格搜索 ===")
    r = optimize_weights()
    if r.get("ok"):
        print("搜索了 %d 组权重，最优：%s -> F1=%.4f 多样性=%.4f"
              % (r["grid_size"], r["best"]["weights"], r["best"]["f1"], r["best"]["diversity"]))
        print("纯内容基线 F1=%.4f 多样性=%.4f" % (r["pure_content"]["f1"], r["pure_content"]["diversity"]))
        for x in r["top10"]:
            print("   %s  F1=%.4f  P=%.4f  R=%.4f  Div=%.4f"
                  % (x["weights"], x["f1"], x["precision"], x["recall"], x["diversity"]))
    else:
        print(r)
