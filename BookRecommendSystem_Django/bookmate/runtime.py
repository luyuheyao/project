# -*- coding: utf-8 -*-
"""运行状态统计：供后台页面展示。"""
import os
import platform
import sqlite3
import time

from repo import db

START_TIME = time.time()
REQUEST_COUNT = 0


def bump():
    global REQUEST_COUNT
    REQUEST_COUNT += 1


def stats():
    return {
        "books": db.scalar("SELECT COUNT(*) FROM books") or 0,
        "users": db.scalar("SELECT COUNT(*) FROM users") or 0,
        "ratings": db.scalar("SELECT COUNT(*) FROM ratings") or 0,
        "requests": REQUEST_COUNT,
        "uptime_seconds": int(time.time() - START_TIME),
        "sqlite": sqlite3.sqlite_version,
        "python": platform.python_version(),
        "pid": os.getpid(),
    }
