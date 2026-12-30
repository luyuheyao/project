# -*- coding: utf-8 -*-
"""
算法二：协同过滤（Collaborative Filtering）
============================================
只看"谁给哪本书打了几分"，完全不看书的标题、标签等内容。

* ItemCF（基于物品）：喜欢 A 的人也喜欢 B => A、B 相似。
  给 u 推荐时，拿他打高分的书，去找这些书的"相似书"。
* UserCF（基于用户）：和你口味相似的人还喜欢什么，就推给你。

本项目以 ItemCF 为主（图书数量相对稳定、物品相似度更可解释），
UserCF 作为对比实验写在同一份代码里，方便报告里做效果对比。
"""
import math

from repo import db

SHRINKAGE = 3.0        # 共同评分人数越少，相似度越要打折（显著性加权）
NEIGHBOR_K = 20        # 每个物品/用户保留的近邻数


class CFModel(object):
    def __init__(self):
        self.user_items = {}     # user_id -> {book_id: score}
        self.item_users = {}     # book_id -> {user_id: score}
        self.user_mean = {}      # user_id -> 平均评分
        self.item_sim = {}       # book_id -> [(book_id, sim), ...]
        self.user_sim = {}       # user_id -> [(user_id, sim), ...]
        self.built = False

    # ------------------------------------------------------------------
    def invalidate(self):
        self.built = False
        for attr in ("user_items", "item_users", "user_mean", "item_sim", "user_sim"):
            setattr(self, attr, {})

    def load(self, rows=None):
        """rows 为 None 时读数据库；传入 [(user_id, book_id, score), ...] 则用注入的数据，
        这样离线评估实验可以只在"训练集"上建模。"""
        if rows is None and self.user_items:
            return
        self.user_items = {}
        self.item_users = {}
        self.user_mean = {}
        source = rows if rows is not None else [
            (r["user_id"], r["book_id"], r["score"])
            for r in db.query("SELECT user_id, book_id, score FROM ratings")
        ]
        for row in source:
            uid, bid, sc = int(row[0]), int(row[1]), float(row[2])
            self.user_items.setdefault(uid, {})[bid] = sc
            self.item_users.setdefault(bid, {})[uid] = sc
        for uid, items in self.user_items.items():
            self.user_mean[uid] = sum(items.values()) / float(len(items)) if items else 0.0

    def build(self, rows=None):
        if rows is None and self.built:
            return self
        if rows is not None:
            self.built = False
            self.item_sim = {}
            self.user_sim = {}
        self.load(rows)
        self._build_item_sim()
        self._build_user_sim()
        self.built = True
        return self

    # ------------------------------------------------------------------
    def _build_item_sim(self):
        """
        经典共现公式：
            sim(i, j) = |U(i) ∩ U(j)| / sqrt(|U(i)| * |U(j)|)
        再乘一个收缩因子 n/(n+SHRINKAGE)，防止"只有 1 个人同时评过"就得到 1.0 的假高相似。
        """
        co = {}          # (i, j) -> 共同评分人数
        for uid, items in self.user_items.items():
            bids = sorted(items.keys())
            for a in range(len(bids)):
                for b in range(a + 1, len(bids)):
                    key = (bids[a], bids[b])
                    co[key] = co.get(key, 0) + 1

        raw = {}
        for (i, j), n in co.items():
            ni = len(self.item_users.get(i, {}))
            nj = len(self.item_users.get(j, {}))
            if ni <= 0 or nj <= 0:
                continue
            sim = n / math.sqrt(ni * nj) * (n / (n + SHRINKAGE))
            raw.setdefault(i, []).append((j, sim))
            raw.setdefault(j, []).append((i, sim))

        self.item_sim = {}
        for bid, lst in raw.items():
            lst.sort(key=lambda x: -x[1])
            self.item_sim[bid] = lst[:NEIGHBOR_K]

    def _build_user_sim(self):
        """UserCF 的用户相似度：以"共同评过的书"上的评分向量算余弦。"""
        sim = {}
        uids = sorted(self.user_items.keys())
        for a in range(len(uids)):
            for b in range(a + 1, len(uids)):
                u1, u2 = uids[a], uids[b]
                i1, i2 = self.user_items[u1], self.user_items[u2]
                common = set(i1) & set(i2)
                if len(common) < 2:
                    continue
                m1, m2 = self.user_mean[u1], self.user_mean[u2]
                dot = sum((i1[i] - m1) * (i2[i] - m2) for i in common)
                n1 = math.sqrt(sum((i1[i] - m1) ** 2 for i in common))
                n2 = math.sqrt(sum((i2[i] - m2) ** 2 for i in common))
                if n1 <= 0 or n2 <= 0:
                    continue
                s = dot / (n1 * n2) * (len(common) / (len(common) + SHRINKAGE))
                sim.setdefault(u1, []).append((u2, s))
                sim.setdefault(u2, []).append((u1, s))
        self.user_sim = {}
        for uid, lst in sim.items():
            lst.sort(key=lambda x: -x[1])
            self.user_sim[uid] = lst[:NEIGHBOR_K]

    # ------------------------------------------------------------------
    def item_neighbors(self, book_id, k=8):
        self.build()
        return self.item_sim.get(book_id, [])[:k]

    def user_neighbors(self, user_id, k=8):
        self.build()
        return [x for x in self.user_sim.get(user_id, []) if x[1] > 0][:k]

    # ------------------------------------------------------------------
    def recommend_itemcf(self, user_id, n=50, exclude=None, rows=None):
        """
        ItemCF 打分：
            score(u, i) = Σ_j∈N(u) sim(i, j) * (r(u, j) - mean(u)) / Σ|sim(i, j)|
        减去用户平均分同样是"中心化"，让差评发挥负向作用。
        返回 [(book_id, score, [(source_book_id, sim), ...]), ...]，分数归一化到 0~1。
        """
        self.build(rows)
        items = self.user_items.get(user_id, {})
        if not items:
            return []
        exclude = set(exclude or []) | set(items.keys())
        mean = self.user_mean.get(user_id, 3.0)

        acc = {}
        for bid, r in items.items():
            deviation = r - mean
            if abs(deviation) < 0.5:
                continue
            for other, sim in self.item_sim.get(bid, []):
                if other in exclude or sim <= 0:
                    continue
                slot = acc.setdefault(other, {"num": 0.0, "den": 0.0, "src": []})
                slot["num"] += sim * deviation
                slot["den"] += abs(sim)
                slot["src"].append((bid, sim))

        scored = [(bid, v["num"] / v["den"], v["src"]) for bid, v in acc.items() if v["den"] > 0]
        scored.sort(key=lambda x: -x[1])
        top = scored[:n]
        return self._normalize(top)

    def recommend_usercf(self, user_id, n=50, exclude=None, rows=None):
        """UserCF 打分（对照组，用来做算法效果对比）。"""
        self.build(rows)
        items = self.user_items.get(user_id, {})
        if not items:
            return []
        exclude = set(exclude or []) | set(items.keys())
        mean = self.user_mean.get(user_id, 3.0)

        acc = {}
        for uid, sim in self.user_sim.get(user_id, []):
            if sim <= 0:
                continue
            other_mean = self.user_mean.get(uid, 3.0)
            for bid, r in self.user_items.get(uid, {}).items():
                if bid in exclude:
                    continue
                slot = acc.setdefault(bid, {"num": 0.0, "den": 0.0, "src": []})
                slot["num"] += sim * (r - other_mean)
                slot["den"] += abs(sim)
                slot["src"].append((uid, sim))

        scored = [(bid, mean + v["num"] / v["den"], v["src"]) for bid, v in acc.items() if v["den"] > 0]
        scored.sort(key=lambda x: -x[1])
        return self._normalize(scored[:n])

    @staticmethod
    def _normalize(scored):
        """把原始分数 min-max 归一化到 0~1，方便和内容推荐融合。"""
        if not scored:
            return []
        values = [s for _, s, _ in scored]
        lo, hi = min(values), max(values)
        span = (hi - lo) or 1.0
        return [(bid, (s - lo) / span, src) for bid, s, src in scored]

    # ------------------------------------------------------------------
    def coverage(self):
        """覆盖率：有多少比例的书曾经被推荐出来过（评估指标之一）。"""
        self.build()
        all_books = set(self.item_users.keys())
        recable = set()
        for lst in self.item_sim.values():
            for bid, _ in lst:
                recable.add(bid)
        return round(len(recable & all_books) / float(len(all_books) or 1), 4)

    def stats(self):
        self.build()
        return {
            "users": len(self.user_items),
            "items": len(self.item_users),
            "ratings": sum(len(v) for v in self.user_items.values()),
            "density": round(sum(len(v) for v in self.user_items.values()) /
                             float(max(1, len(self.user_items) * len(self.item_users))), 4),
            "sim_pairs": sum(len(v) for v in self.item_sim.values()) // 2,
            "coverage": self.coverage(),
        }


model = CFModel()


def invalidate():
    model.invalidate()


def itemcf(user_id, n=50, exclude=None):
    return model.recommend_itemcf(user_id, n, exclude)


def usercf(user_id, n=50, exclude=None):
    return model.recommend_usercf(user_id, n, exclude)


def neighbors(book_id, k=8):
    return model.item_neighbors(book_id, k)


def stats():
    return model.stats()
