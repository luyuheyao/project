/* 推荐页：换一批（前端局部刷新，不整页重载） */
"use strict";

document.addEventListener("DOMContentLoaded", function () {
  var btn = $("#refreshRec");
  if (!btn) { return; }
  btn.addEventListener("click", function () {
    btn.disabled = true;
    btn.textContent = "重新计算中…";
    api("/api/recommend/refresh", { method: "POST" }).then(function (data) {
      var grid = $("#recGrid");
      if (!grid) { location.reload(); return; }
      grid.innerHTML = (data.items || []).map(cardHtml).join("");
      grid.innerHTML += "";
      bindShelfButtons(grid);
      bindQuickRate(grid);
      bindSkipButtons(grid);
      toast("已重新生成 " + (data.items || []).length + " 条推荐", "ok");
      btn.disabled = false;
      btn.textContent = "↻ 换一批";
    }).catch(function (err) {
      toast(err.message, "err");
      btn.disabled = false;
      btn.textContent = "↻ 换一批";
    });
  });
});

function cardHtml(it) {
  var tags = (it.reason_tags || []).map(function (t) {
    return '<span class="tag gray">' + escapeHtml(t) + "</span>";
  }).join("");
  var s = it.signals || {};
  return '<div class="rec-card" data-id="' + it.id + '">' +
    '<span class="algo-badge ' + escapeHtml(it.algo) + '">' + escapeHtml(it.algo) + "</span>" +
    '<div class="rec-cover"><a href="/book/' + it.id + '">' +
    '<div class="cover" style="--hue:' + it.cover_hue + '">' +
    '<span class="cover-badge">' + escapeHtml(it.category) + "</span>" +
    '<div class="cover-title">' + escapeHtml(it.title) + "</div>" +
    '<div class="cover-author">' + escapeHtml(it.author) + "</div></div></a></div>" +
    '<div class="rec-body">' +
    '<a class="rec-title" href="/book/' + it.id + '">' + escapeHtml(it.title) + "</a>" +
    '<div class="book-author">' + escapeHtml(it.author) + "</div>" +
    '<div class="book-meta"><span class="score-num">' + (Number(it.score) || 0).toFixed(1) + "</span>" +
    '<span class="stars">' + starText(it.score) + "</span>" +
    '<span class="muted">' + (it.score_count || 0) + '人评</span>' +
    '<span class="pill blue" style="margin-left:auto">匹配度 ' + it.match_score + "</span></div>" +
    '<div class="rec-reason"><span class="i">💡</span><span>' + escapeHtml(it.reason) + "</span></div>" +
    '<div class="rec-tags">' + tags + "</div>" +
    signalRow("内容", s.content, "") + signalRow("协同", s.itemcf, "cf") + signalRow("热度", s.pop, "pop") +
    '<div class="rec-actions">' +
    '<button class="btn btn-sm btn-primary js-quick-rate" data-id="' + it.id + '">打分</button>' +
    '<button class="btn btn-sm btn-ghost js-shelf" data-id="' + it.id + '">想读</button>' +
    '<button class="btn btn-sm btn-ghost js-skip" data-id="' + it.id + '">不感兴趣</button>' +
    '<a class="btn btn-sm btn-ghost" href="/book/' + it.id + '">详情</a></div></div></div>';
}

function signalRow(label, value, cls) {
  var v = Number(value) || 0;
  return '<div class="signal ' + cls + '"><span style="width:56px">' + label + "</span>" +
    '<span class="track"><i style="width:' + Math.round(v * 100) + '%"></i></span><span>' + v + "</span></div>";
}
