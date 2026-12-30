# -*- coding: utf-8 -*-
"""一键运行算法测试与 Django 自动化测试：python tests/run_all.py"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SUITES = ["test_tokenizer.py", "test_recommender.py"]


def main():
    results = []
    for name in SUITES:
        path = os.path.join(HERE, name)
        print("\n" + "=" * 60)
        print("运行 %s" % name)
        print("=" * 60)
        proc = subprocess.run([sys.executable, "-X", "utf8", path], cwd=ROOT)
        results.append((name, proc.returncode))

    print("\n" + "=" * 60)
    print("运行 Django 测试 (python manage.py test bookmate)")
    print("=" * 60)
    proc = subprocess.run([sys.executable, "manage.py", "test", "bookmate", "-v", "1"], cwd=ROOT)
    results.append(("Django test bookmate", proc.returncode))

    print("\n" + "=" * 60)
    print("测试汇总")
    print("=" * 60)
    failed = 0
    for name, code in results:
        print("  %-32s %s" % (name, "通过" if code == 0 else "失败"))
        failed += 1 if code else 0
    print("-" * 60)
    print("  共 %d 个测试套件，%d 个失败" % (len(results), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
