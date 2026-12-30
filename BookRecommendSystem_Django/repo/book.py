# -*- coding: utf-8 -*-
"""图书数据访问：基于 Django ORM，保留原项目算法层所需的函数接口。"""
import time
import zlib

from django.db.models import Avg, Count, Q

from bookmate.models import Book, Rating

BOOK_FIELDS = (
    "id", "title", "author", "category", "tags", "publisher", "pub_year",
    "pages", "summary", "score", "score_count", "cover_hue",
)

SORTS = {
    "score": ("-score", "-score_count"),
    "hot": ("-score_count", "-score"),
    "new": ("-pub_year", "-id"),
    "old": ("pub_year", "id"),
    "title": ("title",),
}


def _values():
    return Book.objects.values(*BOOK_FIELDS)


def get(book_id):
    return _values().filter(id=book_id).first()


def list_all(limit=100000):
    return list(_values().order_by("id")[:limit])


def categories():
    return list(
        Book.objects.values("category").annotate(cnt=Count("id")).order_by("-cnt", "category")
    )


def all_tags():
    counter = {}
    for tags in Book.objects.values_list("tags", flat=True):
        for t in (tags or "").split(","):
            t = t.strip()
            if t:
                counter[t] = counter.get(t, 0) + 1
    return sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))


def top_rated(limit=8):
    return list(
        _values().filter(score_count__gte=2).order_by("-score", "-score_count")[:limit]
    )


def popular(limit=8):
    rows = list(_values())
    rows.sort(
        key=lambda r: -((r["score_count"] * (r["score"] or 0) + 7.0 * 4.0) / (r["score_count"] + 7.0))
    )
    return rows[:limit]


def latest(limit=8):
    return list(_values().order_by("-pub_year", "-id")[:limit])


def _relevance(book, kw):
    score = 0
    if kw in (book["title"] or "").lower():
        score += 100
    if kw in (book["author"] or "").lower():
        score += 60
    if kw in (book["tags"] or "").lower():
        score += 40
    if kw in (book["category"] or "").lower():
        score += 30
    if kw in (book["summary"] or "").lower():
        score += 10
    return score + (book["score"] or 0) * 2


def search(keyword="", category="", author="", tag="", sort="score", page=1, page_size=12):
    """多条件查询，返回 (rows, total)。使用 Django ORM 过滤。"""
    qs = _values()
    if category:
        qs = qs.filter(category=category)
    if author:
        qs = qs.filter(author__icontains=author)
    if keyword:
        qs = qs.filter(
            Q(title__icontains=keyword)
            | Q(author__icontains=keyword)
            | Q(tags__icontains=keyword)
            | Q(summary__icontains=keyword)
            | Q(category__icontains=keyword)
        )
    if tag:
        qs = qs.filter(tags__icontains=tag)
    total = qs.count()
    order = SORTS.get(sort, SORTS["score"])
    start = (max(1, page) - 1) * page_size
    rows = list(qs.order_by(*order)[start:start + page_size])
    if tag:
        rows = [r for r in rows if tag in [t.strip() for t in (r["tags"] or "").split(",")]]
    if keyword and sort == "score":
        kw = keyword.lower()
        rows.sort(key=lambda r: _relevance(r, kw), reverse=True)
    return rows, total


def refresh_score(book_id):
    stats = Rating.objects.filter(book_id=book_id).aggregate(c=Count("id"), a=Avg("score"))
    count = stats["c"] or 0
    avg = round(stats["a"] or 0, 2)
    Book.objects.filter(id=book_id).update(score=avg, score_count=count)
    return avg, count


def refresh_all_scores():
    for book_id in Rating.objects.values_list("book_id", flat=True).distinct():
        refresh_score(book_id)


def add_book(title, author="", category="未分类", tags="", publisher="",
             pub_year=0, pages=0, summary="", cover_hue=None):
    if cover_hue is None:
        cover_hue = zlib.crc32(title.encode("utf-8")) % 360
    book = Book.objects.create(
        title=title, author=author, category=category or "未分类", tags=tags,
        publisher=publisher, pub_year=int(pub_year or 0), pages=int(pages or 0),
        summary=summary, cover_hue=cover_hue, created_at=int(time.time()),
    )
    return book.id


def update_book(book_id, **fields):
    allowed = {"title", "author", "category", "tags", "publisher", "pub_year", "pages", "summary"}
    data = {k: v for k, v in fields.items() if k in allowed}
    if not data:
        return False
    Book.objects.filter(id=book_id).update(**data)
    return True


def delete_book(book_id):
    Book.objects.filter(id=book_id).delete()


def count():
    return Book.objects.count()
