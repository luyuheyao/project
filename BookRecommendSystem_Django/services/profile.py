# -*- coding: utf-8 -*-
"""
用户画像
--------
把用户的评分、书架行为汇总成可视化数据：标签云、分类占比、评分分布、
阅读广度、相似读者……前端"我的画像"页面直接消费这里返回的 JSON。
"""
import time
from collections import Counter

from repo import db


def build(user_id):
    user = db.query_one("""SELECT id, username, nickname, avatar_color, taste_tags, created_at
                           FROM users WHERE id = ?""", (user_id,))
    if not user:
        return None

    ratings = db.query("""SELECT r.book_id, r.score, r.created_at, r.comment,
                                 b.title, b.author, b.category, b.tags
                          FROM ratings r JOIN books b ON b.id = r.book_id
                          WHERE r.user_id = ? ORDER BY r.created_at DESC""", (user_id,))
    shelf = db.query("""SELECT s.status, b.title, b.category FROM shelf s
                        JOIN books b ON b.id = s.book_id WHERE s.user_id = ?""", (user_id,))

    # ---- 标签权重：高分书的标签权重更大 ----
    tag_weight = Counter()
    cat_counter = Counter()
    author_counter = Counter()
    score_dist = {str(i): 0 for i in range(1, 6)}
    for r in ratings:
        w = max(0.2, (r["score"] - 2) / 3.0)          # 1星->0.2, 5星->1.0
        for t in [x.strip() for x in (r["tags"] or "").split(",") if x.strip()]:
            tag_weight[t] += w
        cat_counter[r["category"] or "未分类"] += 1
        if r["author"]:
            author_counter[r["author"]] += 1
        score_dist[str(r["score"])] = score_dist.get(str(r["score"]), 0) + 1

    tag_cloud = [{"tag": t, "weight": round(w, 2)} for t, w in tag_weight.most_common(24)]

    total_rate = len(ratings) or 1
    categories = [{"name": c, "count": n, "pct": round(n * 100.0 / total_rate, 1)}
                  for c, n in cat_counter.most_common(10)]

    # ---- 雷达图：取占比最高的 6 个分类 ----
    radar = [{"label": c["name"], "value": c["pct"]} for c in categories[:6]]
    while len(radar) < 3:
        radar.append({"label": "暂无", "value": 0})

    # ---- 阅读广度 = 去重分类数 / min(评过书数, 全库分类数) ----
    all_cats = db.scalar("SELECT COUNT(DISTINCT category) FROM books") or 1
    breadth = round(len(cat_counter) / float(min(len(ratings), all_cats) or 1), 3) if ratings else 0

    # ---- 活跃度：最近 30 天打了多少分 ----
    month_ago = int(time.time()) - 30 * 86400
    active_30d = sum(1 for r in ratings if r["created_at"] >= month_ago)

    shelf_counter = Counter(s["status"] for s in shelf)

    avg = round(sum(r["score"] for r in ratings) / float(len(ratings)), 2) if ratings else 0
    strictness = "打分偏严" if avg and avg < 3.4 else ("打分偏松" if avg > 4.2 else "打分适中")

    return {
        "user": dict(user),
        "summary": {
            "rating_count": len(ratings),
            "comment_count": sum(1 for r in ratings if (r["comment"] or "").strip()),
            "avg_score": avg,
            "strictness": strictness,
            "shelf_want": shelf_counter.get("want", 0),
            "shelf_reading": shelf_counter.get("reading", 0),
            "shelf_done": shelf_counter.get("done", 0),
            "category_count": len(cat_counter),
            "breadth": breadth,
            "active_30d": active_30d,
            "join_days": max(1, int((time.time() - user["created_at"]) / 86400)),
        },
        "tag_cloud": tag_cloud,
        "categories": categories,
        "radar": radar,
        "score_dist": score_dist,
        "top_authors": [{"name": a, "count": n} for a, n in author_counter.most_common(6)],
        "recent": [{"title": r["title"], "score": r["score"], "category": r["category"],
                    "ago": _ago(r["created_at"])} for r in ratings[:8]],
        "taste_tags": [t for t in (user["taste_tags"] or "").split(",") if t],
    }


def _ago(ts):
    diff = int(time.time()) - int(ts or 0)
    if diff < 60:
        return "刚刚"
    if diff < 3600:
        return "%d 分钟前" % (diff // 60)
    if diff < 86400:
        return "%d 小时前" % (diff // 3600)
    if diff < 86400 * 30:
        return "%d 天前" % (diff // 86400)
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def taste_tags_options():
    """注册页展示的可选口味标签（取站内出现频次最高的标签）。"""
    counter = Counter()
    for row in db.query("SELECT tags FROM books"):
        for t in (row["tags"] or "").split(","):
            t = t.strip()
            if t:
                counter[t] += 1
    return [t for t, _ in counter.most_common(18)]


def rec_history(user_id, limit=3):
    """最近几次推荐记录，用于展示"系统怎么想的"。"""
    rows = db.query("""SELECT r.created_at, r.algo, r.book_id, r.score, r.reason, b.title
                       FROM rec_log r JOIN books b ON b.id = r.book_id
                       WHERE r.user_id = ? ORDER BY r.id DESC LIMIT ?""",
                    (user_id, limit * 20))
    batches = {}
    for r in rows:
        batches.setdefault(r["created_at"],
                           {"algo": r["algo"], "time": _ago(r["created_at"]), "books": []})
        if len(batches[r["created_at"]]["books"]) < 6:
            batches[r["created_at"]]["books"].append(
                {"title": r["title"], "score": r["score"], "reason": r["reason"]})
    return list(batches.values())[:limit]
