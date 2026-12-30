# -*- coding: utf-8 -*-
"""把原项目 legacy/library.db 的演示数据导入 Django 数据库。

用法：python manage.py import_legacy
会先清空 BookMate 相关表（不触碰 Django auth/session 表之外的内容），
再按原 id 导入用户、图书、评分、书架、推荐日志。
"""
import datetime
import sqlite3
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from bookmate.models import Book, Rating, RecLog, Shelf, User


class Command(BaseCommand):
    help = "从 legacy/library.db 导入 BookMate 演示数据"

    def handle(self, *args, **options):
        src = Path(settings.BASE_DIR) / "legacy" / "library.db"
        if not src.exists():
            raise CommandError("找不到 legacy/library.db，请先保留原项目数据库")
        conn = sqlite3.connect(str(src))
        conn.row_factory = sqlite3.Row

        with transaction.atomic():
            RecLog.objects.all().delete()
            Shelf.objects.all().delete()
            Rating.objects.all().delete()
            Book.objects.all().delete()
            User.objects.all().delete()

            users = []
            for r in conn.execute("SELECT * FROM users ORDER BY id"):
                created = int(r["created_at"] or 0)
                pwd = ""
                if r["password_hash"] and r["salt"]:
                    # 兼容原项目 PBKDF2 哈希格式，导入后原密码仍可用
                    pwd = "legacy_pbkdf2_sha256$120000$%s$%s" % (r["salt"], r["password_hash"])
                users.append(User(
                    id=r["id"], username=r["username"], password=pwd,
                    nickname=r["nickname"] or r["username"],
                    avatar_color=r["avatar_color"] or "#5b8def",
                    taste_tags=r["taste_tags"] or "",
                    is_admin=bool(r["is_admin"]), is_staff=bool(r["is_admin"]),
                    is_superuser=bool(r["is_admin"]), is_active=True,
                    created_at=created,
                    date_joined=datetime.datetime.fromtimestamp(created) if created else datetime.datetime.now(),
                ))
            User.objects.bulk_create(users)

            books = []
            for r in conn.execute("SELECT * FROM books ORDER BY id"):
                books.append(Book(
                    id=r["id"], title=r["title"], author=r["author"] or "",
                    category=r["category"] or "未分类", tags=r["tags"] or "",
                    publisher=r["publisher"] or "", pub_year=int(r["pub_year"] or 0),
                    pages=int(r["pages"] or 0), summary=r["summary"] or "",
                    score=float(r["score"] or 0), score_count=int(r["score_count"] or 0),
                    cover_hue=int(r["cover_hue"] or 210), created_at=int(r["created_at"] or 0),
                ))
            Book.objects.bulk_create(books)

            ratings = []
            for r in conn.execute("SELECT * FROM ratings ORDER BY id"):
                ratings.append(Rating(
                    id=r["id"], user_id=r["user_id"], book_id=r["book_id"],
                    score=int(r["score"] or 0), comment=r["comment"] or "",
                    created_at=int(r["created_at"] or 0),
                ))
            Rating.objects.bulk_create(ratings)

            shelf = []
            for r in conn.execute("SELECT * FROM shelf ORDER BY id"):
                shelf.append(Shelf(
                    id=r["id"], user_id=r["user_id"], book_id=r["book_id"],
                    status=r["status"] or "want", created_at=int(r["created_at"] or 0),
                ))
            Shelf.objects.bulk_create(shelf)

            recs = []
            for r in conn.execute("SELECT * FROM rec_log ORDER BY id"):
                recs.append(RecLog(
                    id=r["id"], user_id=r["user_id"], algo=r["algo"] or "hybrid",
                    book_id=r["book_id"], score=float(r["score"] or 0),
                    reason=r["reason"] or "", created_at=int(r["created_at"] or 0),
                ))
            RecLog.objects.bulk_create(recs)

        conn.close()
        self.stdout.write(self.style.SUCCESS(
            "导入完成：用户 %d、图书 %d、评分 %d、书架 %d、推荐日志 %d" % (
                len(users), len(books), len(ratings), len(shelf), len(recs)
            )
        ))
