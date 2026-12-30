# BookMate（Django）IIS 部署步骤

> 环境：Windows Server / Windows 10+，IIS 已安装 CGI 功能；Python 使用 `D:\mydjango\.venv`。
> 本开发机未安装 IIS，以下配置无法在本机实际启动 IIS 验证，需在目标服务器执行。

## 1. 启用 IIS 与 CGI

以管理员身份打开 PowerShell：

```powershell
Enable-WindowsOptionalFeature -Online -FeatureName IIS-WebServerRole -All
Enable-WindowsOptionalFeature -Online -FeatureName IIS-CGI -All
```

## 2. 安装项目依赖与 wfastcgi

```powershell
cd F:\作业\BookRecommendSystem_Django
D:\mydjango\.venv\Scripts\python.exe -m pip install -r requirements.txt
D:\mydjango\.venv\Scripts\python.exe -m pip install -r requirements-iis.txt
D:\mydjango\.venv\Scripts\python.exe manage.py collectstatic --noinput
```

安装 wfastcgi 后执行 `wfastcgi-enable`，用其输出中的 `scriptProcessor` 替换 `deploy\web.config` 中对应值；将 `deploy\web.config` 复制到项目根目录。

```powershell
D:\mydjango\.venv\Scripts\wfastcgi-enable.exe
Copy-Item .\deploy\web.config .\web.config
```

`web.config` 的 appSettings 已设置：

- `WSGI_HANDLER = bookmate_project.wsgi.application`
- `PYTHONPATH = F:\作业\BookRecommendSystem_Django`
- `DJANGO_SETTINGS_MODULE = bookmate_project.settings`

## 3. 创建 IIS 站点

1. 新建应用程序池 `BookMatePool`，.NET CLR 版本设为“无托管代码”，托管管道模式为“集成”。
2. 新建网站 `BookMate`，物理路径指向 `F:\作业\BookRecommendSystem_Django`，端口例如 `8080`，应用程序池选择 `BookMatePool`。
3. 给应用程序池标识（`IIS AppPool\BookMatePool`）与 `IIS_IUSRS` 授予项目目录读取权限，至少包含项目根目录、`data`、`static`、`staticfiles`。
4. 浏览器访问 `http://服务器地址:8080/`。

## 4. 静态资源说明

- 开发与演示：`STATICFILES_DIRS` 指向 `static/`，`runserver` 自动提供 `/static/`。
- 生产：执行 `collectstatic` 后，静态文件汇总至 `staticfiles/`；项目已启用 WhiteNoise 中间件，Django 进程可直接提供 `/static/`，无需依赖开发服务器。
- 若要让 IIS 的静态文件模块直接提供静态资源，可在 IIS 中把 `static` 虚拟目录映射到 `staticfiles`，并确保 `static` 路径优先由静态文件处理程序处理。

## 5. 常见问题

- **500.0 错误**：检查 `web.config` 的 Python 路径、`wfastcgi.py` 路径与 `PYTHONPATH` 是否为当前机器实际路径；查看 IIS 详细错误与 `wfastcgi` 日志。
- **静态资源 404**：确认已执行 `collectstatic`，并检查 IIS 对 `staticfiles` 目录的读取权限及虚拟目录配置。
- **无法登录旧账号**：确认 `settings.PASSWORD_HASHERS` 包含 `bookmate.hashers.LegacyPBKDF2PasswordHasher`，且数据由 `manage.py import_legacy` 导入。
- **页面显示但后台 403**：`/admin` 为业务后台（需要 `is_admin`），Django 自带后台为 `/django-admin/`（需要 superuser）。
