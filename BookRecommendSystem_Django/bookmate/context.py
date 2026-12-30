# -*- coding: utf-8 -*-
"""Jinja2 模板上下文：公共用户、站点统计、导航和 CSRF 隐藏域。"""
from django.middleware.csrf import get_token
from django.utils.safestring import mark_safe

from repo import book as book_model
from repo import db


def site_context(request):
    user = request.user if getattr(request, "user", None) and request.user.is_authenticated else {}
    return {
        "user": user,
        "nav_categories": book_model.categories()[:8],
        "site": {
            "books": book_model.count(),
            "users": db.scalar("SELECT COUNT(*) FROM users"),
            "ratings": db.scalar("SELECT COUNT(*) FROM ratings"),
            "categories": db.scalar("SELECT COUNT(DISTINCT category) FROM books"),
        },
        "csrf_input": mark_safe(
            '<input type="hidden" name="csrfmiddlewaretoken" value="%s">' % get_token(request)
        ),
    }
