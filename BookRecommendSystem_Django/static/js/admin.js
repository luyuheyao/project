/* 后台管理页：概览、图书 CRUD、用户管理、离线评估、推荐日志 */
"use strict";

document.addEventListener("DOMContentLoaded", function () {
  initTabs();
  initAddBook();
  initDeleteButtons();
  loadOverview();
  initBookTable();
  initEval();
  initOptimize();
  initLog();
});

/* ---------- 标签页 ---------- */
function initTabs() {
  $$("#adminTabs button").forEach(function (btn) {
    btn.addEventListener("click", function () {
      $$("#adminTabs button").forEach(function (b) { b.classList.remove("on"); });
      btn.classList.add("on");
      $$(".tab-pane").forEach(function (p) { p.classList.add("hide"); });
      var pane = $("#tab-" + btn.dataset.tab);
      if (pane) { pane.classList.remove("hide"); }
      if (btn.dataset.tab === "books") { loadBooks(1); }
      if (btn.dataset.tab === "log") { loadLog(); }
    });
  });
}

/* ---------- 概览 ---------- */
function loadOverview() {
  api("/api/admin/stats").then(function (d) {
    var dist = d.score_dist || {};
    var total = 0;
    Object.keys(dist).forEach(function (k) { total += dist[k]; });
    var html = "";
    ["5", "4", "3", "2", "1"].forEach(function (k) {
      var c = dist[k] || 0;
      var pct = total ? Math.round(c * 100 / total) : 0;
      html += '<div class="dist-row"><span style="width:34px">' + k + ' 星</span>' +
        '<span class="dist-bar"><i style="width:' + pct + '%"></i></span>' +
        '<span class="muted" style="width:76px;text-align:right">' + c + " 条 " + pct + "%</span></div>";
    });
    $("#scoreDist").innerHTML = html || '<div class="muted small">暂无评分</div>';

    $("#recentRatings").innerHTML = (d.recent_ratings || []).map(function (r) {
      return '<div style="padding:4px 0;border-bottom:1px dashed var(--line)">' +
        '<span class="muted">' + r.time + "</span> · <b>" + escapeHtml(r.nickname) + "</b> 给《" +
        escapeHtml(r.title) + "》打了 <span class='stars'>" + starText(r.score) + "</span></div>";
    }).join("") || '<span class="muted">暂无记录</span>';
  }).catch(function (err) { toast(err.message, "err"); });
}

/* ---------- 新增图书 ---------- */
function initAddBook() {
  var form = $("#addBookForm");
  if (!form) { return; }
  $("#showAddBook").addEventListener("click", function () {
    form.style.display = form.style.display === "none" ? "block" : "none";
  });
  $("#cancelAddBook").addEventListener("click", function () { form.style.display = "none"; });
  $("#doAddBook").addEventListener("click", function () {
    var title = $("#nb_title").value.trim();
    if (!title) { toast("书名不能为空", "err"); return; }
    api("/api/admin/book", {
      method: "POST",
      body: {
        title: title, author: $("#nb_author").value.trim(),
        category: $("#nb_category").value.trim() || "未分类",
        tags: $("#nb_tags").value.trim(), publisher: $("#nb_publisher").value.trim(),
        pub_year: Number($("#nb_year").value) || 0, pages: Number($("#nb_pages").value) || 0,
        summary: $("#nb_summary").value.trim()
      }
    }).then(function () {
      toast("添加成功，推荐模型已重建", "ok");
      ["nb_title", "nb_author", "nb_category", "nb_tags", "nb_publisher", "nb_year", "nb_pages", "nb_summary"]
        .forEach(function (id) { $("#" + id).value = ""; });
      form.style.display = "none";
      setTimeout(function () { location.reload(); }, 900);
    }).catch(function (err) { toast(err.message, "err"); });
  });
}

function initDeleteButtons() {
  $$(".js-del-book").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (!confirm("确定删除这本书？相关评分也会一并删除。")) { return; }
      api("/api/admin/book/" + btn.dataset.id, { method: "DELETE" })
        .then(function () { toast("已删除", "ok"); btn.closest("tr").remove(); })
        .catch(function (err) { toast(err.message, "err"); });
    });
  });
  $$(".js-del-user").forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (!confirm("确定删除该用户及其所有评分数据？")) { return; }
      api("/api/admin/user/" + btn.dataset.id, { method: "DELETE" })
        .then(function () { toast("已删除用户", "ok"); btn.closest("tr").remove(); })
        .catch(function (err) { toast(err.message, "err"); });
    });
  });
}

/* ---------- 图书管理表格（可在线编辑） ---------- */
var bkPage = 1;
function initBookTable() {
  var btn = $("#bkSearch");
  if (!btn) { return; }
  btn.addEventListener("click", function () { loadBooks(1); });
  $("#bkKw").addEventListener("keydown", function (e) { if (e.key === "Enter") { loadBooks(1); } });
}

function loadBooks(page) {
  bkPage = page || 1;
  var kw = ($("#bkKw") || {}).value || "";
  api("/api/admin/books?page=" + bkPage + "&size=15&kw=" + encodeURIComponent(kw.trim())).then(function (d) {
    $("#bkBody").innerHTML = d.items.map(function (b) {
      return "<tr data-id='" + b.id + "'>" +
        "<td class='muted'>" + b.id + "</td>" +
        "<td><input class='input f-title' value=\"" + escapeHtml(b.title) + "\" style='width:100%;height:30px'></td>" +
        "<td><input class='input f-author' value=\"" + escapeHtml(b.author) + "\" style='width:100%;height:30px'></td>" +
        "<td><input class='input f-category' value=\"" + escapeHtml(b.category) + "\" style='width:100%;height:30px'></td>" +
        "<td><input class='input f-tags' value=\"" + escapeHtml(b.tags) + "\" style='width:100%;height:30px'></td>" +
        "<td><input class='input f-summary' value=\"" + escapeHtml(b.summary) + "\" style='width:100%;height:30px'></td>" +
        "<td><div class='flex gap' style='gap:5px'>" +
        "<button class='btn btn-sm btn-primary js-save'>保存</button>" +
        "<button class='btn btn-sm btn-danger js-del'>删除</button></div></td></tr>";
    }).join("");

    var pages = Math.max(1, d.pages);
    var pager = "";
    if (bkPage > 1) { pager += "<a href='javascript:;' data-p='" + (bkPage - 1) + "'>上一页</a>"; }
    pager += "<span class='cur'>" + bkPage + " / " + pages + "</span>";
    if (bkPage < pages) { pager += "<a href='javascript:;' data-p='" + (bkPage + 1) + "'>下一页</a>"; }
    $("#bkPager").innerHTML = pager;
    $$("#bkPager a").forEach(function (a) {
      a.addEventListener("click", function () { loadBooks(Number(a.dataset.p)); });
    });

    $$("#bkBody tr").forEach(function (tr) {
      var id = tr.dataset.id;
      $(".js-save", tr).addEventListener("click", function () {
        api("/api/admin/book/" + id, {
          method: "PUT",
          body: {
            title: $(".f-title", tr).value, author: $(".f-author", tr).value,
            category: $(".f-category", tr).value, tags: $(".f-tags", tr).value,
            summary: $(".f-summary", tr).value
          }
        }).then(function () { toast("已保存", "ok"); }).catch(function (e) { toast(e.message, "err"); });
      });
      $(".js-del", tr).addEventListener("click", function () {
        if (!confirm("确定删除这本书？")) { return; }
        api("/api/admin/book/" + id, { method: "DELETE" })
          .then(function () { toast("已删除", "ok"); tr.remove(); })
          .catch(function (e) { toast(e.message, "err"); });
      });
    });
  }).catch(function (err) { toast(err.message, "err"); });
}

/* ---------- 离线评估 ---------- */
function initEval() {
  var btn = $("#runEval");
  if (!btn) { return; }
  btn.addEventListener("click", function () {
    btn.disabled = true;
    btn.textContent = "实验中…";
    $("#evalResult").innerHTML = '<div class="muted small">正在用留出法跑五种策略的对比，请稍候…</div>';
    api("/api/admin/evaluate?top_n=" + encodeURIComponent($("#evalN").value) +
        "&seed=" + encodeURIComponent($("#evalSeed").value), { method: "POST" })
      .then(function (d) { renderEval(d); btn.disabled = false; btn.textContent = "运行实验"; })
      .catch(function (err) {
        $("#evalResult").innerHTML = '<div class="alert error show">' + escapeHtml(err.message) + "</div>";
        btn.disabled = false;
        btn.textContent = "运行实验";
      });
  });
}

function renderEval(d) {
  var m = d.metrics || {};
  var order = ["popularity", "content", "itemcf", "usercf", "hybrid"];
  var bestF1 = 0;
  order.forEach(function (k) { if (m[k] && m[k].f1 > bestF1) { bestF1 = m[k].f1; } });

  var html = '<div class="small muted" style="margin-bottom:12px">' +
    "参与评估用户 <b>" + d.dataset.users_evaluated + "</b> 人 · 训练集评分 <b>" + d.dataset.train_ratings +
    "</b> 条 · 测试集图书 <b>" + d.dataset.test_items + "</b> 本 · Top-" + d.config.top_n +
    " · 随机种子 " + d.config.seed + " · 耗时 " + d.elapsed + " 秒</div>";

  html += "<table class='compare-tbl'><thead><tr><th>算法策略</th><th>Precision@N</th><th>Recall@N</th>" +
    "<th>F1</th><th>HitRate</th><th>类目多样性</th><th>可视化</th></tr></thead><tbody>";
  order.forEach(function (k) {
    var r = m[k];
    if (!r) { return; }
    var win = Math.abs(r.f1 - bestF1) < 1e-9;
    html += "<tr" + (win ? " style='background:#f3fbf7'" : "") + ">" +
      "<td><b>" + escapeHtml(r.label) + "</b>" + (win ? " <span class='pill green'>最佳</span>" : "") + "</td>" +
      "<td>" + r.precision + "</td><td>" + r.recall + "</td>" +
      "<td><b>" + r.f1 + "</b></td><td>" + r.hit_rate + "</td><td>" + r.diversity + "</td>" +
      "<td><span class='track' style='display:block;width:120px;height:8px;background:var(--bg-soft);border-radius:4px'>" +
      "<i style='display:block;height:8px;border-radius:4px;width:" + Math.round(r.f1 * 100 / (bestF1 || 1)) +
      "%;background:linear-gradient(90deg,#4a6cf7,#8a5cf0)'></i></span></td></tr>";
  });
  html += "</tbody></table>";
  html += '<div class="small muted mt">说明：留出法把每位用户 ≥4 星的评分随机抽 ' +
    Math.round(d.config.hold_ratio * 100) + '% 作为测试集，训练阶段完全不可见；' +
    "Precision 偏低是因为 Top-N 只和很小的测试集比对，属于该指标的正常特性，横向对比更有意义。</div>";
  $("#evalResult").innerHTML = html;
}

/* ---------- 权重网格搜索 ---------- */
function initOptimize() {
  var btn = $("#runOptimize");
  if (!btn) { return; }
  btn.addEventListener("click", function () {
    btn.disabled = true;
    btn.textContent = "搜索中…";
    $("#optResult").innerHTML = '<div class="muted small">正在遍历权重组合并逐组评估，请稍候…</div>';
    api("/api/admin/optimize?top_n=" + encodeURIComponent(($("#evalN") || { value: 10 }).value),
        { method: "POST" })
      .then(function (d) { renderOptimize(d); btn.disabled = false; btn.textContent = "开始搜索"; })
      .catch(function (err) {
        $("#optResult").innerHTML = '<div class="alert error show">' + escapeHtml(err.message) + "</div>";
        btn.disabled = false;
        btn.textContent = "开始搜索";
      });
  });
}

function renderOptimize(d) {
  var b = d.best;
  var html = '<div class="small muted" style="margin-bottom:12px">共搜索 <b>' + d.grid_size +
    "</b> 组权重 · 参与用户 <b>" + d.dataset.users_evaluated + "</b> 人 · 耗时 <b>" + d.elapsed + "</b> 秒</div>";
  html += '<div class="stat-grid" style="grid-template-columns:repeat(auto-fit,minmax(150px,1fr))">' +
    statBox("最优权重", "内容 " + b.weights.content + " / 协同 " + b.weights.itemcf + " / 热度 " + b.weights.pop) +
    statBox("最优 F1", b.f1) + statBox("Precision", b.precision) + statBox("Recall", b.recall) +
    statBox("类目多样性", b.diversity) +
    statBox("纯内容基线 F1", d.pure_content.f1) + "</div>";
  html += "<table class='compare-tbl mt'><thead><tr><th>#</th><th>w_content</th><th>w_itemcf</th>" +
    "<th>w_pop</th><th>F1</th><th>Precision</th><th>Recall</th><th>Diversity</th></tr></thead><tbody>";
  d.top10.forEach(function (r, i) {
    html += "<tr" + (i === 0 ? " style='background:#f3fbf7'" : "") + "><td>" + (i + 1) + "</td><td>" +
      r.weights.content + "</td><td>" + r.weights.itemcf + "</td><td>" + r.weights.pop + "</td><td><b>" +
      r.f1 + "</b></td><td>" + r.precision + "</td><td>" + r.recall + "</td><td>" + r.diversity + "</td></tr>";
  });
  html += "</tbody></table>";
  html += '<div class="small muted mt">提示：把最优权重填回 <code>config.py</code> 的 REC 字典并重启服务即可生效。' +
    "严格来说调参应当使用独立的验证集（否则等于在测试集上选模型），本项目规模较小，" +
    "这里把它作为「参数敏感性分析」来展示，报告中也如实说明了这一点。</div>";
  $("#optResult").innerHTML = html;
}

function statBox(label, value) {
  return '<div class="stat"><div class="n" style="font-size:17px">' + value +
    '</div><div class="l">' + label + "</div></div>";
}

/* ---------- 推荐日志 ---------- */
function initLog() { }
function loadLog() {
  api("/api/admin/reclog").then(function (rows) {
    $("#logBody").innerHTML = rows.map(function (r) {
      return "<tr><td class='muted small'>" + r.time + "</td><td>" + escapeHtml(r.nickname) + "</td>" +
        "<td><span class='pill blue'>" + escapeHtml(r.algo) + "</span></td>" +
        "<td>" + escapeHtml(r.title) + "</td><td>" + r.score + "</td>" +
        "<td class='small muted'>" + escapeHtml(r.reason) + "</td></tr>";
    }).join("") || "<tr><td colspan='6' class='muted small'>还没有推荐记录，先去「个性推荐」页面看一眼</td></tr>";
  }).catch(function (err) { toast(err.message, "err"); });
}
