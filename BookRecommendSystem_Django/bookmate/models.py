# -*- coding: utf-8 -*-
"""BookMate Django 数据模型。

所有表名沿用原项目（users/books/ratings/shelf/rec_log），
但数据访问统一由 Django ORM 与迁移系统管理。
"""
from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """BookMate 用户：继承 Django 用户体系，保留原项目的业务字段。"""

    nickname = models.CharField("昵称", max_length=50, blank=True, default="")
    avatar_color = models.CharField("头像颜色", max_length=20, default="#5b8def")
    taste_tags = models.TextField("口味标签", blank=True, default="")
    is_admin = models.BooleanField("业务管理员", default=False)
    created_at = models.IntegerField("创建时间戳", default=0)

    class Meta:
        db_table = "users"
        verbose_name = "用户"
        verbose_name_plural = "用户"

    def __str__(self):
        return self.nickname or self.username


class Book(models.Model):
    title = models.CharField("书名", max_length=200)
    author = models.CharField("作者", max_length=100, blank=True, default="")
    category = models.CharField("分类", max_length=50, default="未分类")
    tags = models.TextField("标签", blank=True, default="")
    publisher = models.CharField("出版社", max_length=120, blank=True, default="")
    pub_year = models.IntegerField("出版年", default=0)
    pages = models.IntegerField("页数", default=0)
    summary = models.TextField("内容简介", blank=True, default="")
    score = models.FloatField("平均分", default=0.0)
    score_count = models.IntegerField("评分人数", default=0)
    cover_hue = models.IntegerField("封面色相", default=210)
    created_at = models.IntegerField("创建时间戳", default=0)

    class Meta:
        db_table = "books"
        verbose_name = "图书"
        verbose_name_plural = "图书"
        indexes = [
            models.Index(fields=["title"], name="idx_book_title"),
            models.Index(fields=["category"], name="idx_book_category"),
            models.Index(fields=["pub_year"], name="idx_book_year"),
        ]

    def __str__(self):
        return self.title

    @property
    def tag_list(self):
        return [t.strip() for t in (self.tags or "").split(",") if t.strip()]


class Rating(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, db_column="user_id", related_name="ratings"
    )
    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, db_column="book_id", related_name="ratings"
    )
    score = models.PositiveSmallIntegerField("评分", default=5)
    comment = models.TextField("短评", blank=True, default="")
    created_at = models.IntegerField("时间戳", default=0)

    class Meta:
        db_table = "ratings"
        verbose_name = "评分"
        verbose_name_plural = "评分"
        constraints = [
            models.UniqueConstraint(fields=["user", "book"], name="uniq_rating_user_book"),
        ]
        indexes = [
            models.Index(fields=["book"], name="idx_rating_book"),
            models.Index(fields=["user"], name="idx_rating_user"),
        ]

    def __str__(self):
        return f"{self.user_id}->{self.book_id}:{self.score}"


class Shelf(models.Model):
    STATUS_CHOICES = [
        ("want", "想读"),
        ("reading", "在读"),
        ("done", "读过"),
        ("skip", "不感兴趣"),
    ]
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, db_column="user_id", related_name="shelf"
    )
    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, db_column="book_id", related_name="shelf"
    )
    status = models.CharField("状态", max_length=16, choices=STATUS_CHOICES, default="want")
    created_at = models.IntegerField("时间戳", default=0)

    class Meta:
        db_table = "shelf"
        verbose_name = "书架"
        verbose_name_plural = "书架"
        constraints = [
            models.UniqueConstraint(fields=["user", "book"], name="uniq_shelf_user_book"),
        ]
        indexes = [
            models.Index(fields=["user", "status"], name="idx_shelf_user_status"),
        ]

    def __str__(self):
        return f"{self.user_id}->{self.book_id}:{self.status}"


class RecLog(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, db_column="user_id", related_name="rec_logs"
    )
    algo = models.CharField("算法", max_length=30, default="hybrid")
    book = models.ForeignKey(
        Book, on_delete=models.CASCADE, db_column="book_id", related_name="rec_logs"
    )
    score = models.FloatField("推荐得分", default=0.0)
    reason = models.TextField("推荐理由", blank=True, default="")
    created_at = models.IntegerField("时间戳", default=0)

    class Meta:
        db_table = "rec_log"
        verbose_name = "推荐日志"
        verbose_name_plural = "推荐日志"
        indexes = [
            models.Index(fields=["user", "created_at"], name="idx_reclog_user"),
        ]

    def __str__(self):
        return f"{self.user_id}/{self.algo}/{self.book_id}"
