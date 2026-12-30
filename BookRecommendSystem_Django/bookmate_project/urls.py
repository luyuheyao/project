# -*- coding: utf-8 -*-
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    # Django 自带后台管理（模型数据的增删改查、用户/权限管理）
    path("django-admin/", admin.site.urls),
    # BookMate 业务页面与 JSON API
    path("", include("bookmate.urls")),
]

handler404 = "bookmate.views.not_found_handler"
