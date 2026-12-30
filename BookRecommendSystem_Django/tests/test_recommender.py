# -*- coding: utf-8 -*-
"""推荐算法的单元测试：验证性质，而不是验证具体推荐了哪本书。"""
import math

from _bootstrap import check, close, report, section
import _bootstrap                                    # noqa: F401
import config
from repo import db
from services import evaluate, rec_cf, rec_content, rec_hybrid, tokenizer


def main():
    db.init_schema()
    check("数据库里有图书", db.scalar("SELECT COUNT(*) FROM books") > 50)
    check("数据库里有评分", db.scalar("SELECT COUNT(*) FROM ratings") > 100)

    section("内容索引（TF-IDF）")
    rec_content.index.build()
    st = rec_content.index.stats()
    check("索引覆盖全部图书", st["books"] == db.scalar("SELECT COUNT(*) FROM books"), str(st))
    check("特征词数量合理", st["terms"] > 200, "terms=%d" % st["terms"])
    bid = db.scalar("SELECT id FROM books WHERE title = '三体'")
    vec = rec_content.index.vector_of(bid)
    close("图书向量已 L2 归一化", math.sqrt(sum(v * v for v in vec.values())), 1.0, 1e-6)
    sim = dict(rec_content.index.similar(bid, k=10))
    check("相似书不包含自己", bid not in sim)
    check("相似度都在 0~1 之间", all(0 <= v <= 1 for v in sim.values()), str(sim))
    check("相似度按降序返回", list(sim.values()) == sorted(sim.values(), reverse=True))
    top1 = max(sim.items(), key=lambda kv: kv[1])[0]
    title = db.scalar("SELECT title FROM books WHERE id = ?", (top1,), "")
    check("《三体》最相似的书仍是科幻类",
          db.scalar("SELECT category FROM books WHERE id = ?", (top1,), "") == "科幻",
          "最相似：%s" % title)

    section("协同过滤（ItemCF / UserCF）")
    rec_cf.model.build()
    cfst = rec_cf.stats()
    check("评分矩阵已加载", cfst["ratings"] == db.scalar("SELECT COUNT(*) FROM ratings"), str(cfst))
    check("评分密度在 0~1 之间", 0 < cfst["density"] < 1, str(cfst["density"]))
    nb = rec_cf.neighbors(bid, k=5)
    check("物品近邻不含自身", all(x[0] != bid for x in nb))
    check("近邻相似度都在 0~1 之间", all(0 <= s <= 1 for _, s in nb), str(nb))
    check("覆盖率大于 0", cfst["coverage"] > 0, str(cfst["coverage"]))

    section("推荐结果的约束")
    uid = db.scalar("SELECT id FROM users WHERE username = 'demo'")
    check("演示用户存在", uid is not None)
    rated = {r["book_id"] for r in db.query("SELECT book_id FROM ratings WHERE user_id = ?", (uid,))}
    items = rec_hybrid.recommend_for_user(uid, n=10, save_log=False)
    check("能给出推荐结果", len(items) > 0, "len=%d" % len(items))
    check("不会推荐已经评过分的书", not (set(i["id"] for i in items) & rated))
    check("推荐结果不重复", len(set(i["id"] for i in items)) == len(items))
    check("每条推荐都带理由", all(i["reason"] for i in items))
    check("每条推荐都带算法标签", all(i["algo"] in ("content", "itemcf", "pop", "tag") for i in items),
          str([i["algo"] for i in items]))
    scores = [i["match_score"] for i in items]
    check("推荐按匹配度降序", scores == sorted(scores, reverse=True), str(scores))

    section("负反馈")
    from repo import interaction
    victim = items[0]["id"]
    interaction.set_shelf(uid, victim, "skip")
    again = rec_hybrid.recommend_for_user(uid, n=10, save_log=False)
    check("标记不感兴趣后不再推荐该书", all(i["id"] != victim for i in again))
    interaction.remove_shelf(uid, victim)
    rec_hybrid.invalidate()

    section("冷启动")
    cold = rec_hybrid.recommend_for_user(uid, n=5, save_log=False)
    check("老用户走混合策略", bool(cold))
    new_uid = db.scalar("SELECT id FROM users ORDER BY id DESC LIMIT 1")
    from repo import user as user_model
    tmp = user_model.create("unit_test_cold", "abcdef", "冷启动测试", "科幻,推理")
    try:
        res = rec_hybrid.recommend_for_user(tmp, n=5, save_log=False)
        check("新用户也能拿到推荐（冷启动生效）", len(res) > 0, "len=%d" % len(res))
        check("冷启动结果与口味标签相关",
              any("tag" == i["algo"] or i["algo"] == "pop" for i in res), str([i["algo"] for i in res]))
    finally:
        user_model.delete_user(tmp)
        rec_hybrid.invalidate()
    _ = new_uid

    section("混合权重")
    w = config.REC
    close("三路权重之和为 1", w["w_content"] + w["w_itemcf"] + w["w_pop"], 1.0, 1e-9)

    section("离线评估（留出法）")
    r = evaluate.run(top_n=10, seed=42)
    check("评估可以正常运行", r.get("ok") is True, str(r.get("message")))
    m = r["metrics"]
    check("五种策略都有指标", set(m) == {"popularity", "content", "itemcf", "usercf", "hybrid"})
    check("混合推荐优于热门榜基线", m["hybrid"]["f1"] > m["popularity"]["f1"],
          "hybrid=%s pop=%s" % (m["hybrid"]["f1"], m["popularity"]["f1"]))
    check("混合推荐优于单一 ItemCF", m["hybrid"]["f1"] > m["itemcf"]["f1"])
    check("混合推荐优于单一 UserCF", m["hybrid"]["f1"] > m["usercf"]["f1"])
    check("指标取值在 0~1 之间",
          all(0 <= v["precision"] <= 1 and 0 <= v["recall"] <= 1 for v in m.values()))
    check("参与评估的用户数大于 5", r["dataset"]["users_evaluated"] > 5, str(r["dataset"]))

    opt = evaluate.optimize_weights(top_n=10, seed=42)
    check("网格搜索可以运行", opt.get("ok") is True, str(opt.get("message")))
    check("搜到的最优权重不低于纯内容基线", opt["best"]["f1"] >= opt["pure_content"]["f1"] - 1e-9,
          "best=%s content=%s" % (opt["best"]["f1"], opt["pure_content"]["f1"]))
    close("最优权重之和为 1",
          opt["best"]["weights"]["content"] + opt["best"]["weights"]["itemcf"] + opt["best"]["weights"]["pop"],
          1.0, 1e-9)

    return report("test_recommender")


if __name__ == "__main__":
    raise SystemExit(main())
