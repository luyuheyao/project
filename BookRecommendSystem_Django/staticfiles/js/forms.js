/* =========================================================
   BookMate · 登录/注册/账号设置表单交互
   表单提交由 Django 处理，本文件只负责演示账号填入与口味标签选择
   ========================================================= */
"use strict";

function initTastePicker(pickerSel, inputSel, limit) {
  var picker = $(pickerSel);
  var input = $(inputSel);
  if (!picker || !input) { return; }
  limit = Number(picker.dataset.limit || limit);

  function selected() {
    return $$(".chip.on", picker).map(function (el) { return el.dataset.tag; });
  }
  function sync() {
    var tags = selected();
    input.value = tags.join(",");
    var count = $("#pickedCount");
    if (count) { count.textContent = tags.length; }
  }
  function mark(tags) {
    $$(".chip", picker).forEach(function (el) {
      el.classList.toggle("on", tags.indexOf(el.dataset.tag) >= 0);
    });
    sync();
  }
  var initial = (input.value || "").split(",").map(function (s) { return s.trim(); })
    .filter(function (s) { return s; });
  mark(initial);

  picker.addEventListener("click", function (e) {
    var chip = e.target.closest(".chip");
    if (!chip) { return; }
    var on = chip.classList.contains("on");
    if (!on && selected().length >= limit) {
      toast("最多选择 " + limit + " 个标签", "err");
      return;
    }
    chip.classList.toggle("on", !on);
    sync();
  });
}

document.addEventListener("DOMContentLoaded", function () {
  /* 登录页演示账号点击填入 */
  $$(".js-demo").forEach(function (el) {
    el.addEventListener("click", function () {
      var u = $("#id_username"), p = $("#id_password");
      if (u) { u.value = el.dataset.u; }
      if (p) { p.value = el.dataset.p; }
      if (u) { u.focus(); }
    });
  });

  initTastePicker("#tastePick", "#id_taste_tags", 6);
});
