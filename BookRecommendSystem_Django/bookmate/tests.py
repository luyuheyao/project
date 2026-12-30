# -*- coding: utf-8 -*-
"""Django 版本 BookMate 的自动化测试。"""
import json
import time

from django.contrib import admin
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from bookmate.forms import LoginForm, PasswordForm, ProfileForm, RegisterForm
from bookmate.hashers import LegacyPBKDF2PasswordHasher
from bookmate.models import Book, Rating, RecLog, Shelf

User = get_user_model()


class BaseDataTestCase(TestCase):
    def setUp(self):
        self.demo = User.objects.create_user(
            username="demo", password="123456", nickname="演示用户",
            taste_tags="科幻,计算机", is_admin=False,
        )
        self.admin = User.objects.create_superuser(
            username="admin", email="", password="admin123",
        )
        self.admin.is_admin = True
        self.admin.save(update_fields=["is_admin"])
        self.user = User.objects.create_user(
            username="reader", password="reader123", nickname="读者",
            taste_tags="科幻,历史",
        )
        self.books = [
            Book.objects.create(title="三体", author="刘慈欣", category="科幻",
                                tags="科幻,中文,经典", summary="地球往事", score=5, score_count=1),
            Book.objects.create(title="球状闪电", author="刘慈欣", category="科幻",
                                tags="科幻,物理", summary="量子世界", score=4.5, score_count=1),
            Book.objects.create(title="明朝那些事儿", author="当年明月", category="历史",
                                tags="历史,中国", summary="明史", score=4.0, score_count=1),
            Book.objects.create(title="JavaScript高级程序设计", author="Nicholas C. Zakas",
                                category="计算机", tags="JavaScript,前端,计算机",
                                summary="前端开发", score=0, score_count=0),
            Book.objects.create(title="算法导论", author="Thomas H. Cormen", category="计算机",
                                tags="算法,计算机", summary="算法基础", score=0, score_count=0),
        ]
        Rating.objects.create(user=self.demo, book=self.books[0], score=5, comment="神作")
        Rating.objects.create(user=self.demo, book=self.books[1], score=4, comment="不错")
        Rating.objects.create(user=self.user, book=self.books[0], score=5)
        Shelf.objects.create(user=self.demo, book=self.books[2], status="want")


class ModelAndFormTests(BaseDataTestCase):
    def test_models_and_unique_constraints(self):
        self.assertEqual(str(self.books[0]), "三体")
        self.assertEqual(self.books[0].tag_list, ["科幻", "中文", "经典"])
        self.assertEqual(len(User.objects.all()), 3)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Rating.objects.create(user=self.demo, book=self.books[0], score=3)

    def test_cascade_delete(self):
        uid = self.user.id
        self.user.delete()
        self.assertFalse(User.objects.filter(id=uid).exists())
        self.assertFalse(Rating.objects.filter(user_id=uid).exists())

    def test_legacy_pbkdf2_hasher(self):
        hasher = LegacyPBKDF2PasswordHasher()
        encoded = hasher.encode("123456", "salt123")
        self.assertTrue(encoded.startswith("legacy_pbkdf2_sha256$120000$salt123$"))
        self.assertTrue(hasher.verify("123456", encoded))
        self.assertFalse(hasher.verify("bad-password", encoded))

    def test_login_form(self):
        self.assertTrue(LoginForm({"username": "demo", "password": "123456"}).is_valid())
        self.assertFalse(LoginForm({"username": "demo", "password": "wrong"}).is_valid())

    def test_register_form_validation_and_save(self):
        bad = RegisterForm({"username": "a!", "password": "123456", "password2": "123456"})
        self.assertFalse(bad.is_valid())
        mismatch = RegisterForm({"username": "new_user", "password": "123456", "password2": "654321"})
        self.assertFalse(mismatch.is_valid())
        good = RegisterForm({
            "username": "new_user", "nickname": "新用户",
            "password": "123456", "password2": "123456",
            "taste_tags": "科幻，计算机,科幻",
        })
        self.assertTrue(good.is_valid(), good.errors)
        uid = good.save()
        u = User.objects.get(id=uid)
        self.assertTrue(u.check_password("123456"))
        self.assertEqual(u.taste_tags, "科幻,计算机")

    def test_profile_and_password_forms(self):
        pform = ProfileForm({"nickname": "新昵称", "taste_tags": "科幻,历史"})
        self.assertTrue(pform.is_valid())
        self.assertFalse(ProfileForm({"nickname": "   "}).is_valid())
        self.assertTrue(PasswordForm({"old_password": "123456", "new_password": "654321"},
                                     user=self.demo).is_valid())
        self.assertFalse(PasswordForm({"old_password": "wrong", "new_password": "654321"},
                                      user=self.demo).is_valid())


class PublicPageTests(BaseDataTestCase):
    def test_public_pages(self):
        for name in ["home", "books", "book_detail", "about", "login", "register"]:
            url = reverse(name, args=[self.books[0].id] if name == "book_detail" else None)
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, name)

    def test_anonymous_redirects_and_admin_forbidden(self):
        resp = self.client.get(reverse("recommend"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login?next=", resp["Location"])
        self.assertEqual(self.client.get(reverse("admin")).status_code, 302)
        self.client.force_login(self.demo)
        self.assertEqual(self.client.get(reverse("admin")).status_code, 403)

    def test_login_logout_and_register_pages(self):
        resp = self.client.post(reverse("login"), {
            "username": "demo", "password": "123456", "next": "/recommend",
        })
        self.assertRedirects(resp, "/recommend")
        self.assertEqual(self.client.get(reverse("recommend")).status_code, 200)
        self.client.logout()
        resp = self.client.post(reverse("register"), {
            "username": "fresh_user", "password": "fresh123", "password2": "fresh123",
        })
        self.assertRedirects(resp, "/recommend")
        self.assertTrue(User.objects.filter(username="fresh_user").exists())
        self.assertEqual(self.client.get(reverse("logout")).status_code, 302)

    def test_books_search_and_detail(self):
        resp = self.client.get(reverse("books"), {"q": "三体"})
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "三体")
        resp = self.client.get(reverse("book_detail", args=[self.books[0].id]))
        self.assertContains(resp, "刘慈欣")

    def test_404(self):
        resp = self.client.get("/does-not-exist")
        self.assertEqual(resp.status_code, 404)


class ApiTests(BaseDataTestCase):
    def setUp(self):
        super().setUp()
        self.client.force_login(self.demo)

    def _json_post(self, url, payload):
        return self.client.post(url, data=json.dumps(payload), content_type="application/json")

    def test_auth_required_apis(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("api_me")).status_code, 401)
        self.assertEqual(self.client.post(reverse("api_rate"), {"book_id": 1, "score": 5}).status_code, 401)

    def test_api_register_login_me(self):
        self.client.logout()
        resp = self._json_post(reverse("api_register"), {
            "username": "api_user", "password": "api123", "password2": "api123",
            "taste_tags": "科幻",
        })
        self.assertEqual(resp.json()["code"], 0)
        resp = self._json_post(reverse("api_login"), {"username": "api_user", "password": "api123"})
        self.assertEqual(resp.json()["code"], 0)
        self.assertEqual(self.client.get(reverse("api_me")).json()["data"]["username"], "api_user")

    def test_books_categories_tags_suggest(self):
        self.assertEqual(self.client.get(reverse("api_books"), {"q": "三体"}).json()["code"], 0)
        categories = [x["category"] for x in self.client.get(reverse("api_categories")).json()["data"]]
        self.assertIn("科幻", categories)
        tags = [x["tag"] for x in self.client.get(reverse("api_tags")).json()["data"]]
        self.assertIn("科幻", tags)
        self.assertEqual(self.client.get(reverse("api_suggest"), {"q": "三"}).status_code, 200)

    def test_rate_upsert_delete_and_shelf(self):
        resp = self._json_post(reverse("api_rate"), {"book_id": self.books[3].id, "score": 4, "comment": "good"})
        self.assertEqual(resp.json()["code"], 0)
        self.assertTrue(Rating.objects.filter(user=self.demo, book=self.books[3], score=4).exists())
        self.assertEqual(self.client.delete(reverse("api_rate_delete", args=[self.books[3].id])).json()["code"], 0)
        resp = self._json_post(reverse("api_shelf"), {"book_id": self.books[4].id, "status": "reading"})
        self.assertEqual(resp.json()["code"], 0)
        data = self.client.get(reverse("api_shelf")).json()["data"]
        self.assertTrue(any(x["id"] == self.books[4].id for x in data["items"]))
        self.assertEqual(self.client.delete(reverse("api_shelf_delete", args=[self.books[4].id])).json()["code"], 0)

    def test_recommend_compare_explain_feedback(self):
        resp = self.client.get(reverse("api_recommend"), {"n": 5})
        self.assertEqual(resp.json()["code"], 0)
        self.assertEqual(self.client.get(reverse("api_recommend_compare")).json()["code"], 0)
        self.assertEqual(self.client.get(reverse("api_explain", args=[self.books[0].id])).json()["code"], 0)
        resp = self._json_post(reverse("api_feedback"), {"book_id": self.books[3].id, "action": "skip"})
        self.assertEqual(resp.json()["code"], 0)
        resp = self._json_post(reverse("api_feedback"), {"book_id": self.books[3].id, "action": "undo"})
        self.assertEqual(resp.json()["code"], 0)
        self.assertEqual(self._json_post(reverse("api_refresh"), {}).json()["code"], 0)

    def test_profile_and_password_api(self):
        resp = self._json_post(reverse("api_profile"), {"nickname": "更新读者", "taste_tags": "科幻,历史"})
        self.assertEqual(resp.json()["code"], 0)
        self.demo.refresh_from_db()
        self.assertEqual(self.demo.nickname, "更新读者")
        resp = self._json_post(reverse("api_password"), {
            "old_password": "123456", "new_password": "newpass1",
        })
        self.assertEqual(resp.json()["code"], 0)
        self.demo.refresh_from_db()
        self.assertTrue(self.demo.check_password("newpass1"))

    def test_admin_api_permission_and_crud(self):
        self.assertEqual(self.client.get(reverse("api_admin_stats")).status_code, 403)
        self.client.force_login(self.admin)
        stats = self.client.get(reverse("api_admin_stats")).json()
        self.assertEqual(stats["code"], 0)
        resp = self._json_post(reverse("api_admin_add_book"), {"title": "测试图书", "category": "测试"})
        self.assertEqual(resp.json()["code"], 0)
        bid = resp.json()["data"]["id"]
        resp = self._json_post(reverse("api_admin_book", args=[bid]), {"title": "测试图书2"})
        self.assertEqual(resp.json()["code"], 0)
        self.assertEqual(self.client.delete(reverse("api_admin_book", args=[bid])).json()["code"], 0)
        self.assertFalse(Book.objects.filter(id=bid).exists())


class AdminTests(BaseDataTestCase):
    def test_all_models_registered(self):
        for model in [User, Book, Rating, Shelf, RecLog]:
            self.assertIn(model, admin.site._registry)

    def test_custom_and_django_admin_pages(self):
        self.client.force_login(self.demo)
        self.assertEqual(self.client.get(reverse("admin")).status_code, 403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("admin")).status_code, 200)
        self.assertEqual(self.client.get("/django-admin/").status_code, 200)
        for name in ["Book", "User", "Rating", "Shelf", "RecLog"]:
            page = "/django-admin/bookmate/%s/" % name.lower()
            self.assertEqual(self.client.get(page).status_code, 200, page)

    def test_not_found_handler(self):
        resp = self.client.get(reverse("notfound"))
        self.assertEqual(resp.status_code, 404)
