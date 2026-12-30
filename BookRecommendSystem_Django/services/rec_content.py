# -*- coding: utf-8 -*-
"""
算法一：基于内容的推荐（Content-Based Filtering）
==================================================
思路：把每本书表示成一个 TF-IDF 向量，把"用户"也表示成一个向量
      （由他打高分的书加权平均得到），然后算余弦相似度，
      和用户口味向量最接近的书就是他可能喜欢的书。

优点：不需要别的用户的数据，能很好地解决"新物品冷启动"；
      而且推荐理由很直观——因为标签/题材相似。
缺点：容易陷入"信息茧房"，推来推去都是同一类书。
"""
import math

from repo import book as book_model
from repo import db
from services import tokenizer

# 不同字段对"这本书是什么"的贡献不一样，给它们不同权重
FIELD_WEIGHTS = {
    "title": 3.0,
    "author": 2.0,
    "category": 2.5,
    "tags": 4.0,
    "summary": 1.0,
}


class ContentIndex(object):
    """图书内容索引：进程内缓存，数据变了调用 invalidate() 重建。"""

    def __init__(self):
        self.books = {}       # book_id -> dict
        self.vectors = {}     # book_id -> 归一化后的 TF-IDF 向量 {term: w}
        self.top_terms = {}   # book_id -> [term, ...] 权重最高的几个词
        self.idf = {}
        self.built = False

    # ------------------------------------------------------------------
    def invalidate(self):
        self.built = False
        self.books.clear()
        self.vectors.clear()
        self.top_terms.clear()

    def build(self):
        if self.built:
            return self
        books = book_model.list_all()
        # 1. 先统计全库词频，算 IDF
        docs = []
        for b in books:
            tokens = []
            for field in FIELD_WEIGHTS:
                tokens.extend(tokenizer.tokenize(b.get(field)))
            docs.append(tokens)
        self.idf = tokenizer.idf_from_docs(docs)

        # 2. 逐本算加权 TF-IDF 向量并归一化
        for b in books:
            vec = {}
            for field, weight in FIELD_WEIGHTS.items():
                tf_map = tokenizer.tf(tokenizer.tokenize(b.get(field)))
                for term, tfv in tf_map.items():
                    vec[term] = vec.get(term, 0.0) + weight * tfv * self.idf.get(term, 1.0)
            vec = tokenizer.l2_normalize(vec)
            self.vectors[b["id"]] = vec
            self.top_terms[b["id"]] = [t for t, _ in sorted(vec.items(), key=lambda kv: -kv[1])[:6]]
            self.books[b["id"]] = b
        self.built = True
        return self

    # ------------------------------------------------------------------
    def vector_of(self, book_id):
        self.build()
        return self.vectors.get(book_id, {})

    def similar(self, book_id, k=10, exclude=None):
        """和某本书内容最相似的 k 本书 -> [(book_id, sim), ...]"""
        self.build()
        base = self.vectors.get(book_id)
        if not base:
            return []
        exclude = set(exclude or []) | {book_id}
        result = []
        for bid, vec in self.vectors.items():
            if bid in exclude:
                continue
            sim = tokenizer.cosine(base, vec)
            if sim > 0:
                result.append((bid, sim))
        result.sort(key=lambda x: -x[1])
        return result[:k]

    # ------------------------------------------------------------------
    def user_profile(self, user_id, rows=None):
        """
        用户口味向量 = 他评过的书的向量按 (评分 - 该用户平均分) 加权求和再归一化。
        减去平均分是"中心化"技巧：打 5 星代表真心喜欢，打 1 星代表讨厌，
        这样讨厌的书会把向量往反方向推，避免推给他类似的东西。
        """
        self.build()
        if rows is None:
            rows = db.query("SELECT book_id, score FROM ratings WHERE user_id = ?", (user_id,))
        rows = [r for r in rows if r["book_id"] in self.vectors]
        if not rows:
            return {}
        mean = sum(r["score"] for r in rows) / float(len(rows))
        profile = {}
        for r in rows:
            weight = float(r["score"]) - mean
            if abs(weight) < 0.2:          # 和他平均水平的书不提供区分信息
                weight = 0.2 if r["score"] >= mean else -0.2
            for term, v in self.vectors[r["book_id"]].items():
                profile[term] = profile.get(term, 0.0) + weight * v
        return tokenizer.l2_normalize(profile)

    def recommend(self, user_id, n=50, exclude=None, rows=None):
        """
        基于内容给用户打分。
        返回 [(book_id, score, matched_terms), ...]，score 已归一化到 0~1。
        """
        self.build()
        profile = self.user_profile(user_id, rows)
        exclude = set(exclude or [])
        if not profile:
            return []
        scored = []
        for bid, vec in self.vectors.items():
            if bid in exclude:
                continue
            sim = tokenizer.cosine(profile, vec)
            if sim > 0:
                # 贡献最大的共同特征词，用来生成"推荐理由"
                contrib = sorted(((t, profile[t] * vec[t]) for t in vec if t in profile and profile[t] > 0),
                                 key=lambda x: -x[1])[:5]
                scored.append((bid, sim, [t for t, _ in contrib if _ > 0]))
        scored.sort(key=lambda x: -x[1])
        top = scored[:n]
        if top and top[0][1] > 0:
            top = [(b, s / top[0][1], terms) for b, s, terms in top]
        return top

    # ------------------------------------------------------------------
    def tag_affinity(self, taste_tags, exclude=None, n=50):
        """
        冷启动用：只根据用户注册时勾选的口味标签打分。
        返回 [(book_id, score, matched_tags), ...]
        """
        self.build()
        wanted = [t.strip() for t in (taste_tags or "").replace("，", ",").split(",") if t.strip()]
        if not wanted:
            return []
        exclude = set(exclude or [])
        scored = []
        for bid, b in self.books.items():
            if bid in exclude:
                continue
            book_tags = [t.strip() for t in (b["tags"] or "").split(",") if t.strip()]
            hit = [t for t in wanted if any(t in bt or bt in t for bt in book_tags)]
            cat_hit = 1 if b["category"] in wanted else 0
            if not hit and not cat_hit:
                continue
            score = len(hit) + 0.6 * cat_hit
            # 同分的时候让热门书排前面
            score += (b["score_count"] or 0) * 0.01
            scored.append((bid, score, hit or [b["category"]]))
        scored.sort(key=lambda x: -x[1])
        top = scored[:n]
        if top and top[0][1] > 0:
            top = [(b, s / top[0][1], tags) for b, s, tags in top]
        return top

    def stats(self):
        self.build()
        return {
            "books": len(self.books),
            "terms": len(self.idf),
            "avg_vector_size": int(sum(len(v) for v in self.vectors.values()) / max(1, len(self.vectors))),
            "idf_top": sorted(self.idf.items(), key=lambda kv: -kv[1])[:5],
        }


# 进程内单例
index = ContentIndex()


def invalidate():
    index.invalidate()


def similar(book_id, k=10, exclude=None):
    return index.similar(book_id, k, exclude)


def recommend(user_id, n=50, exclude=None):
    return index.recommend(user_id, n, exclude)


def tag_affinity(taste_tags, exclude=None, n=50):
    return index.tag_affinity(taste_tags, exclude, n)


def explain_terms(book_id):
    index.build()
    return index.top_terms.get(book_id, [])


def jaccard(a, b):
    """两个集合的 Jaccard 相似度，报告里对比不同相似度度量时用。"""
    a, b = set(a), set(b)
    if not a or not b:
        return 0.0
    return len(a & b) / float(len(a | b))


def cosine_raw(vec_a, vec_b):
    """未归一化向量的余弦相似度（对照组）。"""
    dot = sum(vec_a.get(k, 0.0) * vec_b.get(k, 0.0) for k in vec_a if k in vec_b)
    na = math.sqrt(sum(v * v for v in vec_a.values()))
    nb = math.sqrt(sum(v * v for v in vec_b.values()))
    return dot / (na * nb) if na and nb else 0.0
