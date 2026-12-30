/* 图书详情页交互：评分、书架、算法解释 */
"use strict";

document.addEventListener("DOMContentLoaded", function () {
  initStars();
  initSubmit();
  initShelfMenu();
  initExplain();
});

/* ---------- 星级评分控件 ---------- */
function initStars() {
  var box = $("#starInput");
  if (!box) { return; }
  var stars = $$("span", box);
  var current = Number(box.dataset.cur || 0);
  paint(current);

  function paint(n) {
    stars.forEach(function (s) { s.classList.toggle("on", Number(s.dataset.v) <= n); });
  }
  stars.forEach(function (s) {
    s.addEventListener("mouseenter", function () { paint(Number(s.dataset.v)); });
    s.addEventListener("click", function () {
      current = Number(s.dataset.v);
      box.dataset.value = current;
      paint(current);
      $("#myScoreLabel").textContent = "已选 " + current + " 星，点「提交评分」保存";
    });
  });
  box.addEventListener("mouseleave", function () { paint(current); });
}

function initSubmit() {
  var btn = $("#submitRate");
  if (!btn) { return; }
  btn.addEventListener("click", function () {
    var box = $("#starInput");
    var score = Number(box.dataset.value || box.dataset.cur || 0);
    if (!score) { toast("请先点一下星星选择分数", "err"); return; }
    btn.disabled = true;
    api("/api/rate", {
      method: "POST",
      body: { book_id: Number(box.dataset.book), score: score, comment: $("#commentInput").value }
    }).then(function () {
      toast("评分成功，推荐模型已更新", "ok");
      box.dataset.cur = score;
      $("#myScoreLabel").textContent = "已打 " + score + " 星，点击星星可修改";
      setTimeout(function () { location.reload(); }, 900);
    }).catch(function (err) {
      toast(err.message, "err");
      btn.disabled = false;
    });
  });

  var cancel = $("#cancelRate");
  if (cancel) {
    cancel.addEventListener("click", function () {
      api("/api/rate/" + $("#starInput").dataset.book, { method: "DELETE" })
        .then(function () { toast("已撤销评分", "ok"); setTimeout(function () { location.reload(); }, 700); })
        .catch(function (err) { toast(err.message, "err"); });
    });
  }
}

/* ---------- 书架下拉 ---------- */
var SHELF_OPTIONS = [["want", "📖 想读"], ["reading", "📚 在读"], ["done", "✅ 读过"], ["skip", "🚫 不感兴趣"]];

function initShelfMenu() {
  var btn = $(".js-shelf-lg");
  if (!btn) { return; }
  var cur = btn.dataset.cur;
  if (cur) { btn.textContent = "已在书架 · 点击修改"; }

  btn.addEventListener("click", function () {
    var old = $("#shelfMenu");
    if (old) { old.remove(); return; }
    var menu = document.createElement("div");
    menu.id = "shelfMenu";
    menu.className = "chips";
    menu.style.marginTop = "8px";
    menu.innerHTML = SHELF_OPTIONS.map(function (o) {
      return '<span class="chip' + (o[0] === cur ? " active" : "") + '" data-s="' + o[0] + '">' + o[1] + "</span>";
    }).join("");
    btn.parentNode.appendChild(menu);
    $$(".chip", menu).forEach(function (chip) {
      chip.addEventListener("click", function () {
        api("/api/shelf", { method: "POST", body: { book_id: Number(btn.dataset.id), status: chip.dataset.s } })
          .then(function () {
            cur = chip.dataset.s;
            btn.dataset.cur = cur;
            btn.textContent = "已在书架 · 点击修改";
            toast("已更新书架状态", "ok");
            menu.remove();
          }).catch(function (err) {
            if (String(err.message) !== "unauthorized") { toast(err.message, "err"); }
          });
      });
    });
  });
}

/* ---------- 为什么推荐这本书 ---------- */
function initExplain() {
  var btn = $("#explainBtn");
  if (!btn) { return; }
  btn.addEventListener("click", function () {
    var box = $("#explainResult");
    box.innerHTML = "计算中…";
    api("/api/recommend/explain/" + btn.dataset.id).then(function (d) {
      var s = d.signals, ev = d.evidence;
      var w = s.weights;
      var rows = [
        ["内容相似度 TF-IDF", s.content, w.content, ""],
        ["协同过滤 ItemCF", s.itemcf, w.itemcf, "cf"],
        ["热度（贝叶斯平均）", s.popularity, w.pop, "pop"]
      ];
      var html = '<div style="margin-bottom:10px"><b style="color:var(--ink);font-size:13px">三路信号得分（均已归一化到 0~1）</b></div>';
      rows.forEach(function (r) {
        html += '<div class="signal ' + r[3] + '"><span style="width:150px">' + r[0] + "</span>" +
          '<span class="track"><i style="width:' + Math.round(r[1] * 100) + '%"></i></span>' +
          "<span>" + r[1] + " × 权重 " + r[2] + "</span></div>";
      });
      html += '<div class="mt-s" style="font-size:13px">加权融合后的最终得分：<b>' + s.final + "</b></div>";

      if (ev.similar_because && ev.similar_because.length) {
        html += '<div class="mt"><b style="font-size:13px">协同过滤证据链</b><div class="small muted">';
        ev.similar_because.forEach(function (x) {
          html += "你给《" + escapeHtml(x.title) + "》打过分，它与本书的物品相似度为 " + x.sim + "<br>";
        });
        html += "</div></div>";
      }
      if (ev.shared_tags && ev.shared_tags.length) {
        html += '<div class="mt"><b style="font-size:13px">内容匹配标签</b><div class="tag-row">' +
          ev.shared_tags.map(function (t) { return '<span class="tag">' + escapeHtml(t) + "</span>"; }).join("") + "</div></div>";
      }
      if (ev.matched_terms && ev.matched_terms.length) {
        html += '<div class="mt"><b style="font-size:13px">TF-IDF 共同特征词</b><div class="small muted">' +
          ev.matched_terms.map(escapeHtml).join(" / ") + "</div></div>";
      }
      box.innerHTML = html;
    }).catch(function (err) { box.innerHTML = "出错了：" + escapeHtml(err.message); });
  });
}
