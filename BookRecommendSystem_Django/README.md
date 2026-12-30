# BookMate 个性化图书推荐系统（Django 版）

本项目是原 BookMate 课程的 Django 重构版本：保留原有推荐算法、页面视觉与静态资源，使用 Django 的数据模型与迁移、视图、模板、表单、URL 配置、Admin 后台与静态资源体系重新组织。

## 技术栈

- Python 3.12 / Django 6.1.1
- Django ORM + SQLite（`data/db.sqlite3`）
- Django 模板引擎（Django Admin）与 Jinja2（网站页面，沿用原模板语法）
- Django Forms 表单校验
- Django Auth 认证体系 + 自定义 LegacyPBKDF2 兼容原项目密码哈希
- Django Admin 地址：`/django-admin/`；原业务后台地址：`/admin`
- WhiteNoise 提供静态资源生产模式服务

## 目录结构

```text
bookmate_project/        Django 工程配置（settings/urls/wsgi/asgi）
bookmate/                业务 app
  models.py              用户、图书、评分、书架、推荐日志模型
  forms.py               登录、注册、资料、改密表单
  views.py               页面视图
  api.py                 JSON API 视图
  urls.py                页面与接口路由
  admin.py               Django Admin 配置
  management/commands/import_legacy.py
  tests.py               Django 自动化测试
repo/                    面向推荐算法的 ORM/查询适配层
services/                推荐算法、画像与离线评估服务
templates/               页面模板
static/                  原始 CSS / JS / 图片资源
staticfiles/             collectstatic 生成的生产静态目录
data/db.sqlite3          Django 数据库
legacy/library.db        原项目数据库备份（用于导入）
docs/                    报告数据与截图
deploy/                  IIS 部署配置与说明
tests/                   原有分词、推荐算法测试（已适配 Django 初始化）
```

## 本地运行

```powershell
cd F:\作业\BookRecommendSystem_Django
D:\mydjango\.venv\Scripts\python.exe manage.py migrate
D:\mydjango\.venv\Scripts\python.exe manage.py import_legacy
D:\mydjango\.venv\Scripts\python.exe manage.py collectstatic --noinput
D:\mydjango\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
```

也可以直接双击 `启动.bat`（优先使用 `D:\mydjango\.venv` 中的 Python）。

演示账号：

- `demo / 123456`（已有评分，可直接查看个性化推荐）
- `admin / admin123`（管理员，可访问自定义 `/admin` 与 `/django-admin/`）
- 原项目其他演示账号密码均为 `123456`

## 路由说明

页面：`/`、`/books`、`/book/<id>`、`/recommend`、`/shelf`、`/profile`、`/settings`、`/login`、`/register`、`/logout`、`/about`、`/admin`。

接口：`/api/books`、`/api/rate`、`/api/shelf`、`/api/recommend`、`/api/recommend/explain/<id>`、`/api/recommend/feedback`、`/api/profile`、`/api/admin/*` 等，成功时返回统一结构 `{"code": 0, "message": "...", "data": ...}`。

## 密码兼容

原项目使用 `hashlib.pbkdf2_hmac('sha256', password, salt, 120000).hex()` 保存密码。Django 默认 PBKDF2 哈希采用 base64 编码，因此项目新增 `bookmate.hashers.LegacyPBKDF2PasswordHasher`，在 `settings.PASSWORD_HASHERS` 中同时启用标准 hasher 与兼容 hasher，旧账号可直接登录，新注册用户使用 Django 标准哈希。

## 测试

```powershell
D:\mydjango\.venv\Scripts\python.exe manage.py test bookmate -v 1
D:\mydjango\.venv\Scripts\python.exe -X utf8 tests\test_tokenizer.py
D:\mydjango\.venv\Scripts\python.exe -X utf8 tests\test_recommender.py
```

或双击 `运行测试.bat`。当前测试覆盖模型与约束、旧密码兼容、表单校验、注册/登录/退出、页面权限、评分/书架/推荐/资料接口、管理员接口权限和 CRUD、Django Admin 注册与页面；算法测试覆盖分词、TF-IDF、协同过滤、混合推荐约束、冷启动与离线评估。

## 离线评估

```powershell
D:\mydjango\.venv\Scripts\python.exe services\evaluate.py
```

评估使用留出法，对热门榜、内容推荐、ItemCF、UserCF、混合推荐五种策略进行 Top-10 对比，并提供混合权重网格搜索。原始报告实验口径见 `docs/report_data.json`（24 位用户、152 本图书、533 条评分）；当前演示数据库因测试与演示账号累计，计数会略有增加，评估结果会随之小幅变化。

## IIS 部署

见 `deploy/IIS部署步骤.md` 与 `deploy/web.config`。部署前执行：

```powershell
D:\mydjango\.venv\Scripts\python.exe -m pip install -r requirements-iis.txt
D:\mydjango\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

注意：当前开发机未安装 IIS，因此未在本机实际创建 IIS 站点；配置文件与步骤已给出，供在安装 IIS 的 Windows 服务器上执行。
