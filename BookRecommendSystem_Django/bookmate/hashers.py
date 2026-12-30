# -*- coding: utf-8 -*-
"""兼容原项目 PBKDF2 十六进制哈希的 Django 密码 hasher。

原项目 BookRecommendSystem 使用：
    hashlib.pbkdf2_hmac("sha256", password, salt, 120000).hex()
并在数据库中分别保存 hash 和 salt。
导入到 Django 后统一存为：
    legacy_pbkdf2_sha256$120000$<salt>$<hex-hash>
新注册用户仍然使用 Django 默认的 PBKDF2PasswordHasher。
"""
import hashlib
import hmac

from django.contrib.auth.hashers import BasePasswordHasher


class LegacyPBKDF2PasswordHasher(BasePasswordHasher):
    algorithm = "legacy_pbkdf2_sha256"
    iterations = 120000

    def encode(self, password, salt, iterations=None):
        iterations = iterations or self.iterations
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations
        ).hex()
        return "%s$%d$%s$%s" % (self.algorithm, iterations, salt, digest)

    def decode(self, encoded):
        algorithm, iterations, salt, hash_value = encoded.split("$", 3)
        if algorithm != self.algorithm:
            raise ValueError("Unsupported password algorithm: %s" % algorithm)
        return {
            "algorithm": algorithm,
            "iterations": int(iterations),
            "salt": salt,
            "hash": hash_value,
        }

    def verify(self, password, encoded):
        decoded = self.decode(encoded)
        expected = self.encode(password, decoded["salt"], decoded["iterations"])
        return hmac.compare_digest(encoded, expected)

    def safe_summary(self, encoded):
        decoded = self.decode(encoded)
        return {
            "algorithm": decoded["algorithm"],
            "iterations": decoded["iterations"],
            "salt": decoded["salt"],
            "hash": decoded["hash"],
        }

    def must_update(self, encoded):
        try:
            iterations = self.decode(encoded)["iterations"]
        except (ValueError, KeyError):
            return True
        return iterations != self.iterations

    def harden_runtime(self, password, encoded):
        return None
