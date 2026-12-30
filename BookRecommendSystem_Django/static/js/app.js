/* =========================================================
   BookMate · 全站公共脚本
   原生 JavaScript，无 jQuery / 无框架
   ========================================================= */
"use strict";

var $ = function (sel, root) { return (root || document).querySelector(sel); };
var $$ = function (sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); };

/* ---------- Django CSRF ---------- */
function getCookie(name) {
  var m = document.cookie.match(new RegExp("(?:^|; )" + name + "=([^;]*)"));
  return m ? decodeURIComponent(m[1]) : "";
}

/* ---------- 统一的接口请求 ---------- */
function api(url, options) {
  var opt = options || {};
  var method = (opt.method || "GET").toUpperCase();
  var init = {
    method: method,
    headers: { "X-Requested-With": "XMLHttpRequest" },
    credentials: "same-origin"
  };
  if (method !== "GET" && method !== "HEAD" && method !== "OPTIONS") {
    init.headers["X-CSRFToken"] = getCookie("csrftoken");
  }
  if (opt.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opt.body);
  }
  return fetch(url, init).then(function (res) {
    return res.json().catch(function () {
      throw new Error("服务器返回了非 JSON 内容（HTTP " + res.status + "）");
    }).then(function (data) {
      if (res.status === 401 || data.code === 401) {
        toast(data.message || "请先登录", "err");
        setTimeout(function () { location.href = "/login?next=" + encodeURIComponent(location.pathname); }, 900);
        throw new Error("unauthorized");
      }
      if (data.code !== 0) { throw new Error(data.message || "请求失败"); }
      return data.data;
    });
  });
}

/* ---------- 轻提示 ---------- */
function toast(msg, type) {
  var host = $("#toastHost");
  if (!host) { return; }
  var el = document.createElement("div");
  el.className = "toast " + (type || "");
  el.textContent = msg;
  host.appendChild(el);
  setTimeout(function () {
    el.style.transition = "opacity .3s, transform .3s";
    el.style.opacity = "0";
    el.style.transform = "translateX(20px)";
    setTimeout(function () { el.remove(); }, 320);
  }, 2400);
}

/* ---------- 工具 ---------- */
function escapeHtml(str) {
  return String(str === null || str === undefined ? "" : str)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}
function starText(score) {
  var full = Math.max(0, Math.min(5, Math.round(Number(score) || 0)));
  return "★★★★★".slice(0, full) + "☆☆☆☆☆".slice(0, 5 - full);
}
function debounce(fn, wait) {
  var timer = null;
  return function () {
    var args = arguments, self = this;
    clearTimeout(timer);
    timer = setTimeout(function () { fn.apply(self, args); }, wait || 250);
  };
}
function needLogin() {
  location.href = "/login?next=" + encodeURIComponent(location.pathname + location.search);
}

/* ---------- 顶部用户下拉 ---------- */
function initDropdown() {
  var dd = $("#userDropdown");
  if (!dd) { return; }
  dd.addEventListener("click", function (e) {
    if (e.target.tagName === "A") { return; }
    e.stopPropagation();
    dd.classList.toggle("open");
  });
  document.addEventListener("click", function () { dd.classList.remove("open"); });
}

/* ---------- 搜索联想 ---------- */
function initSearch() {
  var input = $("#searchInput"), box = $("#suggestBox");
  if (!input || !box) { return; }
  var load = debounce(function () {
    var kw = input.value.trim();
    if (kw.length < 1) { box.classList.add("hide"); box.innerHTML = ""; return; }
    api("/api/search/suggest?kw=" + encodeURIComponent(kw)).then(function (list) {
      if (!list || !list.length) { box.classList.add("hide"); box.innerHTML = ""; return; }
      box.innerHTML = list.map(function (b) {
        return '<a href="/book/' + b.id + '">' +
          '<span class="mini-cover" style="--hue:' + b.cover_hue + '"></span>' +
          '<span style="flex:1;min-width:0"><span style="display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">' +
          escapeHtml(b.title) + '</span><span class="small muted">' + escapeHtml(b.author) +
          " · " + escapeHtml(b.category) + "</span></span></a>";
      }).join("");
      box.classList.remove("hide");
    }).catch(function () { box.classList.add("hide"); });
  }, 220);

  input.addEventListener("input", load);
  input.addEventListener("focus", load);
  document.addEventListener("click", function (e) {
    if (!box.contains(e.target) && e.target !== input) { box.classList.add("hide"); }
  });
}

/* ---------- 全站"加入书架"按钮 ---------- */
function bindShelfButtons(root) {
  $$(".js-shelf", root).forEach(function (btn) {
    if (btn.dataset.bound) { return; }
    btn.dataset.bound = "1";
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      var id = btn.dataset.id;
      api("/api/shelf", { method: "POST", body: { book_id: Number(id), status: "want" } })
        .then(function (data) {
          toast(data && data.message ? "已加入想读" : "已加入想读", "ok");
          btn.textContent = "✓ 想读";
          btn.classList.remove("btn-ghost");
          btn.disabled = true;
        })
        .catch(function (err) {
          if (String(err.message) === "unauthorized") { return; }
          if (/登录/.test(err.message)) { needLogin(); return; }
          toast(err.message, "err");
        });
    });
  });
}

/* ---------- 推荐卡片里的"快速打分" ---------- */
function bindQuickRate(root) {
  $$(".js-quick-rate", root).forEach(function (btn) {
    if (btn.dataset.bound) { return; }
    btn.dataset.bound = "1";
    btn.addEventListener("click", function () {
      if (btn.dataset.mode === "pick") { return; }
      btn.dataset.mode = "pick";
      var wrap = document.createElement("span");
      wrap.className = "star-input";
      wrap.style.fontSize = "22px";
      wrap.innerHTML = "<span data-v='1'>★</span><span data-v='2'>★</span><span data-v='3'>★</span>" +
                       "<span data-v='4'>★</span><span data-v='5'>★</span>";
      btn.replaceWith(wrap);
      $$("span", wrap).forEach(function (star) {
        star.addEventListener("mouseenter", function () {
          $$("span", wrap).forEach(function (s2) {
            s2.classList.toggle("on", Number(s2.dataset.v) <= Number(star.dataset.v));
          });
        });
        star.addEventListener("click", function () {
          var score = Number(star.dataset.v);
          api("/api/rate", { method: "POST", body: { book_id: Number(btn.dataset.id), score: score } })
            .then(function () {
              toast("已打 " + score + " 星，推荐会更准", "ok");
              var label = document.createElement("span");
              label.className = "stars";
              label.style.fontSize = "18px";
              label.textContent = starText(score) + "  我的评分";
              wrap.replaceWith(label);
              var card = wrap.closest(".rec-card");
              if (card) {
                card.style.transition = "opacity .35s";
                card.style.opacity = ".35";
                setTimeout(function () { card.remove(); }, 1200);
              }
            })
            .catch(function (err) { toast(err.message, "err"); });
        });
      });
      wrap.addEventListener("mouseleave", function () {
        $$("span", wrap).forEach(function (s2) { s2.classList.remove("on"); });
      });
    });
  });
}

/* ---------- 推荐卡片"不感兴趣" ---------- */
function bindSkipButtons(root) {
  $$(".js-skip", root).forEach(function (btn) {
    if (btn.dataset.bound) { return; }
    btn.dataset.bound = "1";
    btn.addEventListener("click", function () {
      api("/api/recommend/feedback", {
        method: "POST", body: { book_id: Number(btn.dataset.id), action: "skip" }
      }).then(function () {
        toast("好的，以后少推这类书", "ok");
        var card = btn.closest(".rec-card");
        if (card) {
          card.style.transition = "opacity .3s, transform .3s";
          card.style.opacity = "0";
          card.style.transform = "translateX(14px)";
          setTimeout(function () { card.remove(); }, 320);
        }
      }).catch(function (err) { toast(err.message, "err"); });
    });
  });
}

/* ---------- 启动 ---------- */
document.addEventListener("DOMContentLoaded", function () {
  initDropdown();
  initSearch();
  bindShelfButtons(document);
  bindQuickRate(document);
  bindSkipButtons(document);
});
