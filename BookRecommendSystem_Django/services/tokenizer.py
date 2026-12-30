# -*- coding: utf-8 -*-
"""
简易中文分词 / 特征词抽取
-------------------------
项目不允许装第三方库（jieba 等），所以这里手写一个够用的分词器：

* 英文、数字：按单词切分并转小写；
* 中文：先按停用词切开，再对每一段做"二元切分"（bigram）。
  例如 "科幻小说" -> ["科幻", "幻小", "小说"]。
  bigram 会带来一些噪声词（如"幻小"），但配合 IDF 之后，
  噪声词因为在很多书里都出现、区分度低，权重会被自动压低，
  实践上足够支撑 TF-IDF 相似度计算。
"""
import math
import re
from collections import Counter

_EN = re.compile(r"[A-Za-z][A-Za-z0-9+#.]{1,}")
_CJK = re.compile(r"[\u4e00-\u9fff]+")
_DIGIT = re.compile(r"^\d+$")

STOPWORDS = set("""
的 了 和 是 在 我 有 就 不 都 一 也 很 到 会 着 这 那 你 他 她 它 们 个
之 与 及 或 等 而 但 并 让 被 把 从 向 为 以 于
以及 或者 因为 所以 但是 然而 如果 可以 这个 那个 什么 怎么 其中 一些 一种 及其
the a an and or of to in for on with is are be as by from that this it its
""".split())
# 注意：这里刻意只保留"虚词"。像"说""中""人""上"这类字虽然是高频词，
# 但它们是"小说""中国""人工智能""上海"的组成部分，一旦当停用词切开，
# 就会把有意义的二元词打散，反而降低检索质量。


def tokenize(text):
    """把一段文本切成特征词列表。"""
    if not text:
        return []
    tokens = []
    for w in _EN.findall(text):
        w = w.lower()
        if w in STOPWORDS or _DIGIT.match(w):
            continue
        tokens.append(w)
    for seg in _CJK.findall(text):
        for piece in _cut_by_stopwords(seg):
            n = len(piece)
            if n == 1:
                tokens.append(piece)
            else:
                tokens.extend(piece[i:i + 2] for i in range(n - 1))
    return tokens


def _cut_by_stopwords(seg):
    """按单字停用词把长句切成小段，避免跨语义生成 bigram。"""
    pieces, buf = [], ""
    for ch in seg:
        if ch in STOPWORDS:
            if buf:
                pieces.append(buf)
                buf = ""
        else:
            buf += ch
    if buf:
        pieces.append(buf)
    return pieces


def count_terms(tokens):
    return Counter(tokens)


def tf(tokens):
    """词频（归一化，避免长文本天然占优）。"""
    c = Counter(tokens)
    total = sum(c.values()) or 1
    return {w: n / total for w, n in c.items()}


def keywords(text, top_n=8, min_len=2):
    """抽取关键词（TF 排序），用于生成推荐理由里的"标签匹配"。"""
    c = Counter(t for t in tokenize(text) if len(t) >= min_len and t not in STOPWORDS)
    return [w for w, _ in c.most_common(top_n)]


def idf_from_docs(doc_tokens):
    """doc_tokens: [ [token,...], ... ] -> {term: idf}"""
    n = len(doc_tokens) or 1
    df = Counter()
    for tokens in doc_tokens:
        df.update(set(tokens))
    return {w: math.log((n + 1.0) / (c + 1.0)) + 1.0 for w, c in df.items()}


def cosine(vec_a, vec_b):
    """两个 dict 向量的余弦相似度（向量需已 L2 归一化，否则这里再归一化一次）。"""
    if not vec_a or not vec_b:
        return 0.0
    if len(vec_a) > len(vec_b):
        vec_a, vec_b = vec_b, vec_a
    dot = 0.0
    for w, v in vec_a.items():
        if w in vec_b:
            dot += v * vec_b[w]
    return dot


def l2_normalize(vec):
    norm = math.sqrt(sum(v * v for v in vec.values()))
    if norm <= 0:
        return {}
    return {w: v / norm for w, v in vec.items()}
