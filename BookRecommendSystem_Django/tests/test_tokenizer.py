# -*- coding: utf-8 -*-
"""分词器与向量运算的单元测试。"""
import math

from _bootstrap import PASS, FAIL, check, close, report, section   # noqa: F401
import _bootstrap
from services import tokenizer


def main():
    section("中文分词")
    toks = tokenizer.tokenize("科幻小说")
    check("中文按二元切分", toks == ["科幻", "幻小", "小说"], str(toks))
    check("停用词会被切开", "的" not in tokenizer.tokenize("我的书"))
    check("空输入返回空列表", tokenizer.tokenize("") == [])
    check("None 输入不报错", tokenizer.tokenize(None) == [])

    section("英文与数字")
    toks = tokenizer.tokenize("Python 算法 The C++ 2026")
    check("英文转小写", "python" in toks, str(toks))
    check("英文停用词 the 被过滤", "the" not in toks, str(toks))
    check("保留含符号的词 c++", "c++" in toks, str(toks))
    check("纯数字被过滤", "2026" not in toks, str(toks))

    section("TF / IDF")
    tf = tokenizer.tf(["a", "a", "b", "c", "c"])
    close("词频归一化 a", tf["a"], 0.4)
    close("词频之和为 1", sum(tf.values()), 1.0, 1e-9)
    docs = [["a", "b"], ["a", "c"], ["b", "c", "d"]]
    idf = tokenizer.idf_from_docs(docs)
    check("出现在所有文档的词 IDF 最小", idf["a"] == min(idf.values()), str(idf))
    check("只出现一次的词 IDF 最大", idf["d"] == max(idf.values()), str(idf))

    section("余弦相似度")
    v = tokenizer.l2_normalize({"a": 3.0, "b": 4.0})
    close("归一化后模长为 1", math.sqrt(sum(x * x for x in v.values())), 1.0, 1e-9)
    close("自身相似度为 1", tokenizer.cosine(v, v), 1.0, 1e-9)
    close("正交向量相似度为 0", tokenizer.cosine({"a": 1.0}, {"b": 1.0}), 0.0)
    check("空向量不报错", tokenizer.cosine({}, {"a": 1.0}) == 0.0)
    a = tokenizer.l2_normalize({"x": 1.0, "y": 1.0})
    b = tokenizer.l2_normalize({"x": 1.0})
    close("部分重叠相似度正确", tokenizer.cosine(a, b), 1 / math.sqrt(2), 1e-9)

    section("关键词抽取")
    kws = tokenizer.keywords("科幻 科幻 科幻 悬疑 爱情", top_n=3, min_len=2)
    check("高频词排在前面", kws and kws[0] == "科幻", str(kws))

    return _bootstrap.report("test_tokenizer")


if __name__ == "__main__":
    raise SystemExit(main())
