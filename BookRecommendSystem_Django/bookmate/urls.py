# -*- coding: utf-8 -*-
from django.urls import path

from bookmate import api, views


def profile_dispatch(request):
    if request.method == "GET":
        return api.api_profile(request)
    return api.api_profile_update(request)


def admin_book_dispatch(request, book_id):
    if request.method == "DELETE":
        return api.api_admin_del_book(request, book_id)
    return api.api_admin_edit_book(request, book_id)


urlpatterns = [
    # 页面
    path("", views.home, name="home"),
    path("books", views.books_page, name="books"),
    path("book/<int:book_id>", views.book_detail, name="book_detail"),
    path("recommend", views.recommend_page, name="recommend"),
    path("shelf", views.shelf_page, name="shelf"),
    path("profile", views.profile_page, name="profile"),
    path("settings", views.settings_page, name="settings"),
    path("login", views.login_page, name="login"),
    path("register", views.register_page, name="register"),
    path("logout", views.logout_page, name="logout"),
    path("about", views.about_page, name="about"),
    path("admin", views.admin_page, name="admin"),
    path("notfound", views.not_found_page, name="notfound"),

    # 用户与指标接口
    path("api/register", api.api_register, name="api_register"),
    path("api/login", api.api_login, name="api_login"),
    path("api/logout", api.api_logout, name="api_logout"),
    path("api/me", api.api_me, name="api_me"),
    path("api/rate", api.api_rate, name="api_rate"),
    path("api/rate/<int:book_id>", api.api_unrate, name="api_rate_delete"),
    path("api/shelf", api.api_shelf, name="api_shelf"),
    path("api/shelf/<int:book_id>", api.api_shelf_remove, name="api_shelf_delete"),
    path("api/ratings", api.api_my_ratings, name="api_ratings"),
    path("api/profile", profile_dispatch, name="api_profile"),
    path("api/password", api.api_password, name="api_password"),

    # 推荐接口
    path("api/recommend", api.api_recommend, name="api_recommend"),
    path("api/recommend/compare", api.api_compare, name="api_recommend_compare"),
    path("api/recommend/explain/<int:book_id>", api.api_explain, name="api_explain"),
    path("api/recommend/feedback", api.api_feedback, name="api_feedback"),
    path("api/recommend/refresh", api.api_refresh, name="api_refresh"),

    # 图书、搜索与联想
    path("api/books", api.api_books, name="api_books"),
    path("api/book/<int:book_id>", api.api_book, name="api_book"),
    path("api/book/<int:book_id>/similar", api.api_similar, name="api_book_similar"),
    path("api/categories", api.api_categories, name="api_categories"),
    path("api/tags", api.api_tags, name="api_tags"),
    path("api/search/suggest", api.api_suggest, name="api_suggest"),

    # 后台管理接口
    path("api/admin/stats", api.api_admin_stats, name="api_admin_stats"),
    path("api/admin/books", api.api_admin_books, name="api_admin_books"),
    path("api/admin/book", api.api_admin_add_book, name="api_admin_add_book"),
    path("api/admin/book/<int:book_id>", admin_book_dispatch, name="api_admin_book"),
    path("api/admin/user/<int:user_id>", api.api_admin_del_user, name="api_admin_del_user"),
    path("api/admin/evaluate", api.api_admin_evaluate, name="api_admin_evaluate"),
    path("api/admin/optimize", api.api_admin_optimize, name="api_admin_optimize"),
    path("api/admin/reclog", api.api_admin_reclog, name="api_admin_reclog"),
]
