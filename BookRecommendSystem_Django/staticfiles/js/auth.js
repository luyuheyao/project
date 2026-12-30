/* 登录 / 注册页交互 */
"use strict";

document.addEventListener("DOMContentLoaded", function () {
  initTagPicker();
  initDemoChips();

  var loginBtn = $("#loginBtn");
  if (loginBtn) {
    var doLogin = function () {
      var u = $("#username").value.trim(), p = $("#password").value;
      if (!u || !p) { return showErr("请填写用户名和密码"); }
      loginBtn.disabled = true;
      loginBtn.textContent = "登录中…";
      api("/api/login", { method: "POST", body: { username: u, password: p } })
        .then(function () {
          var next = ($("#nextUrl") || {}).value || "/";
          location.href = next && next !== "/login" ? next : "/";
        })
        .catch(function (err) {
          showErr(err.message);
          loginBtn.disabled = false;
          loginBtn.textContent = "登 录";
        });
    };
    loginBtn.addEventListener("click", doLogin);
    $("#password").addEventListener("keydown", function (e) { if (e.key === "Enter") { doLogin(); } });
  }

  var regBtn = $("#registerBtn");
  if (regBtn) {
    regBtn.addEventListener("click", function () {
      var u = $("#username").value.trim();
      var p = $("#password").value, p2 = $("#password2").value;
      if (!u) { return showErr("请填写用户名"); }
      if (p.length < 6) { return showErr("密码至少 6 位"); }
      if (p !== p2) { return showErr("两次输入的密码不一致"); }
      regBtn.disabled = true;
      regBtn.textContent = "注册中…";
      api("/api/register", {
        method: "POST",
        body: {
          username: u, password: p,
          nickname: $("#nickname").value.trim(),
          taste_tags: pickedTags().join(",")
        }
      }).then(function () {
        location.href = "/recommend";
      }).catch(function (err) {
        showErr(err.message);
        regBtn.disabled = false;
        regBtn.textContent = "注册并开始";
      });
    });
  }
});

function showErr(msg) {
  var box = $("#alert");
  if (!box) { return; }
  box.textContent = msg;
  box.classList.add("show");
  setTimeout(function () { box.classList.remove("show"); }, 3500);
}

function initTagPicker() {
  var host = $("#tastePick");
  if (!host) { return; }
  $$(".chip", host).forEach(function (chip) {
    chip.addEventListener("click", function () {
      if (chip.classList.contains("on")) {
        chip.classList.remove("on");
      } else {
        if (pickedTags().length >= 6) { toast("最多选 6 个标签", "err"); return; }
        chip.classList.add("on");
      }
      var cnt = $("#pickedCount");
      if (cnt) { cnt.textContent = pickedTags().length; }
    });
  });
}

function pickedTags() {
  var host = $("#tastePick");
  if (!host) { return []; }
  return $$(".chip.on", host).map(function (c) { return c.dataset.tag; });
}

function initDemoChips() {
  $$(".js-demo").forEach(function (chip) {
    chip.addEventListener("click", function () {
      $("#username").value = chip.dataset.u;
      $("#password").value = chip.dataset.p;
      toast("已填入 " + chip.dataset.u + " 的账号，点登录即可", "ok");
    });
  });
}
