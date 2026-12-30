# -*- coding: utf-8 -*-
"""兼容原算法模块的轻量查询接口，底层复用 Django 的数据库连接。

Django ORM 负责模型、迁移、CRUD 与后台管理；推荐算法中的聚合查询通过
 Django connection 执行参数化 SQL，避免为评估实验重复实现聚合逻辑。
"""
from django.db import connection


def init_schema():
    """兼容旧算法测试：Django 版本由迁移负责建表。"""
    return True


def close():
    """兼容旧接口：关闭当前线程的 Django 数据库连接。"""
    connection.close()


def _adapt(sql):
    """原项目使用 qmark 占位符，Django SQLite 调试包装要求 format 占位符。"""
    return sql.replace("?", "%s") if "?" in sql else sql


def _dict_rows(cursor):
    columns = [col[0] for col in cursor.description] if cursor.description else []
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


def query(sql, params=()):
    with connection.cursor() as cursor:
        cursor.execute(_adapt(sql), params)
        return _dict_rows(cursor)


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def scalar(sql, params=(), default=None):
    with connection.cursor() as cursor:
        cursor.execute(_adapt(sql), params)
        row = cursor.fetchone()
        return row[0] if row else default


def execute(sql, params=()):
    with connection.cursor() as cursor:
        cursor.execute(_adapt(sql), params)
        return cursor.lastrowid


def executemany(sql, seq_of_params):
    with connection.cursor() as cursor:
        cursor.executemany(_adapt(sql), seq_of_params)
    return True
