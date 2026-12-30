# -*- coding: utf-8 -*-
"""页面视图：使用 Django 视图 + Jinja2 模板渲染原 BookMate 页面。"""
import json
from functools import wraps

from django.contrib.auth import authenticate
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme

import config
from bookmate import runtime
from bookmate.forms import LoginForm, PasswordForm, ProfileForm, RegisterForm
from repo import book as book_model
from repo import db
from repo import interaction
from repo import user as user_repo
from services import profile as profile_service
from services import rec_cf, rec_content, rec_hybrid


def _errors(form):
    messages = []
    for errors in form.errors.values():
        messages.extend(errors)
    return messages or ["表单校验失败"]


def _active_user(request):
    return request.user if request.user.is_authenticated else {}


def _safe_next(request, value):
    if value and url_has_allowed_host_and_scheme(
        value, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return value
    return "/"


def _page(request, template, active="", **extra):
    context = {"active": active}
    context.update(extra)
    return render(request, template, context)


def _error_page(request, status, title, detail):
    return render(
        request,
        "error.html",
        {"active": "", "status": status, "title": title, "detail": detail, "page_title": title},
        status=status,
    )


def admin_required(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("/login/?next=%s" % request.path)
        if not request.user.is_admin:
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return wrapper


# ----------------------------------------------------------------------
# 首页
# ----------------------------------------------------------------------
def home(request):
    data = {
        "hot": book_model.popular(8),
        "top": book_model.top_rated(8),
        "latest": book_model.latest(4),
        "tag_cloud": [{"tag": t, "cnt": c} for t, c in book_model.all_tags()[:26]],
        "categories": book_model.categories(),
    }
    if request.user.is_authenticated:
        data["for_you"] = rec_hybrid.recommend_for_user(
            request.user.id, n=6, save_log=False
        )
        data["continue_reading"] = interaction.shelf_list(request.user.id, "reading")[:4]
    return _page(request, "home.html", "home", page_title="首页", **data)


# ----------------------------------------------------------------------
# 图书列表 / 搜索
# ----------------------------------------------------------------------
def books_page(request):
    page = max(1, int(request.GET.get("page") or 1))
    keyword = (request.GET.get("kw") or "").strip()
    category = request.GET.get("cat") or ""
    tag = request.GET.get("tag") or ""
    sort = request.GET.get("sort") or "score"
    rows, total = book_model.search(
        keyword=keyword,
        category=category,
        tag=tag,
        sort=sort,
        page=page,
        page_size=config.PAGE_SIZE,
    )
    pages = max(1, (total + config.PAGE_SIZE - 1) // config.PAGE_SIZE)
    my_shelf = interaction.shelf_map(request.user.id) if request.user.is_authenticated else {}
    my_ratings = {}
    if request.user.is_authenticated:
        my_ratings = {
            r["book_id"]: r["score"]
            for r in interaction.user_ratings(request.user.id, 1000)
        }
    return _page(
        request, "books.html", "books",
        books=rows, total=total, page=page, pages=pages,
        keyword=keyword, category=category, tag=tag, sort=sort,
        categories=book_model.categories(),
        my_shelf=my_shelf, my_ratings=my_ratings,
        page_title=(keyword or category or tag or "发现图书"),
    )


def book_detail(request, book_id):
    book = book_model.get(book_id)
    if not book:
        return _error_page(request, 404, "图书不存在", "没有找到这本书")
    book["tag_list"] = [t.strip() for t in (book["tags"] or "").split(",") if t.strip()]
    my_rating = None
    my_shelf = None
    if request.user.is_authenticated:
        row = interaction.get_rating(request.user.id, book_id)
        my_rating = dict(row) if row else None
        my_shelf = interaction.shelf_map(request.user.id).get(book_id)
    return _page(
        request, "book_detail.html", "",
        book=book, my_rating=my_rating, my_shelf=my_shelf,
        dist=interaction.rating_stats(book_id),
        comments=interaction.book_ratings(book_id, 20),
        similar=rec_hybrid.similar_books(book_id, 6),
        same_cat=book_model.search(
            category=book["category"], sort="score", page=1, page_size=5
        )[0],
        page_title=book["title"], extra_js="/static/js/detail.js",
    )


# ----------------------------------------------------------------------
# 推荐页
# ----------------------------------------------------------------------
@login_required
def recommend_page(request):
    n = min(30, max(1, int(request.GET.get("n") or config.REC["top_n"])))
    items = rec_hybrid.recommend_for_user(request.user.id, n=n, save_log=False)
    breakdown = rec_hybrid.algorithm_breakdown(request.user.id, n=5)
    rating_count = db.scalar(
        "SELECT COUNT(*) FROM ratings WHERE user_id = ?", (request.user.id,)
    )
    return _page(
        request, "recommend.html", "recommend",
        items=items, breakdown=breakdown, rating_count=rating_count,
        cold=rating_count < config.REC["cold_start_threshold"],
        weights=breakdown.get("weights", {}),
        page_title="个性化推荐", extra_js="/static/js/recommend.js",
    )


# ----------------------------------------------------------------------
# 我的书架
# ----------------------------------------------------------------------
@login_required
def shelf_page(request):
    status = request.GET.get("status") or "all"
    rows = interaction.shelf_list(
        request.user.id, None if status == "all" else status
    )
    return _page(
        request, "shelf.html", "shelf",
        items=rows, status=status,
        counts=interaction.shelf_counts(request.user.id),
        labels=interaction.SHELF_LABELS, page_title="我的书架",
    )


# ----------------------------------------------------------------------
# 个人画像
# ----------------------------------------------------------------------
@login_required
def profile_page(request):
    data = profile_service.build(request.user.id)
    if not data:
        return redirect("/")
    data["user"]["is_admin"] = 1 if request.user.is_admin else 0
    data["similar_readers"] = interaction.similar_readers(request.user.id, 6)
    data["rec_history"] = profile_service.rec_history(request.user.id, 2)
    data["profile_json"] = json.dumps(data, ensure_ascii=False)
    data["page_title"] = "阅读画像"
    data["extra_js"] = "/static/js/profile.js"
    return _page(request, "profile.html", "profile", **data)


# ----------------------------------------------------------------------
# 账号设置
# ----------------------------------------------------------------------
@login_required
def settings_page(request):
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "password":
            pwd_form = PasswordForm(request.POST, user=request.user)
            profile_form = ProfileForm(initial={
                "nickname": request.user.nickname or request.user.username,
                "taste_tags": request.user.taste_tags,
            })
            if pwd_form.is_valid():
                request.user.set_password(pwd_form.cleaned_data["new_password"])
                request.user.save(update_fields=["password"])
                update_session_auth_hash(request, request.user)
                notice = "密码修改成功"
                pwd_form = PasswordForm(user=request.user)
                profile_errors = []
                password_errors = []
            else:
                notice = ""
                profile_errors = []
                password_errors = _errors(pwd_form)
        else:
            profile_form = ProfileForm(request.POST)
            pwd_form = PasswordForm(user=request.user)
            if profile_form.is_valid():
                user_repo.update_profile(
                    request.user.id,
                    profile_form.cleaned_data["nickname"],
                    profile_form.cleaned_data.get("taste_tags", ""),
                )
                request.user.nickname = profile_form.cleaned_data["nickname"]
                request.user.taste_tags = profile_form.cleaned_data.get("taste_tags", "")
                rec_hybrid.invalidate()
                notice = "资料已保存"
                profile_errors = []
                password_errors = []
            else:
                notice = ""
                profile_errors = _errors(profile_form)
                password_errors = []
    else:
        profile_form = ProfileForm(initial={
            "nickname": request.user.nickname or request.user.username,
            "taste_tags": request.user.taste_tags,
        })
        pwd_form = PasswordForm(user=request.user)
        notice = ""
        profile_errors = []
        password_errors = []
    my_tags = [t for t in (request.user.taste_tags or "").split(",") if t]
    return _page(
        request, "settings.html", "settings",
        taste_options=profile_service.taste_tags_options(),
        my_tags=my_tags,
        profile_form=profile_form, password_form=pwd_form,
        notice=notice, profile_errors=profile_errors,
        password_errors=password_errors,
        page_title="账号设置", extra_js="/static/js/forms.js",
    )


# ----------------------------------------------------------------------
# 登录 / 注册 / 退出
# ----------------------------------------------------------------------
def login_page(request):
    next_url = _safe_next(request, request.POST.get("next") or request.GET.get("next"))
    if request.user.is_authenticated:
        return redirect(next_url)
    errors = []
    if request.method == "POST":
        form = LoginForm(request.POST)
        if form.is_valid():
            auth_login(request, form.user)
            return redirect(next_url)
        errors = _errors(form)
    else:
        form = LoginForm()
    return _page(
        request, "login.html", "login",
        form=form, errors=errors, notice="",
        next_url=next_url, demo=config.DEMO_USER,
        page_title="登录", extra_js="/static/js/forms.js",
    )


def register_page(request):
    if request.user.is_authenticated:
        return redirect("/")
    errors = []
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            uid = form.save()
            user = authenticate(
                request,
                username=form.cleaned_data["username"],
                password=form.cleaned_data["password"],
            )
            if user is not None:
                auth_login(request, user)
            return redirect("/recommend")
        errors = _errors(form)
    else:
        form = RegisterForm()
    return _page(
        request, "register.html", "register",
        form=form, errors=errors,
        taste_options=profile_service.taste_tags_options(),
        page_title="注册", extra_js="/static/js/forms.js",
    )


def logout_page(request):
    auth_logout(request)
    return redirect("/")


# ----------------------------------------------------------------------
# 算法说明 / 后台 / 错误页
# ----------------------------------------------------------------------
def about_page(request):
    return _page(
        request, "about.html", "about", page_title="算法说明",
        weights=config.REC,
        content_stats=rec_content.index.stats(),
        cf_stats=rec_cf.stats(),
    )


@admin_required
def admin_page(request):
    users = db.query(
        """SELECT u.id, u.username, u.nickname, u.is_admin, u.taste_tags,
                  (SELECT COUNT(*) FROM ratings r WHERE r.user_id=u.id) AS rc
           FROM users u ORDER BY u.id LIMIT 50"""
    )
    return _page(
        request, "admin.html", "admin",
        runtime=runtime.stats(),
        users=users,
        books=book_model.search(sort="new", page=1, page_size=20)[0],
        categories=book_model.categories(),
        page_title="后台管理", extra_js="/static/js/admin.js",
    )


def not_found_page(request, exception=None):
    return _error_page(request, 404, "页面走丢了", "请检查地址是否正确")


# 统一把 Page 级 404 传到模板；请求异常时仍返回 404 状态码
def not_found_handler(request, exception=None):
    return not_found_page(request, exception)
