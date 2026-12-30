# -*- coding: utf-8 -*-
"""用户数据访问（Django ORM 版本）。"""
import time
import zlib

from bookmate.models import User

_COLORS = ["#5b8def", "#e2725b", "#3aa981", "#9b6dd6", "#e0a33e", "#4fa9c9", "#d16ba5"]


def _dict(u):
    if not u:
        return None
    return {
        "id": u.id,
        "username": u.username,
        "nickname": u.nickname or u.username,
        "avatar_color": u.avatar_color,
        "taste_tags": u.taste_tags,
        "is_admin": 1 if u.is_admin else 0,
        "created_at": u.created_at,
        "email": u.email,
        "is_staff": 1 if u.is_staff else 0,
    }


def get_by_id(user_id):
    return _dict(User.objects.filter(id=user_id).first())


def get_by_username(username):
    return _dict(User.objects.filter(username=username).first())


def exists(username):
    return User.objects.filter(username=username).exists()


def create(username, password, nickname="", taste_tags="", is_admin=0, email=""):
    color = _COLORS[zlib.crc32(username.encode("utf-8")) % len(_COLORS)]
    u = User(
        username=username,
        nickname=nickname or username,
        avatar_color=color,
        taste_tags=taste_tags,
        is_admin=bool(is_admin),
        is_staff=bool(is_admin),
        created_at=int(time.time()),
        email=email or "",
    )
    u.set_password(password)
    u.save()
    return u.id


def update_password(user_id, new_password):
    u = User.objects.get(id=user_id)
    u.set_password(new_password)
    u.save(update_fields=["password"])


def update_profile(user_id, nickname=None, taste_tags=None):
    data = {}
    if nickname is not None:
        data["nickname"] = nickname
    if taste_tags is not None:
        data["taste_tags"] = taste_tags
    if not data:
        return False
    User.objects.filter(id=user_id).update(**data)
    return True


def list_all(limit=200):
    rows = []
    for u in User.objects.order_by("id")[:limit]:
        d = _dict(u)
        d["rating_count"] = u.ratings.count()
        agg = u.ratings.aggregate(__import__("django.db.models", fromlist=["Avg"]).Avg("score"))
        d["avg_score"] = round(agg["score__avg"] or 0, 2)
        rows.append(d)
    return rows


def delete_user(user_id):
    User.objects.filter(id=user_id).delete()


def public_view(row):
    if not row:
        return None
    row = dict(row)
    row.pop("password_hash", None)
    row.pop("salt", None)
    row.pop("password", None)
    return row
