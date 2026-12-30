/* 账号设置页 */
"use strict";

document.addEventListener("DOMContentLoaded", function () {
  var host = $("#tastePick");
  if (host) {
    $$(".chip", host).forEach(function (chip) {
      chip.addEventListener("click", function () {
        chip.classList.toggle("on");
        var picked = $$(".chip.on", host);
        if (picked.length > 8) { chip.classList.remove("on"); toast("最多 8 个标签", "err"); return; }
        $("#pickedCount").textContent = $$(".chip.on", host).length;
      });
    });
  }

  var save = $("#saveProfile");
  if (save) {
    save.addEventListener("click", function () {
      var tags = $$(".chip.on", host).map(function (c) { return c.dataset.tag; }).join(",");
      save.disabled = true;
      api("/api/profile", { method: "PUT", body: { nickname: $("#nickname").value.trim(), taste_tags: tags } })
        .then(function () { toast("资料已保存", "ok"); setTimeout(function () { location.reload(); }, 800); })
        .catch(function (err) { toast(err.message, "err"); save.disabled = false; });
    });
  }

  var pwd = $("#savePwd");
  if (pwd) {
    pwd.addEventListener("click", function () {
      pwd.disabled = true;
      api("/api/password", {
        method: "POST",
        body: { old_password: $("#oldPwd").value, new_password: $("#newPwd").value }
      }).then(function () {
        toast("密码修改成功", "ok");
        $("#oldPwd").value = ""; $("#newPwd").value = "";
        pwd.disabled = false;
      }).catch(function (err) { toast(err.message, "err"); pwd.disabled = false; });
    });
  }
});
