# -*- coding: utf-8 -*-
"""JSON 接口：供前端 fetch 使用，响应格式与原项目保持一致。"""
import json
import time
from functools import wraps

from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth import update_session_auth_hash
from django.http import JsonResponse

import config
from bookmate import runtime
from bookmate.forms import LoginForm, PasswordForm, RegisterForm
from repo import book as book_model
from repo import db
from repo import interaction
from repo import user as user_model
from services import profile as profile_service
from services import rec_cf, rec_content, rec_hybrid


def _json(data=None, message="success", status=200, code=0):
    return JsonResponse(
        {"code": code, "message": message, "data": data},
        status=status,
        json_dumps_params={"ensure_ascii": False},
    )


def _ok(data=None, message="success"):
    return _json(data, message)


def _fail(message="出错了", status=200, code=1, data=None):
    return _json(data, message, status=status, code=code)


def _payload(request):
    ctype = (request.content_type or "").lower()
    if "application/json" in ctype:
        try:
            raw = request.body.decode("utf-8").strip()
            value = json.loads(raw) if raw else {}
            return value if isinstance(value, dict) else {}
        except (ValueError, UnicodeDecodeError):
            return {}
    if request.method in ("POST", "PUT", "PATCH"):
        return request.POST.dict()
    return {}


def _input(request, key, default=None):
    payload = _payload(request)
    if key in payload:
        return payload.get(key)
    if key in request.GET:
        return request.GET.get(key)
    return default


def _to_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _form_errors(form):
    messages = []
    for field, errors in form.errors.items():
        messages.extend(errors)
    return messages or ["表单校验失败"]


def api_login_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _fail("未登录", status=401, code=401)
        return view(request, *args, **kwargs)
    return wrapper


def api_admin_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return _fail("未登录", status=401, code=401)
        if not request.user.is_admin:
            return _fail("需要管理员权限", status=403, code=403)
        return view(request, *args, **kwargs)
    return wrapper


# ---------------------------- 用户与认证 ----------------------------
def api_register(request):
    """POST /api/register，注册成功后自动登录。"""
    if request.method != "POST":
        return _fail("不支持的请求方法", status=405, code=405)
    data = _payload(request)
    taste = data.get("taste_tags") or ""
    if isinstance(taste, list):
        data["taste_tags"] = ",".join(str(t) for t in taste)
    form = RegisterForm(data=data)
    if not form.is_valid():
        return _fail(_form_errors(form)[0])
    uid = form.save()
    user = user_model.get_by_id(uid)
    django_user = user_model.User.objects.filter(id=uid).first()
    if django_user is not None:
        auth_login(request, django_user)
    return _ok({"user_id": uid}, "注册成功")


def api_login(request):
    """POST /api/login。"""
    if request.method != "POST":
        return _fail("不支持的请求方法", status=405, code=405)
    form = LoginForm(data=_payload(request))
    if not form.is_valid():
        return _fail(_form_errors(form)[0])
    auth_login(request, form.user)
    return _ok(user_model.get_by_id(form.user.id), "登录成功")


def api_logout(request):
    """GET / POST /api/logout。"""
    auth_logout(request)
    return _ok(None, "已退出登录")


@api_login_required
def api_me(request):
    """GET /api/me。"""
    u = user_model.get_by_id(request.user.id)
    if not u:
        return _fail("用户不存在", status=404, code=404)
    u["counts"] = interaction.shelf_counts(u["id"])
    u["rating_count"] = len(interaction.user_ratings(u["id"], 1000))
    return _ok(u)


@api_login_required
def api_profile(request):
    """GET /api/profile。"""
    data = profile_service.build(request.user.id)
    if not data:
        return _fail("用户不存在", status=404, code=404)
    data["similar_readers"] = interaction.similar_readers(request.user.id, 6)
    return _ok(data)


def api_profile_update(request):
    """PUT / POST /api/profile。"""
    if not request.user.is_authenticated:
        return _fail("未登录", status=401, code=401)
    payload = _payload(request)
    nickname = payload.get("nickname") if "nickname" in payload else None
    taste = payload.get("taste_tags") if "taste_tags" in payload else None
    if isinstance(taste, list):
        taste = ",".join(str(t) for t in taste)
    if nickname is not None:
        nickname = str(nickname).strip()[:20]
        if not nickname:
            return _fail("昵称不能为空")
    if taste is not None:
        taste = ",".join(
            [t.strip() for t in str(taste).replace("，", ",").split(",") if t.strip()][:8]
        )
    user_model.update_profile(request.user.id, nickname, taste)
    if taste is not None:
        rec_hybrid.invalidate()
    return _ok(user_model.get_by_id(request.user.id), "资料已更新")


def api_password(request):
    """POST /api/password。"""
    if not request.user.is_authenticated:
        return _fail("未登录", status=401, code=401)
    if request.method != "POST":
        return _fail("不支持的请求方法", status=405, code=405)
    form = PasswordForm(data=_payload(request), user=request.user)
    if not form.is_valid():
        return _fail(_form_errors(form)[0])
    request.user.set_password(form.cleaned_data["new_password"])
    request.user.save(update_fields=["password"])
    update_session_auth_hash(request, request.user)
    return _ok(None, "密码修改成功")


# ---------------------------- 评分与书架 ----------------------------
def api_rate(request):
    """POST /api/rate。"""
    if not request.user.is_authenticated:
        return _fail("未登录", status=401, code=401)
    if request.method != "POST":
        return _fail("不支持的请求方法", status=405, code=405)
    payload = _payload(request)
    book_id = _to_int(payload.get("book_id"))
    score = _to_int(payload.get("score"))
    comment = payload.get("comment")
    if book_id is None or score is None:
        return _fail("参数不正确")
    if not 1 <= score <= 5:
        return _fail("评分必须是 1~5 星")
    if not book_model.get(book_id):
        return _fail("图书不存在", status=404, code=404)
    action = interaction.rate(request.user.id, book_id, score, comment)
    rec_hybrid.invalidate()
    return _ok(
        {"action": action, "score": score},
        "评分成功" if action == "create" else "已更新评分",
    )


def api_unrate(request, book_id):
    """DELETE /api/rate/<book_id>。"""
    if not request.user.is_authenticated:
        return _fail("未登录", status=401, code=401)
    interaction.delete_rating(request.user.id, book_id)
    rec_hybrid.invalidate()
    return _ok(None, "已撤销评分")


@api_login_required
def api_shelf(request):
    """GET / POST /api/shelf。"""
    if request.method == "GET":
        status = request.GET.get("status")
        return _ok({
            "items": interaction.shelf_list(
                request.user.id, None if status in (None, "", "all") else status
            ),
            "counts": interaction.shelf_counts(request.user.id),
        })
    if request.method != "POST":
        return _fail("不支持的请求方法", status=405, code=405)
    payload = _payload(request)
    book_id = _to_int(payload.get("book_id"))
    status = payload.get("status") or "want"
    if book_id is None:
        return _fail("参数不正确")
    if not book_model.get(book_id):
        return _fail("图书不存在", status=404, code=404)
    result = interaction.set_shelf(request.user.id, book_id, status)
    return _ok(
        {"status": result, "counts": interaction.shelf_counts(request.user.id)},
        "已加入「%s」" % interaction.SHELF_LABELS[result],
    )


def api_shelf_remove(request, book_id):
    """DELETE /api/shelf/<book_id>。"""
    if not request.user.is_authenticated:
        return _fail("未登录", status=401, code=401)
    interaction.remove_shelf(request.user.id, book_id)
    return _ok({"counts": interaction.shelf_counts(request.user.id)}, "已从书架移除")


@api_login_required
def api_my_ratings(request):
    return _ok(interaction.user_ratings(request.user.id, 500))


# ---------------------------- 推荐 ----------------------------
@api_login_required
def api_recommend(request):
    n = min(30, max(1, _to_int(request.GET.get("n"), config.REC["top_n"])))
    items = rec_hybrid.recommend_for_user(request.user.id, n=n, save_log=True)
    rating_count = db.scalar(
        "SELECT COUNT(*) FROM ratings WHERE user_id = ?", (request.user.id,)
    )
    return _ok({
        "items": items,
        "count": len(items),
        "cold_start": rating_count < config.REC["cold_start_threshold"],
        "rating_count": rating_count,
        "weights": rec_hybrid._weights(),
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    })


@api_login_required
def api_compare(request):
    n = min(10, max(3, _to_int(request.GET.get("n"), 5)))
    return _ok(rec_hybrid.algorithm_breakdown(request.user.id, n))


@api_login_required
def api_explain(request, book_id):
    book = book_model.get(book_id)
    if not book:
        return _fail("图书不存在", status=404, code=404)
    ratings = db.query(
        "SELECT book_id FROM ratings WHERE user_id = ?", (request.user.id,)
    )
    exclude = {r["book_id"] for r in ratings}
    content_score, terms = 0.0, []
    for bid, score_value, term_list in rec_content.recommend(request.user.id, 300, exclude):
        if bid == book_id:
            content_score, terms = score_value, term_list
            break
    cf_score, src = 0.0, []
    for bid, score_value, extra in rec_cf.itemcf(request.user.id, 300, exclude):
        if bid == book_id:
            cf_score, src = score_value, extra
            break
    pop = rec_hybrid.popularity_scores().get(book_id, 0.0)
    w = config.REC
    final = w["w_content"] * content_score + w["w_itemcf"] * cf_score + w["w_pop"] * pop
    liked = {}
    for r in db.query(
        """SELECT r.book_id, b.title FROM ratings r JOIN books b ON b.id=r.book_id
           WHERE r.user_id=? AND r.score>=4""",
        (request.user.id,),
    ):
        liked[r["book_id"]] = r["title"]
    src_detail = [
        {"book_id": b, "title": liked.get(b, "你读过的书"), "sim": round(s, 3)}
        for b, s in sorted(src, key=lambda x: -x[1])[:3]
    ] if src else []
    book_tags = [t.strip() for t in (book["tags"] or "").split(",") if t.strip()]
    my_tags = set(rec_hybrid._user_tags(request.user.id))
    shared = [t for t in book_tags if t in my_tags]
    return _ok({
        "book": book,
        "signals": {
            "content": round(content_score, 4),
            "itemcf": round(cf_score, 4),
            "popularity": round(pop, 4),
            "final": round(final, 4),
            "weights": {
                "content": w["w_content"],
                "itemcf": w["w_itemcf"],
                "pop": w["w_pop"],
            },
        },
        "evidence": {
            "matched_terms": terms[:8],
            "shared_tags": shared,
            "similar_because": src_detail,
            "book_tags": book_tags,
        },
    })


def api_feedback(request):
    if not request.user.is_authenticated:
        return _fail("未登录", status=401, code=401)
    if request.method != "POST":
        return _fail("不支持的请求方法", status=405, code=405)
    payload = _payload(request)
    book_id = _to_int(payload.get("book_id"))
    action = payload.get("action") or "skip"
    if book_id is None:
        return _fail("参数不正确")
    if action == "undo":
        interaction.remove_shelf(request.user.id, book_id)
        msg = "已恢复推荐"
    else:
        interaction.set_shelf(request.user.id, book_id, "skip")
        msg = "已减少这类推荐"
    rec_hybrid.invalidate()
    return _ok(None, msg)


def api_refresh(request):
    if not request.user.is_authenticated:
        return _fail("未登录", status=401, code=401)
    if request.method != "POST":
        return _fail("不支持的请求方法", status=405, code=405)
    rec_hybrid.invalidate()
    items = rec_hybrid.recommend_for_user(request.user.id, save_log=True)
    return _ok({"items": items}, "推荐已刷新")


# ---------------------------- 图书接口 ----------------------------
def api_books(request):
    page = max(1, _to_int(request.GET.get("page"), 1) or 1)
    size = min(48, max(1, _to_int(request.GET.get("size"), config.PAGE_SIZE) or config.PAGE_SIZE))
    rows, total = book_model.search(
        keyword=(request.GET.get("kw") or "").strip(),
        category=request.GET.get("cat") or "",
        tag=request.GET.get("tag") or "",
        sort=request.GET.get("sort") or "score",
        page=page,
        page_size=size,
    )
    return _ok({
        "items": rows,
        "total": total,
        "page": page,
        "pages": max(1, (total + size - 1) // size),
    })


def api_book(request, book_id):
    book = book_model.get(book_id)
    if not book:
        return _fail("图书不存在", status=404, code=404)
    book["tag_list"] = [t.strip() for t in (book["tags"] or "").split(",") if t.strip()]
    book["dist"] = interaction.rating_stats(book_id)
    book["comments"] = interaction.book_ratings(book_id, 20)
    book["similar"] = rec_hybrid.similar_books(book_id, 6)
    if request.user.is_authenticated:
        row = interaction.get_rating(request.user.id, book_id)
        book["my_rating"] = dict(row) if row else None
        book["my_shelf"] = interaction.shelf_map(request.user.id).get(book_id)
    return _ok(book)


def api_categories(request):
    return _ok(book_model.categories())


def api_tags(request):
    limit = min(60, max(1, _to_int(request.GET.get("limit"), 30) or 30))
    return _ok([{"tag": t, "count": c} for t, c in book_model.all_tags()[:limit]])


def api_similar(request, book_id):
    n = min(12, max(1, _to_int(request.GET.get("n"), 6) or 6))
    return _ok(rec_hybrid.similar_books(book_id, n))


def api_suggest(request):
    kw = (request.GET.get("kw") or "").strip()
    if not kw:
        return _ok([])
    rows = book_model.search(keyword="", sort="score", page=1, page_size=50)[0]
    hits = [r for r in rows if r["title"].startswith(kw) or kw in (r["author"] or "")]
    if len(hits) < 8:
        more, _ = book_model.search(keyword=kw, sort="score", page=1, page_size=8)
        seen = {h["id"] for h in hits}
        hits.extend([m for m in more if m["id"] not in seen])
    return _ok([
        {
            "id": h["id"],
            "title": h["title"],
            "author": h["author"],
            "category": h["category"],
            "cover_hue": h["cover_hue"],
        }
        for h in hits[:8]
    ])


# ---------------------------- 后台管理接口 ----------------------------
@api_admin_required
def api_admin_stats(request):
    by_cat = book_model.categories()
    dist = db.query("SELECT score, COUNT(*) AS c FROM ratings GROUP BY score ORDER BY score")
    recent = db.query(
        """SELECT r.created_at, r.score, u.nickname, b.title
           FROM ratings r JOIN users u ON u.id=r.user_id JOIN books b ON b.id=r.book_id
           ORDER BY r.id DESC LIMIT 15"""
    )
    for row in recent:
        row["time"] = time.strftime("%m-%d %H:%M", time.localtime(row["created_at"]))
    return _ok({
        "runtime": runtime.stats(),
        "by_category": by_cat,
        "score_dist": {str(d["score"]): d["c"] for d in dist},
        "top_rated": book_model.top_rated(10),
        "most_rated": db.query(
            """SELECT b.id, b.title, b.score_count, b.score FROM books b
               ORDER BY b.score_count DESC LIMIT 10"""
        ),
        "recent_ratings": recent,
        "rec_count": db.scalar("SELECT COUNT(*) FROM rec_log"),
    })


@api_admin_required
def api_admin_books(request):
    page = max(1, _to_int(request.GET.get("page"), 1) or 1)
    size = min(50, max(1, _to_int(request.GET.get("size"), 20) or 20))
    rows, total = book_model.search(
        keyword=request.GET.get("kw", ""), page=page, page_size=size
    )
    return _ok({"items": rows, "total": total})


@api_admin_required
def api_admin_add_book(request):
    if request.method != "POST":
        return _fail("不支持的请求方法", status=405, code=405)
    payload = _payload(request)
    title = (str(payload.get("title") or "")).strip()
    if not title:
        return _fail("书名不能为空")
    pub_year = _to_int(payload.get("pub_year"), 0) or 0
    pages = _to_int(payload.get("pages"), 0) or 0
    bid = book_model.add_book(
        title=title,
        author=str(payload.get("author") or "").strip(),
        category=str(payload.get("category") or "未分类").strip(),
        tags=str(payload.get("tags") or "").strip(),
        publisher=str(payload.get("publisher") or "").strip(),
        pub_year=pub_year,
        pages=pages,
        summary=str(payload.get("summary") or "").strip(),
    )
    rec_hybrid.invalidate()
    return _ok({"id": bid}, "添加成功")


@api_admin_required
def api_admin_edit_book(request, book_id):
    if not book_model.get(book_id):
        return _fail("图书不存在", status=404, code=404)
    payload = _payload(request)
    fields = {}
    for key in ("title", "author", "category", "tags", "publisher", "summary"):
        if key in payload:
            fields[key] = str(payload.get(key) or "").strip()
    for key in ("pub_year", "pages"):
        if key in payload:
            fields[key] = _to_int(payload.get(key), 0) or 0
    if not fields:
        return _fail("没有需要修改的字段")
    if "title" in fields and not fields["title"]:
        return _fail("书名不能为空")
    book_model.update_book(book_id, **fields)
    rec_hybrid.invalidate()
    return _ok(book_model.get(book_id), "保存成功")


@api_admin_required
def api_admin_del_book(request, book_id):
    book_model.delete_book(book_id)
    rec_hybrid.invalidate()
    return _ok(None, "已删除")


@api_admin_required
def api_admin_del_user(request, user_id):
    if user_id == request.user.id:
        return _fail("不能删除自己")
    user_model.delete_user(user_id)
    rec_hybrid.invalidate()
    return _ok(None, "已删除用户")


@api_admin_required
def api_admin_evaluate(request):
    from services import evaluate
    top_n = min(20, max(3, _to_int(_input(request, "top_n"), 10) or 10))
    seed = _to_int(_input(request, "seed"), 42) or 42
    t0 = time.time()
    try:
        result = evaluate.run(top_n=top_n, seed=seed)
    except Exception as exc:  # noqa: BLE001
        return _fail("评估失败：%s" % exc)
    result["elapsed"] = round(time.time() - t0, 3)
    if result.get("ok") is False:
        return _fail(result.get("message", "评估失败"), data=result)
    return _ok(result, "评估完成，耗时 %.2f 秒" % result["elapsed"])


@api_admin_required
def api_admin_optimize(request):
    from services import evaluate
    top_n = min(20, max(3, _to_int(_input(request, "top_n"), 10) or 10))
    seed = _to_int(_input(request, "seed"), 42) or 42
    t0 = time.time()
    try:
        result = evaluate.optimize_weights(top_n=top_n, seed=seed)
    except Exception as exc:  # noqa: BLE001
        return _fail("调参失败：%s" % exc)
    result["elapsed"] = round(time.time() - t0, 3)
    if result.get("ok") is False:
        return _fail(result.get("message", "调参失败"), data=result)
    return _ok(
        result, "搜索了 %d 组权重，耗时 %.2f 秒" % (result["grid_size"], result["elapsed"])
    )


@api_admin_required
def api_admin_reclog(request):
    rows = db.query(
        """SELECT r.id, r.created_at, r.algo, r.score, r.reason,
                  u.nickname, b.title
           FROM rec_log r JOIN users u ON u.id=r.user_id JOIN books b ON b.id=r.book_id
           ORDER BY r.id DESC LIMIT 100"""
    )
    for row in rows:
        row["time"] = time.strftime("%m-%d %H:%M:%S", time.localtime(row["created_at"]))
    return _ok(rows)
