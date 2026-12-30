# -*- coding: utf-8 -*-
"""
算法三：混合推荐（Hybrid）+ 可解释推荐理由
=============================================
把三种信号加权融合，取长补短：

    最终得分 = w_content * 内容相似度
             + w_itemcf  * 协同过滤得分
             + w_pop     * 热度得分（贝叶斯平均）

同时处理两类冷启动：
* 新用户（评分数 < 阈值）：用注册时勾选的"口味标签" + 站内热门榜；
* 新图书：内容推荐天然能覆盖（只要有标签和简介就能算相似度）。

每条推荐都会带上"推荐理由"，前端直接展示，避免推荐系统变成黑箱。
"""
import time

from repo import book as book_model
from repo import db
from services import rec_cf, rec_content

BAYES_M = 7.0        # 贝叶斯平均的先验样本数
BAYES_C = 4.0        # 先验平均分（必须在 1~5 的评分区间内！）


# ----------------------------------------------------------------------
# 基础信号
# ----------------------------------------------------------------------
def popularity_scores(exclude=None):
    """
    热度用"贝叶斯平均"而不是简单平均分：
        bayes = (n * avg + M * C) / (n + M)
    只有 1 个人打 5 分的书不会直接干到 20 个人打 4.8 分的书前面。
    """
    exclude = set(exclude or [])
    rows = db.query("SELECT id, score, score_count FROM books")
    values = {}
    for r in rows:
        if r["id"] in exclude:
            continue
        n = r["score_count"] or 0
        values[r["id"]] = (n * (r["score"] or 0) + BAYES_M * BAYES_C) / (n + BAYES_M)
    return _minmax(values)


def _minmax(mapping):
    if not mapping:
        return {}
    lo, hi = min(mapping.values()), max(mapping.values())
    span = (hi - lo) or 1.0
    return {k: (v - lo) / span for k, v in mapping.items()}


def _to_map(scored_list):
    """[(book_id, score, extra), ...] -> {book_id: (score, extra)}"""
    return {bid: (s, extra) for bid, s, extra in scored_list}


def _user_tags(user_id, min_score=4):
    """用户打过高分的书的标签集合，用来生成人类可读的推荐理由。"""
    rows = db.query("""SELECT b.tags, b.category FROM ratings r
                       JOIN books b ON b.id = r.book_id
                       WHERE r.user_id = ? AND r.score >= ?""", (user_id, min_score))
    tags = []
    for r in rows:
        tags.extend([t.strip() for t in (r["tags"] or "").split(",") if t.strip()])
        if r["category"]:
            tags.append(r["category"])
    return tags


def _liked_titles(user_id, limit=20):
    rows = db.query("""SELECT r.book_id, b.title FROM ratings r JOIN books b ON b.id = r.book_id
                       WHERE r.user_id = ? AND r.score >= 4 ORDER BY r.score DESC, r.created_at DESC
                       LIMIT ?""", (user_id, limit))
    return {r["book_id"]: r["title"] for r in rows}


# ----------------------------------------------------------------------
# 主入口
# ----------------------------------------------------------------------
def recommend_for_user(user_id, n=None, save_log=True):
    """
    给某个用户生成个性化推荐列表。
    返回 [{...book字段..., "match_score":.., "reason":.., "reason_tags":[..], "signals":{..}}, ...]
    """
    n = n or config_top_n()
    pool = 200

    ratings = db.query("SELECT book_id, score FROM ratings WHERE user_id = ?", (user_id,))
    rated_ids = {r["book_id"] for r in ratings}
    # 已读过 + 明确标记"不感兴趣"的书都不再推荐（负反馈）
    skip_ids = {r["book_id"] for r in db.query(
        "SELECT book_id FROM shelf WHERE user_id = ? AND status IN ('done', 'skip')", (user_id,))}
    exclude = rated_ids | skip_ids

    cold = len(ratings) < cold_threshold()
    if cold:
        scored, strategy = _cold_start(user_id, exclude, n, pool)
    else:
        scored, strategy = _hybrid(user_id, exclude, n, pool)

    items = _decorate(user_id, scored, strategy, cold)
    items = items[:n]

    if save_log and items:
        try:
            db.executemany(
                "INSERT INTO rec_log(user_id, algo, book_id, score, reason, created_at) VALUES(?,?,?,?,?,?)",
                [(user_id, strategy, it["id"], round(it["match_score"], 4), it["reason"], int(time.time()))
                 for it in items])
        except Exception:                                    # noqa: BLE001
            pass
    return items


def config_top_n():
    import config
    return config.REC["top_n"]


def cold_threshold():
    import config
    return config.REC["cold_start_threshold"]


# ----------------------------------------------------------------------
def _cold_start(user_id, exclude, n, pool):
    """新用户：口味标签匹配 + 热门榜。"""
    import config
    user = db.query_one("SELECT taste_tags FROM users WHERE id = ?", (user_id,))
    taste = (user or {}).get("taste_tags", "") if user else ""
    pop = popularity_scores(exclude)

    if not taste:
        return [(bid, s, {}) for bid, s in pop.items()], "cold_popular"

    tag_map = _to_map(rec_content.tag_affinity(taste, exclude, pool))
    w_tag, w_pop = 0.6, 0.4
    candidates = set(tag_map) | set(pop)
    scored = []
    for bid in candidates:
        tag_score = tag_map.get(bid, (0.0, []))[0]
        final = w_tag * tag_score + w_pop * pop.get(bid, 0.0)
        scored.append((bid, final, {"tag": tag_score, "pop": pop.get(bid, 0.0),
                                    "tag_hits": tag_map.get(bid, (0, []))[1]}))
    scored.sort(key=lambda x: -x[1])
    return scored, "cold_tag"


def _hybrid(user_id, exclude, n, pool):
    """老用户：内容 + ItemCF + 热度 加权融合。"""
    import config
    w_c = config.REC["w_content"]
    w_i = config.REC["w_itemcf"]
    w_p = config.REC["w_pop"]

    content_map = _to_map(rec_content.recommend(user_id, pool, exclude))
    cf_map = _to_map(rec_cf.itemcf(user_id, pool, exclude))
    pop = popularity_scores(exclude)

    candidates = set(content_map) | set(cf_map) | set(pop)
    scored = []
    for bid in candidates:
        c_score, c_terms = content_map.get(bid, (0.0, []))
        i_score, i_src = cf_map.get(bid, (0.0, []))
        p_score = pop.get(bid, 0.0)
        final = w_c * c_score + w_i * i_score + w_p * p_score
        scored.append((bid, final, {"content": c_score, "itemcf": i_score, "pop": p_score,
                                    "terms": c_terms, "src": i_src}))
    scored.sort(key=lambda x: -x[1])
    return scored, "hybrid"


# ----------------------------------------------------------------------
def _decorate(user_id, scored, strategy, cold):
    """补齐图书信息 + 生成推荐理由。"""
    if not scored:
        return []
    ids = [bid for bid, _, _ in scored]
    placeholders = ",".join("?" * len(ids))
    books = {b["id"]: b for b in db.query(
        "SELECT * FROM books WHERE id IN (%s)" % placeholders, tuple(ids))}

    liked = _liked_titles(user_id)
    taste_tags = _user_tags(user_id)
    taste_counter = {}
    for t in taste_tags:
        taste_counter[t] = taste_counter.get(t, 0) + 1

    result = []
    for bid, final, extra in scored:
        book = books.get(bid)
        if not book:
            continue
        book_tags = [t.strip() for t in (book["tags"] or "").split(",") if t.strip()]
        shared = sorted({t for t in book_tags if taste_counter.get(t, 0) > 0},
                        key=lambda t: -taste_counter.get(t, 0))

        reason, chips, dominant = _make_reason(book, extra, liked, shared, strategy)
        result.append({
            "id": book["id"], "title": book["title"], "author": book["author"],
            "category": book["category"], "tags": book["tags"], "summary": book["summary"],
            "score": book["score"], "score_count": book["score_count"],
            "cover_hue": book["cover_hue"], "pub_year": book["pub_year"],
            "pages": book["pages"], "publisher": book["publisher"],
            "match_score": round(final, 4),
            "reason": reason,
            "reason_tags": chips[:4],
            "algo": dominant,
            # 三路信号键必须永远存在（冷启动分支没有 content/itemcf），
            # 否则前端模板读 it.signals.content 会拿到空值并在算术运算里报错。
            "signals": {
                "content": round(float(extra.get("content", 0.0)), 3),
                "itemcf": round(float(extra.get("itemcf", 0.0)), 3),
                "pop": round(float(extra.get("pop", 0.0)), 3),
                "tag": round(float(extra.get("tag", 0.0)), 3),
            },
        })
    return result


def _make_reason(book, extra, liked, shared, strategy):
    """生成一句人话版的推荐理由，并标出这次主要靠哪个算法命中。"""
    title = book["title"]
    src = extra.get("src") or []
    terms = extra.get("terms") or []
    tag_hits = extra.get("tag_hits") or []

    c = extra.get("content", 0.0)
    i = extra.get("itemcf", 0.0)
    p = extra.get("pop", 0.0)
    t = extra.get("tag", 0.0)

    # 主导算法
    weights = {"content": c, "itemcf": i, "pop": p, "tag": t}
    dominant = max(weights.items(), key=lambda kv: kv[1])[0] if any(weights.values()) else "pop"

    if strategy.startswith("cold"):
        if tag_hits:
            return ("你勾选了「%s」，这本刚好对上" % "、".join(tag_hits[:2]),
                    tag_hits[:3] + ([book["category"]] if book["category"] else []),
                    "tag")
        return ("站内高分热门，%d 位读者打出 %.1f 分" % (book["score_count"], book["score"]),
                ["热门", book["category"]], "pop")

    reasons = []
    chips = []
    if src:
        best = max(src, key=lambda x: x[1])
        src_title = liked.get(best[0])
        if src_title and best[1] > 0.12:
            reasons.append("读过《%s》的人也常打高分" % src_title)
            chips.append("协同过滤")
    if shared:
        reasons.append("和你喜欢的「%s」同类" % "、".join(shared[:2]))
        chips.extend(shared[:3])
    elif terms:
        nice = [x for x in terms if len(x) >= 2][:3]
        if nice:
            reasons.append("题材契合：%s" % "、".join(nice))
            chips.extend(nice)
    if not reasons:
        if book["score_count"] >= 5 and (book["score"] or 0) >= 4.3:
            reasons.append("%.1f 分口碑好书，%d 人评过" % (book["score"], book["score_count"]))
        else:
            reasons.append("根据你的阅读记录综合计算得出")
        chips.append(book["category"])

    return "；".join(reasons[:2]), chips[:4] or [book["category"]], dominant


# ----------------------------------------------------------------------
def similar_books(book_id, n=6):
    """详情页"相似图书"：内容相似 0.6 + ItemCF 相似 0.4。"""
    content = {bid: s for bid, s in rec_content.similar(book_id, k=n * 3, exclude={book_id})}
    cf = {bid: s for bid, s in rec_cf.neighbors(book_id, k=n * 3)}
    merged = {}
    for bid in set(content) | set(cf):
        merged[bid] = 0.6 * content.get(bid, 0.0) + 0.4 * cf.get(bid, 0.0)
    top = sorted(merged.items(), key=lambda kv: -kv[1])[:n]
    if not top:
        return []
    ids = [b for b, _ in top]
    books = {b["id"]: b for b in db.query(
        "SELECT * FROM books WHERE id IN (%s)" % ",".join("?" * len(ids)), tuple(ids))}
    out = []
    for bid, s in top:
        b = books.get(bid)
        if not b:
            continue
        b = dict(b)
        b["sim"] = round(s, 3)
        out.append(b)
    return out


def invalidate():
    rec_content.invalidate()
    rec_cf.invalidate()


def algorithm_breakdown(user_id, n=None):
    """分别返回三种算法各自的 Top-N，前端"算法对比"面板和实验报告都要用。"""
    n = n or config_top_n()
    ratings = db.query("SELECT book_id FROM ratings WHERE user_id = ?", (user_id,))
    exclude = {r["book_id"] for r in ratings}
    pool = 100

    content = _to_map(rec_content.recommend(user_id, pool, exclude))
    cf = _to_map(rec_cf.itemcf(user_id, pool, exclude))
    ucf = _to_map(rec_cf.usercf(user_id, pool, exclude))
    pop = popularity_scores(exclude)

    def top(mapping, k=n):
        ranked = sorted(mapping.items(), key=lambda kv: -(kv[1][0] if isinstance(kv[1], tuple) else kv[1]))[:k]
        return [{"id": bid, "score": round(v[0] if isinstance(v, tuple) else v, 4)} for bid, v in ranked]

    ids = {x["id"] for x in top(content)} | {x["id"] for x in top(cf)} | \
          {x["id"] for x in top(ucf)} | {x["id"] for x in top(pop)}
    books = {}
    if ids:
        for b in db.query("SELECT id, title, author, cover_hue FROM books WHERE id IN (%s)"
                          % ",".join("?" * len(ids)), tuple(ids)):
            books[b["id"]] = b
    result = {"content": top(content), "itemcf": top(cf), "usercf": top(ucf), "popularity": top(pop)}
    for key in result:
        for item in result[key]:
            b = books.get(item["id"], {})
            item["title"] = b.get("title", "?")
            item["author"] = b.get("author", "")
            item["cover_hue"] = b.get("cover_hue", 210)
    result["weights"] = _weights()
    return result


def _weights():
    import config
    return {k: config.REC[k] for k in ("w_content", "w_itemcf", "w_pop")}
