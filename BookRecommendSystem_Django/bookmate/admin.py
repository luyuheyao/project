# -*- coding: utf-8 -*-
"""Django Admin 后台注册：用户、图书、评分、书架、推荐日志。"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from bookmate.models import Book, Rating, RecLog, Shelf, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("id", "username", "nickname", "is_admin", "is_staff", "created_at")
    list_filter = ("is_admin", "is_staff", "is_active")
    search_fields = ("username", "nickname", "taste_tags")
    fieldsets = BaseUserAdmin.fieldsets + (
        ("BookMate 扩展", {"fields": ("nickname", "avatar_color", "taste_tags", "is_admin", "created_at")}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ("BookMate 扩展", {"fields": ("nickname", "taste_tags", "is_admin")}),
    )


@admin.register(Book)
class BookAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "author", "category", "score", "score_count", "pub_year")
    list_filter = ("category",)
    search_fields = ("title", "author", "tags", "summary")
    list_per_page = 30


@admin.register(Rating)
class RatingAdmin(admin.ModelAdmin):
    list_display = ("id", "user_id", "book", "score", "created_at")
    list_filter = ("score",)
    search_fields = ("user__username", "book__title", "comment")


@admin.register(Shelf)
class ShelfAdmin(admin.ModelAdmin):
    list_display = ("id", "user_id", "book", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("user__username", "book__title")


@admin.register(RecLog)
class RecLogAdmin(admin.ModelAdmin):
    list_display = ("id", "user_id", "algo", "book", "score", "created_at")
    list_filter = ("algo",)
    search_fields = ("user__username", "book__title", "reason")
