# -*- coding: utf-8 -*-
"""
全局配置模块
--------------
把项目里所有"可能会改的参数"集中放在这里，方便调试和部署。
"""
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")
DEBUG_TEMPLATES = True              # 开发阶段模板不缓存
STATIC_DIR = os.path.join(BASE_DIR, "static")
DB_PATH = os.path.join(DATA_DIR, "library.db")

# ---------- 服务器 ----------
HOST = "127.0.0.1"
PORT = 8000

# ---------- 会话 ----------
SECRET_KEY = "bookmate-2026-course-design"
SESSION_COOKIE = "bm_sid"
SESSION_TTL = 7 * 24 * 3600          # 会话有效期：7 天

# ---------- 日志 ----------
ACCESS_LOG = True                   # 打印每条访问日志（跑测试时可关掉）

# ---------- 分页 ----------
PAGE_SIZE = 12

# ---------- 推荐算法参数 ----------
REC = {
    # 混合推荐中三种算法的权重（相加为 1）
    # 这组权重不是拍脑袋定的：由 services/evaluate.py 的 optimize_weights()
    # 在留出集上网格搜索 43 组组合得到（详见课程设计报告的"调参实验"一节）。
    # 搜索到的 F1 最优解是 (0.8, 0.2, 0.0)，但它把热度信号完全丢掉；
    # 这里选 (0.6, 0.2, 0.2)：F1 只比最优低 0.003，却保留了热度信号，
    # 换来更高的类目多样性（0.267 vs 0.243）和对新书/稀疏用户的鲁棒性。
    "w_content": 0.60,              # 基于内容（TF-IDF + 余弦相似度）
    "w_itemcf": 0.20,               # 基于物品的协同过滤
    "w_pop": 0.20,                  # 热门度（贝叶斯平均，缓解冷启动 / 数据稀疏）

    "candidate_pool": 400,          # 粗排候选池大小
    "top_n": 12,                    # 最终推荐条数
    "recent_n": 10,                 # 取用户最近交互的多少本书作为"兴趣种子"
    "sim_k": 15,                    # 每本书保留最相似的前 k 本

    "min_rate_count": 1,            # 参与协同过滤的书至少要有几条评分
    "cold_start_threshold": 3,      # 用户评分少于该值 -> 判定为冷启动，走热门+内容
}

# ---------- 演示账号 ----------
DEMO_USER = {"username": "demo", "password": "123456"}
