(function () {
  "use strict";

  function css(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  }

  // Deterministic wiggle so the same reading always draws the same waveform.
  function wave(i, x) {
    return Math.sin(x * 0.9 + i * 1.7) * 0.55 + Math.sin(x * 2.3 + i) * 0.3 + Math.sin(x * 5.1 + i * 0.4) * 0.15;
  }

  function burst(ctx, cx, mid, width, amp, i) {
    var steps = Math.max(24, Math.round(width));
    for (var s = 0; s <= steps; s++) {
      var u = s / steps;
      var x = cx - width / 2 + u * width;
      var env = Math.exp(-Math.pow((u - 0.42) * 3.2, 2));
      var y = mid - wave(i, s * 0.6) * amp * env;
      ctx.lineTo(x, y);
    }
  }

  function dashed(ctx, x0, x1, y, color) {
    ctx.save();
    ctx.strokeStyle = color;
    ctx.lineWidth = 1.5;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(x0, y);
    ctx.lineTo(x1, y);
    ctx.stroke();
    ctx.restore();
  }

  function drawSim(canvas, steps, fallbackCmin) {
    var w = canvas.clientWidth;
    var h = canvas.clientHeight;
    if (!w || !h) return;
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    var ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    var text = css("--text");
    var muted = css("--muted");
    var grid = css("--chart-grid");
    var ember = css("--ember");
    var sulfur = css("--sulfur-text");
    var mag = css("--chart-mag");
    var lowest = css("--surface-lowest");
    var monoFont = (css("--font-mono").split(",")[0] || "monospace").replace(/"/g, "");

    var left = 44;
    var right = 12;
    var plotW = w - left - right;
    var topH = Math.round(h * 0.56);
    var gap = 22;
    var confTop = topH + gap;
    var confH = h - confTop - 18;
    var slots = Math.max(steps.length, 6);
    var slot = plotW / slots;

    ctx.font = "11px " + monoFont + ", monospace";
    ctx.fillStyle = muted;
    ctx.textBaseline = "middle";

    var mid = topH / 2 + 4;
    var half = topH / 2 - 12;
    var maxMag = 8;
    var amp = function (m) { return (Math.min(m, maxMag) / maxMag) * half; };
    ctx.strokeStyle = grid;
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(left, mid);
    ctx.lineTo(left + plotW, mid);
    ctx.stroke();

    dashed(ctx, left, left + plotW, mid - amp(4), sulfur);
    dashed(ctx, left, left + plotW, mid + amp(4), sulfur);
    ctx.fillStyle = sulfur;
    ctx.fillText("4,0", 6, mid - amp(4));
    ctx.fillStyle = muted;
    ctx.fillText("SR", 6, mid);

    if (steps.length) {
      ctx.strokeStyle = mag;
      ctx.lineWidth = 1.6;
      ctx.lineJoin = "round";
      ctx.beginPath();
      ctx.moveTo(left, mid);
      steps.forEach(function (s, i) {
        burst(ctx, left + slot * i + slot / 2, mid, slot, amp(s.percept.magnitude) / 0.62, i);
      });
      ctx.lineTo(left + slot * steps.length, mid);
      ctx.stroke();

      ctx.fillStyle = text;
      ctx.textAlign = "center";
      steps.forEach(function (s, i) {
        var cx = left + slot * i + slot / 2;
        ctx.fillText("M " + s.percept.magnitude.toFixed(1), cx, 10);
      });
      ctx.textAlign = "left";
    }

    var y = function (c) { return confTop + confH - c * confH; };
    ctx.strokeStyle = grid;
    ctx.beginPath();
    ctx.moveTo(left, y(0));
    ctx.lineTo(left + plotW, y(0));
    ctx.stroke();
    ctx.fillStyle = muted;
    ctx.fillText("0%", 6, y(0));
    ctx.fillText("100%", 2, y(1));

    var cmin = steps.length ? steps[steps.length - 1].c_min : (fallbackCmin || 0.85);
    dashed(ctx, left, left + plotW, y(cmin), sulfur);
    ctx.fillStyle = sulfur;
    ctx.textAlign = "right";
    ctx.fillText("C_MIN " + Math.round(cmin * 100) + "%", left + plotW - 2, y(cmin) - 9);
    ctx.textAlign = "left";

    var pts = steps.map(function (s, i) {
      return s.mbra.confidence == null ? null : {
        x: left + slot * i + slot / 2,
        y: y(s.mbra.confidence),
        pass: s.mbra.confidence >= s.c_min,
      };
    });

    ctx.strokeStyle = ember;
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    var started = false;
    pts.forEach(function (p) {
      if (!p) { started = false; return; }
      if (!started) { ctx.moveTo(p.x, p.y); started = true; } else { ctx.lineTo(p.x, p.y); }
    });
    ctx.stroke();

    pts.forEach(function (p, i) {
      var cx = left + slot * i + slot / 2;
      if (!p) {
        ctx.fillStyle = muted;
        ctx.textAlign = "center";
        ctx.fillText("–", cx, y(0) - 8);
        ctx.textAlign = "left";
        return;
      }
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.pass ? 5 : 4, 0, Math.PI * 2);
      ctx.fillStyle = p.pass ? ember : lowest;
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = ember;
      ctx.stroke();
    });

    ctx.fillStyle = muted;
    ctx.textAlign = "center";
    steps.forEach(function (s, i) {
      ctx.fillText("#" + s.index, left + slot * i + slot / 2, h - 6);
    });
    ctx.textAlign = "left";
  }

  function drawIntro(canvas, mags) {
    var w = canvas.clientWidth;
    var h = canvas.clientHeight || 96;
    if (!w || !h) return;
    var dpr = window.devicePixelRatio || 1;
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
    var ctx = canvas.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    var mid = h / 2;
    var half = h / 2 - 8;
    var maxMag = 8;
    var amp = function (m) { return (Math.min(m, maxMag) / maxMag) * half; };
    ctx.strokeStyle = css("--chart-grid");
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(0, mid);
    ctx.lineTo(w, mid);
    ctx.stroke();

    dashed(ctx, 0, w, mid - amp(4), css("--muted"));
    dashed(ctx, 0, w, mid + amp(4), css("--muted"));

    if (!mags || !mags.length) return;
    var slot = w / mags.length;
    ctx.strokeStyle = css("--chart-mag");
    ctx.lineWidth = 1.6;
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(0, mid);
    mags.forEach(function (m, i) {
      burst(ctx, slot * i + slot / 2, mid, slot, amp(m) / 0.62, i);
    });
    ctx.lineTo(w, mid);
    ctx.stroke();
  }

  window.EWSChart = { drawIntro: drawIntro, drawSim: drawSim };
})();
