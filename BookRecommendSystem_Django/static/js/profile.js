/* 阅读画像页：用原生 Canvas 画口味雷达图 */
"use strict";

document.addEventListener("DOMContentLoaded", function () {
  var el = $("#profileData");
  var canvas = $("#radar");
  if (!el || !canvas) { return; }
  var data;
  try { data = JSON.parse(el.textContent); } catch (e) { data = null; }
  var radar = (data && data.radar) || [];
  var usable = radar.filter(function (r) { return r.label && r.label !== "暂无"; });
  if (usable.length < 3) {
    canvas.classList.add("hide");
    var empty = $("#radarEmpty");
    if (empty) { empty.classList.remove("hide"); }
    return;
  }
  drawRadar(canvas, usable);
});

function drawRadar(canvas, items) {
  var dpr = window.devicePixelRatio || 1;
  var W = canvas.width, H = canvas.height;
  canvas.style.width = W + "px";
  canvas.style.height = H + "px";
  canvas.width = W * dpr;
  canvas.height = H * dpr;
  var ctx = canvas.getContext("2d");
  ctx.scale(dpr, dpr);

  var cx = W / 2, cy = H / 2 + 4;
  var R = Math.min(W, H) / 2 - 52;
  var n = items.length;
  var maxVal = Math.max.apply(null, items.map(function (i) { return i.value; })) || 1;
  maxVal = Math.max(maxVal, 10);

  ctx.clearRect(0, 0, W, H);
  ctx.font = "11px -apple-system, 'Microsoft YaHei', sans-serif";

  // 背景网格
  for (var ring = 1; ring <= 4; ring++) {
    var rr = R * ring / 4;
    ctx.beginPath();
    for (var i = 0; i <= n; i++) {
      var a = angle(i % n);
      var x = cx + rr * Math.cos(a), y = cy + rr * Math.sin(a);
      if (i === 0) { ctx.moveTo(x, y); } else { ctx.lineTo(x, y); }
    }
    ctx.closePath();
    ctx.strokeStyle = ring === 4 ? "#d9deec" : "#eceff7";
    ctx.lineWidth = 1;
    ctx.stroke();
  }
  // 轴线
  for (var j = 0; j < n; j++) {
    var ang = angle(j);
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + R * Math.cos(ang), cy + R * Math.sin(ang));
    ctx.strokeStyle = "#eceff7";
    ctx.stroke();
  }

  // 数据多边形
  ctx.beginPath();
  items.forEach(function (it, idx) {
    var r = R * (it.value / maxVal);
    var a = angle(idx);
    var x = cx + r * Math.cos(a), y = cy + r * Math.sin(a);
    if (idx === 0) { ctx.moveTo(x, y); } else { ctx.lineTo(x, y); }
  });
  ctx.closePath();
  var grad = ctx.createLinearGradient(cx - R, cy - R, cx + R, cy + R);
  grad.addColorStop(0, "rgba(74,108,247,.35)");
  grad.addColorStop(1, "rgba(168,79,240,.35)");
  ctx.fillStyle = grad;
  ctx.fill();
  ctx.strokeStyle = "#4a6cf7";
  ctx.lineWidth = 2;
  ctx.stroke();

  // 顶点 + 标签
  items.forEach(function (it, idx) {
    var r = R * (it.value / maxVal);
    var a = angle(idx);
    var x = cx + r * Math.cos(a), y = cy + r * Math.sin(a);
    ctx.beginPath();
    ctx.arc(x, y, 3.2, 0, Math.PI * 2);
    ctx.fillStyle = "#fff";
    ctx.fill();
    ctx.strokeStyle = "#4a6cf7";
    ctx.lineWidth = 2;
    ctx.stroke();

    var lx = cx + (R + 22) * Math.cos(a), ly = cy + (R + 22) * Math.sin(a);
    ctx.fillStyle = "#4a5064";
    ctx.textAlign = Math.abs(Math.cos(a)) < 0.25 ? "center" : (Math.cos(a) > 0 ? "left" : "right");
    ctx.textBaseline = "middle";
    ctx.fillText(it.label + " " + it.value + "%", lx, ly);
  });

  function angle(i) { return -Math.PI / 2 + i * 2 * Math.PI / n; }
}
