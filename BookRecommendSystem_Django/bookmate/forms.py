# -*- coding: utf-8 -*-
"""Django 表单：登录、注册、个人资料、修改密码。"""
import re

from django import forms
from django.contrib.auth import authenticate

from bookmate.models import User
from repo import user as user_repo

USERNAME_RE = re.compile(r"^[A-Za-z0-9_\u4e00-\u9fa5]{3,20}$")


class LoginForm(forms.Form):
    username = forms.CharField(
        label="用户名",
        widget=forms.TextInput(attrs={"class": "input", "placeholder": "请输入用户名", "autocomplete": "username"}),
    )
    password = forms.CharField(
        label="密码",
        widget=forms.PasswordInput(attrs={"class": "input", "placeholder": "请输入密码", "autocomplete": "current-password"}),
    )

    def clean(self):
        cleaned = super().clean()
        username = cleaned.get("username")
        password = cleaned.get("password")
        if username and password:
            self.user = authenticate(username=username, password=password)
            if self.user is None:
                raise forms.ValidationError("用户名或密码错误")
        return cleaned


class RegisterForm(forms.Form):
    username = forms.CharField(
        label="用户名",
        max_length=20,
        widget=forms.TextInput(attrs={"class": "input", "placeholder": "例如：xiaolu2026", "style": "width:100%"}),
    )
    nickname = forms.CharField(
        label="昵称", required=False, max_length=20,
        widget=forms.TextInput(attrs={"class": "input", "placeholder": "显示在短评和推荐页", "style": "width:100%"}),
    )
    password = forms.CharField(
        label="密码", min_length=6, max_length=128,
        widget=forms.PasswordInput(attrs={"class": "input", "style": "width:100%"}),
    )
    password2 = forms.CharField(
        label="确认密码",
        widget=forms.PasswordInput(attrs={"class": "input", "style": "width:100%"}),
    )
    taste_tags = forms.CharField(label="口味标签", required=False, widget=forms.HiddenInput())

    def clean_username(self):
        username = (self.cleaned_data.get("username") or "").strip()
        if not USERNAME_RE.match(username):
            raise forms.ValidationError("用户名需为 3~20 位中文、字母、数字或下划线")
        if User.objects.filter(username=username).exists():
            raise forms.ValidationError("该用户名已被注册")
        return username

    def clean_taste_tags(self):
        raw = (self.cleaned_data.get("taste_tags") or "").replace("，", ",")
        tags = [t.strip() for t in raw.split(",") if t.strip()]
        return ",".join(dict.fromkeys(tags))[:200]

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "两次输入的密码不一致")
        return cleaned

    def save(self):
        data = self.cleaned_data
        return user_repo.create(
            data["username"], data["password"], data.get("nickname", ""),
            data.get("taste_tags", ""), email="",
        )


class ProfileForm(forms.Form):
    nickname = forms.CharField(
        label="昵称", max_length=20,
        widget=forms.TextInput(attrs={"class": "input", "style": "width:100%", "maxlength": "20"}),
    )
    taste_tags = forms.CharField(label="口味标签", required=False, widget=forms.HiddenInput())

    def clean_nickname(self):
        nickname = (self.cleaned_data.get("nickname") or "").strip()
        if not nickname:
            raise forms.ValidationError("昵称不能为空")
        return nickname

    def clean_taste_tags(self):
        raw = (self.cleaned_data.get("taste_tags") or "").replace("，", ",")
        tags = [t.strip() for t in raw.split(",") if t.strip()]
        return ",".join(list(dict.fromkeys(tags))[:8])


class PasswordForm(forms.Form):
    old_password = forms.CharField(
        label="原密码", widget=forms.PasswordInput(attrs={"class": "input", "style": "width:100%"})
    )
    new_password = forms.CharField(
        label="新密码", min_length=6,
        widget=forms.PasswordInput(attrs={"class": "input", "style": "width:100%"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_old_password(self):
        old = self.cleaned_data.get("old_password") or ""
        if self.user is None or not self.user.check_password(old):
            raise forms.ValidationError("原密码不正确")
        return old
