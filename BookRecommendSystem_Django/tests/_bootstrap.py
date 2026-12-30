# -*- coding: utf-8 -*-
"""测试公共引导：把项目根目录加进 sys.path，并提供一个极简的断言/统计工具。

没有 pytest 也能跑：python tests/test_xxx.py
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.chdir(ROOT)

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bookmate_project.settings")
import django

django.setup()

PASS, FAIL = [], []


def check(name, cond, detail=""):
    if cond:
        PASS.append(name)
        print("  ✓ %s" % name)
    else:
        FAIL.append((name, detail))
        print("  ✗ %s   %s" % (name, detail))
    return bool(cond)


def close(name, a, b, eps=1e-9):
    return check(name, abs(a - b) <= eps, "得到 %r，期望 %r" % (a, b))


def section(title):
    print("\n【%s】" % title)


def report(suite):
    print("\n" + "-" * 58)
    print("%s：通过 %d 项，失败 %d 项" % (suite, len(PASS), len(FAIL)))
    for name, detail in FAIL:
        print("  失败 -> %s：%s" % (name, detail))
    print("-" * 58)
    return 1 if FAIL else 0


def guarded(func):
    def wrapper(*a, **kw):
        try:
            return func(*a, **kw)
        except Exception:                        # noqa: BLE001
            FAIL.append((func.__name__, "抛出异常"))
            print("  ✗ %s 抛出异常：" % func.__name__)
            traceback.print_exc()
    return wrapper
