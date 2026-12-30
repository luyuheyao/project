# -*- coding: utf-8 -*-
"""Jinja2 自定义过滤器：保留原项目模板的星级、百分比进度条显示。"""
import jinja2


def stars_filter(score):
    try:
        score = float(score or 0)
    except (TypeError, ValueError):
        score = 0.0
    full = int(score)
    half = 1 if score - full >= 0.5 else 0
    return "★" * full + ("☆" if half else "") + "☆" * (5 - full - half)


def w100_filter(value):
    try:
        return round(max(0.0, min(1.0, float(value))) * 100, 1)
    except (TypeError, ValueError):
        return 0.0


def environment(**options):
    """Django Jinja2 后端的环境工厂：注册全局函数与原项目过滤器。"""
    env = jinja2.Environment(**options)
    env.globals.update(len=len)
    env.filters.update(stars=stars_filter, w100=w100_filter)
    return env
