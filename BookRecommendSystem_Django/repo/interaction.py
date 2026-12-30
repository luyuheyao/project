# -*- coding: utf-8 -*-
"""评分、短评、书架与推荐日志的数据访问。

保留原项目函数接口，底层 SQL 交给 repo.db（Django connection）。
推荐算法对聚合查询的结果结构有固定预期，因此这里沿用参数化 SQL。
"""
import time

from repo import book as book_model
from repo import db

SHELF_LABELS = {"want": "想读", "reading": "在读", "done": "读过", "skip": "不感兴趣"}


def rate(user_id, book_id, score, comment=None):
    score = max(1, min(5, int(score)))
    now = int(time.time())
    exists = db.query_one(
        "SELECT id FROM ratings WHERE user_id=? AND book_id=?", (user_id, book_id)
    )
    if exists:
        if comment is None:
            db.execute(
                "UPDATE ratings SET score=?, created_at=? WHERE id=?",
                (score, now, exists["id"]),
            )
        else:
            db.execute(
                "UPDATE ratings SET score=?, comment=?, created_at=? WHERE id=?",
                (score, comment, now, exists["id"]),
            )
        action = "update"
    else:
        db.execute(
            "INSERT INTO ratings(user_id, book_id, score, comment, created_at) VALUES(?,?,?,?,?)",
            (user_id, book_id, score, comment or "", now),
        )
        action = "create"
    book_model.refresh_score(book_id)
    set_shelf(user_id, book_id, "done")
    return action


def get_rating(user_id, book_id):
    return db.query_one(
        "SELECT * FROM ratings WHERE user_id=? AND book_id=?", (user_id, book_id)
    )


def user_ratings(user_id, limit=500):
    return db.query(
        """SELECT r.*, b.title, b.author, b.category, b.tags, b.cover_hue
           FROM ratings r JOIN books b ON b.id = r.book_id
           WHERE r.user_id = ? ORDER BY r.created_at DESC LIMIT ?""",
        (user_id, limit),
    )


def book_ratings(book_id, limit=50):
    return db.query(
        """SELECT r.score, r.comment, r.created_at,
                  u.id AS user_id, u.nickname, u.avatar_color
           FROM ratings r JOIN users u ON u.id = r.user_id
           WHERE r.book_id = ? AND r.comment != ''
           ORDER BY r.created_at DESC LIMIT ?""",
        (book_id, limit),
    )


def all_ratings():
    return db.query("SELECT user_id, book_id, score FROM ratings")


def rating_stats(book_id):
    rows = db.query(
        "SELECT score, COUNT(*) AS c FROM ratings WHERE book_id = ? GROUP BY score",
        (book_id,),
    )
    dist = {i: 0 for i in range(1, 6)}
    for r in rows:
        dist[int(r["score"])] = int(r["c"])
    total = sum(dist.values()) or 1
    return {
        str(k): {"count": v, "pct": round(v * 100.0 / total, 1)} for k, v in dist.items()
    }


def delete_rating(user_id, book_id):
    db.execute(
        "DELETE FROM ratings WHERE user_id=? AND book_id=?", (user_id, book_id)
    )
    book_model.refresh_score(book_id)


def set_shelf(user_id, book_id, status="want"):
    if status not in SHELF_LABELS:
        status = "want"
    now = int(time.time())
    exists = db.query_one(
        "SELECT id FROM shelf WHERE user_id=? AND book_id=?", (user_id, book_id)
    )
    if exists:
        db.execute("UPDATE shelf SET status=? WHERE id=?", (status, exists["id"]))
    else:
        db.execute(
            "INSERT INTO shelf(user_id, book_id, status, created_at) VALUES(?,?,?,?)",
            (user_id, book_id, status, now),
        )
    return status


def remove_shelf(user_id, book_id):
    db.execute(
        "DELETE FROM shelf WHERE user_id=? AND book_id=?", (user_id, book_id)
    )


def shelf_map(user_id):
    rows = db.query(
        "SELECT book_id, status FROM shelf WHERE user_id=?", (user_id,)
    )
    return {r["book_id"]: r["status"] for r in rows}


def shelf_list(user_id, status=None):
    sql = """SELECT s.status, s.created_at, b.id, b.title, b.author, b.category,
                    b.tags, b.score, b.score_count, b.cover_hue, b.summary, b.pub_year
             FROM shelf s JOIN books b ON b.id = s.book_id WHERE s.user_id = ?"""
    params = [user_id]
    if status and status in SHELF_LABELS:
        sql += " AND s.status = ?"
        params.append(status)
    sql += " ORDER BY s.created_at DESC"
    return db.query(sql, tuple(params))


def shelf_counts(user_id):
    counts = {k: 0 for k in SHELF_LABELS}
    for r in db.query(
        "SELECT status, COUNT(*) AS c FROM shelf WHERE user_id=? GROUP BY status",
        (user_id,),
    ):
        if r["status"] in counts:
            counts[r["status"]] = r["c"]
    counts["total"] = sum(counts.values())
    return counts


def similar_readers(user_id, limit=6):
    rows = db.query(
        """SELECT r2.user_id, r1.score AS s1, r2.score AS s2, u.nickname
           FROM ratings r1
           JOIN ratings r2 ON r1.book_id = r2.book_id AND r1.user_id != r2.user_id
           JOIN users u ON u.id = r2.user_id
           WHERE r1.user_id = ?""",
        (user_id,),
    )
    acc = {}
    common = {}
    for r in rows:
        acc.setdefault(
            r["user_id"], {"dot": 0.0, "n1": 0.0, "n2": 0.0, "nickname": r["nickname"]}
        )
        common[r["user_id"]] = common.get(r["user_id"], 0) + 1
        a = acc[r["user_id"]]
        a["dot"] += r["s1"] * r["s2"]
        a["n1"] += r["s1"] ** 2
        a["n2"] += r["s2"] ** 2
    result = []
    for uid, a in acc.items():
        denom = (a["n1"] ** 0.5) * (a["n2"] ** 0.5)
        if denom > 0:
            n = common[uid]
            sim = (a["dot"] / denom) * (n / (n + 3.0))
            result.append(
                {
                    "user_id": uid,
                    "nickname": a["nickname"],
                    "sim": round(sim, 3),
                    "common": n,
                }
            )
    result.sort(key=lambda x: -x["sim"])
    return result[:limit]


def log_recommendation(user_id, algo, items):
    now = int(time.time())
    db.executemany(
        "INSERT INTO rec_log(user_id, algo, book_id, score, reason, created_at) VALUES(?,?,?,?,?,?)",
        [
            (
                user_id,
                algo,
                it["id"],
                round(float(it.get("match_score", 0)), 4),
                it.get("reason", ""),
                now,
            )
            for it in items
        ],
    )
