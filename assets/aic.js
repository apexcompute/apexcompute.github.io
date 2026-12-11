/* AI Surrogates for CFD: interactive figures for the episode pages.
   Each widget is a <div data-aic="..."> with its settings as JSON in data-config. No libraries.
   Numbers come from the course's frozen CFD results (course results table); nothing here runs CFD. */
(function () {
  "use strict";

  function el(tag, attrs, html) {
    var e = document.createElement(tag);
    for (var k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (html != null) e.innerHTML = html;
    return e;
  }
  function f6(x) { return x.toFixed(6); }
  function pct(x) { var s = x.toFixed(3); return (x >= 0 ? "+" : "−") + s.replace("-", "") + "%"; }

  // a guess-first question: pick, check, read why each option is right or not
  function quiz(root, c) {
    var picked = null;
    root.innerHTML = '<div class="row choices"></div><div class="row"><button class="go" disabled>Check</button></div><p class="msg" aria-live="polite"></p>';
    var row = root.querySelector(".choices");
    c.options.forEach(function (o) {
      var b = el("button", { type: "button", "aria-pressed": "false" }, "<b>" + o.id + "</b> " + o.text);
      b.onclick = function () {
        picked = o.id;
        row.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
        root.querySelector(".go").disabled = false;
      };
      row.appendChild(b);
    });
    root.querySelector(".go").onclick = function () {
      var right = picked === c.answer;
      root.querySelector(".msg").innerHTML = '<span class="' + (right ? "ok" : "bad") + '">' + (right ? "Right. " : "Not quite. The answer is " + c.answer + ". ") +
        "</span>" + c.explain[picked] + (c.after ? " " + c.after : "");
    };
  }

  // L1: guess Cd between the training cases with a straight line or a parabola; check it at the held-out cases
  function interp(root, c) {
    var train = c.train.map(function (p) { return { re: p[0], cd: p[1] }; }),
      held = {};
    c.held.forEach(function (p) { held[p[0]] = p[1]; });
    var cdOf = {};
    train.forEach(function (p) { cdOf[p.re] = p.cd; });
    function line(re) {
      var lo = null, hi = null;
      train.forEach(function (p) { if (p.re <= re && (lo === null || p.re > lo)) lo = p.re; if (p.re >= re && (hi === null || p.re < hi)) hi = p.re; });
      if (lo === hi) return { v: cdOf[lo], used: [lo] };
      return { v: cdOf[lo] + (cdOf[hi] - cdOf[lo]) * (re - lo) / (hi - lo), used: [lo, hi] };
    }
    function near3(re) {
      return train.map(function (p) { return p.re; }).sort(function (a, b) { return Math.abs(a - re) - Math.abs(b - re) || a - b; })
        .slice(0, 3).sort(function (a, b) { return a - b; });
    }
    function lag(xs, re) {
      var s = 0;
      xs.forEach(function (i) { var t = cdOf[i]; xs.forEach(function (j) { if (j !== i) t *= (re - j) / (i - j); }); s += t; });
      return s;
    }
    function parab(re) { var xs = near3(re); return { v: lag(xs, re), used: xs }; }

    root.innerHTML = '<div class="row"><span>check at:</span>' + c.held.map(function (p) { return '<button type="button" data-re="' + p[0] + '">Re ' + p[0] + "</button>"; }).join("") +
      '<label>or any Re <input type="range" min="10" max="45" step="1"><output></output></label></div>' +
      '<div class="row"><span>guess with:</span><button type="button" data-m="line">straight line</button><button type="button" data-m="parab">parabola</button><button type="button" data-m="both">both</button></div>' +
      '<div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var inp = root.querySelector("input"), re = c.start || 42, mode = c.mode || "line";
    var LINE = "var(--s3)", PAR = "var(--s1)";

    var W = 480, H = 270, FS = 15;
    function chart(x0, x1, y0, y1, ticks, title, id) {
      var px = function (x) { return 52 + (W - 70) * (x - x0) / (x1 - x0); },
        py = function (y) { return H - 40 - (H - 74) * (y - y0) / (y1 - y0); };
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + title + '"><defs><clipPath id="' + id + '"><rect x="52" y="30" width="' + (W - 70) + '" height="' + (H - 66) + '"/></clipPath></defs>';
      ticks.y.forEach(function (t) { s += '<line x1="52" x2="' + (W - 18) + '" y1="' + py(t) + '" y2="' + py(t) + '" stroke="var(--line)"/><text x="46" y="' + (py(t) + 5) + '" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">' + t + "</text>"; });
      ticks.x.forEach(function (t) { s += '<text x="' + px(t) + '" y="' + (H - 20) + '" text-anchor="middle" font-size="' + FS + '" fill="var(--muted)">' + t + "</text>"; });
      s += '<text x="' + (W - 18) + '" y="' + (H - 3) + '" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">Re</text><text x="8" y="20" font-size="' + FS + '" fill="var(--muted)">Cd</text>';
      return { s: s, px: px, py: py };
    }
    function curve(g, f, xa, xb, color, dash) {
      var pts = [];
      for (var k = 0; k <= 80; k++) { var x = xa + (xb - xa) * k / 80; pts.push(g.px(x).toFixed(1) + "," + g.py(f(x)).toFixed(1)); }
      return '<polyline points="' + pts.join(" ") + '" fill="none" stroke="' + color + '" stroke-width="3"' + (dash ? ' stroke-dasharray="' + dash + '"' : "") + "/>";
    }
    function nice(lo, hi) {
      var raw = (hi - lo) / 4, mag = Math.pow(10, Math.floor(Math.log10(raw))), st = [1, 2, 5, 10].map(function (m) { return m * mag; }).filter(function (v) { return v >= raw; })[0], out = [];
      for (var t = Math.ceil(lo / st) * st; t <= hi + 1e-12; t += st) out.push(+t.toFixed(6));
      return out;
    }

    function draw() {
      inp.value = re;
      inp.nextElementSibling.textContent = re;
      root.querySelectorAll("button[data-re]").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.re === re ? "true" : "false"); });
      root.querySelectorAll("button[data-m]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.m === mode ? "true" : "false"); });
      var L = line(re), P = parab(re), cfd = held[re], showL = mode !== "parab", showP = mode !== "line";

      // whole range: the eight training cases, the held-out ones as open circles, the cases this guess uses ringed
      var g = chart(7, 48, 1.3, 3.2, { x: [10, 20, 30, 40], y: [1.5, 2.0, 2.5, 3.0] }, "Drag coefficient against Reynolds number", "aicA");
      var s = g.s + '<polyline points="' + train.map(function (p) { return g.px(p.re) + "," + g.py(p.cd); }).join(" ") + '" fill="none" stroke="var(--line)" stroke-width="2"/>' +
        '<line x1="' + g.px(re) + '" x2="' + g.px(re) + '" y1="30" y2="' + (H - 40) + '" stroke="var(--s2)" stroke-width="2" stroke-dasharray="5 4"/>';
      var used = (showP ? P.used : []).concat(showL ? L.used : []);
      train.forEach(function (p) { var u = used.indexOf(p.re) >= 0; s += '<circle cx="' + g.px(p.re) + '" cy="' + g.py(p.cd) + '" r="' + (u ? 7 : 5) + '" fill="var(--fg)"' + (u ? ' stroke="var(--s2)" stroke-width="3"' : "") + "/>"; });
      c.held.forEach(function (p) { s += '<circle cx="' + g.px(p[0]) + '" cy="' + g.py(p[1]) + '" r="6" fill="var(--card)" stroke="var(--fg)" stroke-width="2"/>'; });
      s += '<text x="' + (W - 18) + '" y="20" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">● training · ○ held out</text></svg>';

      // zoom: a narrow window around the Re asked about, where the gap between guess and CFD shows
      var xa = Math.max(10, re - 1.5), xb = Math.min(45, re + 1.5), vals = cfd != null ? [cfd] : [];
      if (showL) vals.push(L.v);
      if (showP) vals.push(P.v);
      var ya = Math.min.apply(null, vals), yb = Math.max.apply(null, vals), pad = Math.max((yb - ya) * 0.8, 0.002);
      var z = chart(xa, xb, ya - pad, yb + pad, { x: [re], y: nice(ya - pad, yb + pad) }, "Zoom on the guess", "aicZ");
      var sz = z.s + '<line x1="' + z.px(re) + '" x2="' + z.px(re) + '" y1="30" y2="' + (H - 40) + '" stroke="var(--s2)" stroke-width="2" stroke-dasharray="5 4"/><g clip-path="url(#aicZ)">';
      if (showL && L.used.length === 2) sz += curve(z, function (x) { return line(x).v; }, xa, xb, LINE, "8 4 2 4");
      if (showP) sz += curve(z, function (x) { return lag(P.used, x); }, xa, xb, PAR);
      sz += "</g>";
      if (showL) sz += '<rect x="' + (z.px(re) - 7) + '" y="' + (z.py(L.v) - 7) + '" width="14" height="14" fill="var(--card)" stroke="' + LINE + '" stroke-width="3"/>';
      if (showP) sz += '<rect x="' + (z.px(re) - 7) + '" y="' + (z.py(P.v) - 7) + '" width="14" height="14" fill="var(--card)" stroke="' + PAR + '" stroke-width="3" transform="rotate(45 ' + z.px(re) + " " + z.py(P.v) + ')"/>';
      if (cfd != null) sz += '<circle cx="' + z.px(re) + '" cy="' + z.py(cfd) + '" r="7" fill="var(--fg)"/>';
      sz += '<text x="' + (W - 18) + '" y="20" text-anchor="end" font-size="' + FS + '">' + (showL ? '<tspan fill="' + LINE + '">□ line </tspan>' : "") +
        (showP ? '<tspan fill="' + PAR + '">◇ parabola </tspan>' : "") + (cfd != null ? '<tspan fill="var(--fg)">● CFD</tspan>' : "") + "</text>" +
        '<text x="58" y="20" font-size="' + FS + '" fill="var(--muted)">zoom at Re ' + re + "</text></svg>";
      root.querySelector(".fig").innerHTML = s + sz;

      var msg = [];
      if (showL) msg.push('<span class="c3">Straight line</span> through Re ' + L.used.join(" and ") + ": <b>" + f6(L.v) + "</b>" + (cfd != null ? " (" + pct(100 * (L.v - cfd) / cfd) + ")" : ""));
      if (showP) msg.push('<span class="c1">Parabola</span> through Re ' + P.used.join(", ") + ": <b>" + f6(P.v) + "</b>" + (cfd != null ? " (" + pct(100 * (P.v - cfd) / cfd) + ")" : ""));
      msg.push(cfd != null ? "CFD, held out: <b>" + f6(cfd) + "</b>. Plus means the guess is higher than CFD." :
        "No CFD value here to check against: the course kept only Re " + c.held.map(function (p) { return p[0]; }).join(", ") + " aside.");
      root.querySelector(".msg").innerHTML = msg.join("<br>");
    }
    root.querySelectorAll("button[data-re]").forEach(function (b) { b.onclick = function () { re = +b.dataset.re; draw(); }; });
    root.querySelectorAll("button[data-m]").forEach(function (b) { b.onclick = function () { mode = b.dataset.m; draw(); }; });
    inp.oninput = function () { re = +inp.value; draw(); };
    draw();
  }

  // L2: three meshes at one Re -> observed order, extrapolated value, the 1x error band (computed here, step by step)
  function grid(root, c) {
    var res = Object.keys(c.cd).map(Number).sort(function (a, b) { return a - b; }), re = c.start || res[0];
    root.innerHTML = '<div class="row"><span>Re:</span>' + res.map(function (r) { return '<button type="button" data-re="' + r + '">Re ' + r + "</button>"; }).join("") +
      '</div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var W = 480, H = 270, FS = 15;
    function draw() {
      root.querySelectorAll("button[data-re]").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.re === re ? "true" : "false"); });
      var q = c.cd[re], qc = q[0], qm = q[1], qf = q[2];
      var ratio = (qm - qf) / (qc - qm), p = Math.log(1 / ratio) / Math.log(2), ext = qf + (qf - qm) / (Math.pow(2, p) - 1),
        band = 100 * Math.abs(qm - ext) / Math.abs(ext);
      var lo = ext - 0.25 * (qc - ext), hi = qc + 0.15 * (qc - ext);
      var px = function (i) { return 90 + i * 140; }, py = function (y) { return H - 44 - (H - 80) * (y - lo) / (hi - lo); };
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="Cd on three meshes at Re ' + re + '">';
      s += '<rect x="40" y="' + py(qm) + '" width="' + (W - 60) + '" height="' + (py(ext) - py(qm)) + '" fill="var(--s1)" opacity="0.15"/>';
      s += '<line x1="40" x2="' + (W - 20) + '" y1="' + py(ext) + '" y2="' + py(ext) + '" stroke="var(--s1)" stroke-width="2.5" stroke-dasharray="7 5"/>';
      s += '<text x="' + (W - 22) + '" y="' + (py(ext) + 18) + '" text-anchor="end" font-size="' + FS + '" fill="var(--s1)">extrapolated ' + f6(ext) + "</text>";
      s += '<polyline fill="none" stroke="var(--fg)" stroke-width="2.5" points="' + q.map(function (v, i) { return px(i) + "," + py(v); }).join(" ") + '"/>';
      ["0.5x", "1x", "2x"].forEach(function (n, i) {
        s += '<circle cx="' + px(i) + '" cy="' + py(q[i]) + '" r="6" fill="var(--fg)"/><text x="' + px(i) + '" y="' + (py(q[i]) - 12) + '" text-anchor="middle" font-size="' + FS + '" fill="var(--fg)">' + q[i].toFixed(6) + "</text>";
        s += '<text x="' + px(i) + '" y="' + (H - 18) + '" text-anchor="middle" font-size="' + FS + '" fill="var(--muted)">' + n + " mesh</text>";
      });
      s += '<text x="44" y="' + ((py(qm) + py(ext)) / 2 + 5) + '" font-size="' + FS + '" fill="var(--s1)">1x error band</text><text x="8" y="20" font-size="' + FS + '" fill="var(--muted)">Cd at Re ' + re + "</text></svg>";
      root.querySelector(".fig").innerHTML = s;
      root.querySelector(".msg").innerHTML =
        "Differences: 0.5x − 1x = <b>" + f6(qc - qm) + "</b>, 1x − 2x = <b>" + f6(qm - qf) + "</b>; the second is <b>" + ratio.toFixed(3) + "</b> of the first.<br>" +
        "Observed order p = log₂(1 / " + ratio.toFixed(3) + ") = <b>" + p.toFixed(2) + "</b>. The steps left after 2x add up to " + f6(qm - qf) + " / (2<sup>p</sup> − 1), so the extrapolated value is <b>" + f6(ext) + "</b>.<br>" +
        'The 1x mesh is <b class="c1">' + band.toFixed(3) + "%</b> above it: that is its error band. (1x against 2x directly is only " + (100 * (qm - qf) / qf).toFixed(3) + "%, because 2x has an error of its own.)";
    }
    root.querySelectorAll("button[data-re]").forEach(function (b) { b.onclick = function () { re = +b.dataset.re; draw(); }; });
    draw();
  }

  // L2: a guess's difference from CFD against the error band of that CFD value
  function band(root, c) {
    var k = 0;
    root.innerHTML = '<div class="row"><span>check:</span>' + c.cases.map(function (x, i) { return '<button type="button" data-k="' + i + '">' + x.label + "</button>"; }).join("") +
      '</div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var W = 480, H = 130, FS = 15, X1 = c.max || 0.6;
    function draw() {
      root.querySelectorAll("button[data-k]").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.k === k ? "true" : "false"); });
      var x = c.cases[k], px = function (v) { return 30 + (W - 60) * v / X1; };
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="difference against the error band">';
      s += '<rect x="30" y="40" width="' + (px(x.band) - 30) + '" height="34" fill="var(--s1)" opacity="0.18"/><line x1="' + px(x.band) + '" x2="' + px(x.band) + '" y1="34" y2="80" stroke="var(--s1)" stroke-width="2"/>';
      s += '<text x="' + (px(x.band) + 4) + '" y="30" font-size="' + FS + '" fill="var(--s1)">band ' + x.band.toFixed(3) + "%</text>";
      s += '<line x1="30" x2="' + (W - 30) + '" y1="74" y2="74" stroke="var(--muted)"/>';
      for (var t = 0; t <= X1 + 1e-9; t += 0.1) s += '<text x="' + px(t) + '" y="96" text-anchor="middle" font-size="' + FS + '" fill="var(--muted)">' + t.toFixed(1) + "%</text>";
      s += '<circle cx="' + px(Math.abs(x.err)) + '" cy="57" r="8" fill="var(--s3)"/><text x="' + px(Math.abs(x.err)) + '" y="122" text-anchor="middle" font-size="' + FS + '" fill="var(--s3)">' + (c.unsigned ? Math.abs(x.err).toFixed(3) + "%" : pct(x.err)) + "</text></svg>";
      root.querySelector(".fig").innerHTML = s;
      var inside = Math.abs(x.err) <= x.band;
      root.querySelector(".msg").innerHTML = x.text + " <b>" + (inside ? "Inside the band" : "Outside the band") + "</b>: " +
        (inside ? "the difference is no bigger than the mesh error of the CFD value, so this check cannot tell them apart." : "the difference is bigger than the mesh error of the CFD value, so mesh error alone cannot explain it.");
    }
    root.querySelectorAll("button[data-k]").forEach(function (b) { b.onclick = function () { k = +b.dataset.k; draw(); }; });
    draw();
  }

  // L3: field error against the number of POD modes kept, POD + interpolation and truncation only (log scale)
  function modes(root, c) {
    var res = Object.keys(c.interp).map(Number).sort(function (a, b) { return a - b; }), re = c.start || res[0], r = c.r || 4, N = c.energy.length;
    root.innerHTML = '<div class="row"><span>test case:</span>' + res.map(function (x) { return '<button type="button" data-re="' + x + '">Re ' + x + "</button>"; }).join("") +
      '</div><div class="row"><label>modes kept r <input type="range" min="1" max="' + N + '" step="1"><output></output></label></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var inp = root.querySelector("input"), W = 480, H = 280, FS = 15, LO = -5, HI = 1;    // 0.00001% ... 10%
    var px = function (k) { return 84 + (W - 114) * (k - 1) / (N - 1); }, py = function (v) { return 50 + (H - 94) * (HI - Math.log10(v)) / (HI - LO); };
    function series(vals, color, sq, dash) {
      var s = '<polyline fill="none" stroke="' + color + '" stroke-width="2.5"' + (dash ? ' stroke-dasharray="' + dash + '"' : "") + ' points="' + vals.map(function (v, k) { return px(k + 1) + "," + py(v); }).join(" ") + '"/>';
      vals.forEach(function (v, k) {
        var on = k + 1 === r, x = px(k + 1), y = py(v), z = on ? 8 : 5;
        s += sq ? '<rect x="' + (x - z) + '" y="' + (y - z) + '" width="' + 2 * z + '" height="' + 2 * z + '" fill="var(--card)" stroke="' + color + '" stroke-width="' + (on ? 3 : 2) + '"/>'
          : '<circle cx="' + x + '" cy="' + y + '" r="' + z + '" fill="' + color + '"/>';
      });
      return s;
    }
    function draw() {
      inp.value = r;
      inp.nextElementSibling.textContent = r;
      root.querySelectorAll("button[data-re]").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.re === re ? "true" : "false"); });
      var I = c.interp[re], T = c.trunc[re];
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="field error against the number of modes at Re ' + re + '">';
      for (var e = LO; e <= HI; e++) {
        var lab = e >= -2 ? (e >= 0 ? Math.pow(10, e) : Math.pow(10, e).toFixed(-e)) + "%" : "10" + { "-3": "⁻³", "-4": "⁻⁴", "-5": "⁻⁵" }[e] + "%";
        s += '<line x1="80" x2="' + (W - 30) + '" y1="' + py(Math.pow(10, e)) + '" y2="' + py(Math.pow(10, e)) + '" stroke="var(--line)"/><text x="54" y="' + (py(Math.pow(10, e)) + 5) + '" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">' + lab + "</text>";
      }
      for (var k = 1; k <= N; k++) s += '<text x="' + px(k) + '" y="' + (H - 22) + '" text-anchor="middle" font-size="' + FS + '" fill="' + (k === r ? "var(--fg)" : "var(--muted)") + '">' + k + "</text>";
      s += '<line x1="' + px(r) + '" x2="' + px(r) + '" y1="44" y2="' + (H - 44) + '" stroke="var(--s2)" stroke-width="2" stroke-dasharray="5 4"/>';
      s += series(T, "var(--fg)", false) + series(I, "var(--s3)", true, "8 4 2 4");
      s += '<text x="' + (W - 30) + '" y="' + (H - 4) + '" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">modes kept r</text><text x="8" y="18" font-size="' + FS + '" fill="var(--muted)">field error, Re ' + re + '</text>' +
        '<text x="' + (W - 30) + '" y="38" text-anchor="end" font-size="' + FS + '"><tspan fill="var(--s3)">□ POD + interpolation </tspan><tspan fill="var(--fg)">● truncation only</tspan></text></svg>';
      root.querySelector(".fig").innerHTML = s;
      var stop = N;
      for (var j = 1; j < N; j++) if (I[j] > I[j - 1] / 2) { stop = j; break; }
      var halves = r < N ? (I[r] <= I[r - 1] / 2 ? "One more mode at least halves it (" + I[r].toFixed(4) + "%)." : "One more mode does not halve it (" + I[r].toFixed(4) + "%).") : "";
      root.querySelector(".msg").innerHTML = "Energy of the first " + r + " mode" + (r > 1 ? "s" : "") + " on the training cases: <b>" + c.energy[r - 1] + "%</b>.<br>" +
        'At Re ' + re + ': <span class="c3">POD + interpolation</span> <b>' + I[r - 1].toFixed(4) + "%</b>, truncation only <b>" + T[r - 1].toFixed(4) + "%</b>. " + halves + "<br>" +
        "At Re " + re + " the error stops halving from <b>" + stop + "</b> modes on. Where the two series part, the rest of the error is in the interpolated coefficients, not in the dropped modes.";
    }
    root.querySelectorAll("button[data-re]").forEach(function (b) { b.onclick = function () { re = +b.dataset.re; draw(); }; });
    inp.oninput = function () { r = +inp.value; draw(); };
    draw();
  }

  // L4: keep every k-th snapshot; the shedding pattern turns k x 30 degrees per kept snapshot, DMD sees the angle in -180..180
  function alias(root, c) {
    var k = c.start || 1, K = c.max || 10, dmd = c.dmd || {};
    root.innerHTML = '<div class="row"><span>keep every:</span>' + Object.keys(dmd).map(function (x) { return '<button type="button" data-k="' + x + '">' + x + "</button>"; }).join("") +
      '<label>or <input type="range" min="1" max="' + K + '" step="1"><output></output></label></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var inp = root.querySelector("input"), W = 480, H = 270, FS = 15, cx = 140, cy = 140, R = 100;
    function pt(deg, r) { var a = deg * Math.PI / 180; return [cx + (r || R) * Math.cos(a), cy - (r || R) * Math.sin(a)]; }
    function arc(a0, a1, r, color, dash) {
      var pts = [], n = Math.max(8, Math.ceil(Math.abs(a1 - a0) / 4));
      for (var i = 0; i <= n; i++) { var q = pt(a0 + (a1 - a0) * i / n, r); pts.push(q[0].toFixed(1) + "," + q[1].toFixed(1)); }
      var e = pt(a1, r), e2 = pt(a1 - (a1 > a0 ? 9 : -9), r + 9), e3 = pt(a1 - (a1 > a0 ? 9 : -9), r - 9);
      return '<polyline fill="none" stroke="' + color + '" stroke-width="3"' + (dash ? ' stroke-dasharray="' + dash + '"' : "") + ' points="' + pts.join(" ") + '"/>' +
        '<polygon fill="' + color + '" points="' + e.join(",") + " " + e2.join(",") + " " + e3.join(",") + '"/>';
    }
    function draw() {
      inp.value = k;
      inp.nextElementSibling.textContent = k;
      root.querySelectorAll("button[data-k]").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.k === k ? "true" : "false"); });
      var turn = 360 * c.st * c.dt * k, seen = ((turn + 180) % 360 + 360) % 360 - 180, st = Math.abs(seen) / 360 / (c.dt * k), per = 1 / (c.st * c.dt * k);
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="turn per kept snapshot">';
      s += '<circle cx="' + cx + '" cy="' + cy + '" r="' + R + '" fill="none" stroke="var(--line)" stroke-width="2"/>';
      for (var i = 0; i < 12; i++) { var q = pt(-i * turn); s += '<circle cx="' + q[0] + '" cy="' + q[1] + '" r="' + (i === 0 ? 7 : i === 1 ? 7 : 4) + '" fill="' + (i <= 1 ? "var(--fg)" : "var(--muted)") + '" opacity="' + (i <= 1 ? 1 : 0.5) + '"/>'; }
      s += arc(0, -turn, R + 18, "var(--s3)", "8 4 2 4") + arc(0, -turn + 360 * Math.round(turn / 360), R - 22, "var(--s2)");
      var p0 = pt(0, R + 14), p1 = pt(-turn, R + 14);
      s += '<text x="' + (p0[0] + 8) + '" y="' + (p0[1] - 4) + '" font-size="' + FS + '" fill="var(--fg)">1</text><text x="' + (p1[0] + 6) + '" y="' + (p1[1] + 14) + '" font-size="' + FS + '" fill="var(--fg)">2</text>';
      s += '<text x="275" y="70" font-size="' + FS + '" fill="var(--s3)">really turns ' + turn.toFixed(0) + "°</text>" +
        '<text x="275" y="95" font-size="' + FS + '" fill="var(--s2)">DMD sees ' + Math.abs(seen).toFixed(0) + "° " + (seen < 0 ? "backwards" : "") + "</text>" +
        '<text x="275" y="130" font-size="' + FS + '" fill="var(--muted)">' + per.toFixed(2) + " snapshots</text>" +
        '<text x="275" y="150" font-size="' + FS + '" fill="var(--muted)">per period</text>' +
        '<text x="275" y="185" font-size="' + FS + '" fill="var(--fg)">St read: ' + st.toFixed(4) + "</text></svg>";
      root.querySelector(".fig").innerHTML = s;
      var ref = dmd[k] != null ? dmd[k] : st, diff = 100 * (ref - c.st) / c.st, inside = Math.abs(diff) <= c.band;
      root.querySelector(".msg").innerHTML = "Every " + k + (k === 1 ? "" : "th") + " snapshot: one per " + (k * c.dt) + " time units, " + per.toFixed(2) + " per period. Between two kept snapshots the pattern turns <b>" + turn.toFixed(1) + "°</b>; " +
        (Math.abs(turn - Math.abs(seen)) < 0.05 ? "that is under half a turn, so DMD sees it as it is." : "DMD can only report the angle between −180° and 180° that lands on the same spot: <b>" + Math.abs(seen).toFixed(1) + "° backwards</b>.") +
        "<br>St read: <b>" + st.toFixed(4) + "</b>" + (dmd[k] != null ? " (the course’s DMD run: <b>" + dmd[k].toFixed(4) + "</b>)" : " (no DMD run at this spacing in the course; this is the angle rule)") +
        ", against <b>" + c.st.toFixed(4) + "</b> from the lift history: " + (diff >= 0 ? "+" : "−") + Math.abs(diff).toFixed(3) + '%, <b class="' + (inside ? "ok" : "bad") + '">' + (inside ? "inside" : "outside") + "</b> its " + c.band.toFixed(2) + "% band.";
    }
    root.querySelectorAll("button[data-k]").forEach(function (b) { b.onclick = function () { k = +b.dataset.k; draw(); }; });
    inp.oninput = function () { k = +inp.value; draw(); };
    draw();
  }

  // L5: six candidate networks, training loss against leave-one-out error; the rule picks the fewest parameters
  // among those within a margin of the smallest error
  function pick(root, c) {
    var m = c.margin;
    root.innerHTML = '<div class="row"><label>margin <input type="range" min="0" max="1.2" step="0.02"><output></output></label></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var inp = root.querySelector("input"), W = 480, H = 290, FS = 15, X0 = -15, X1 = -1, Y1 = 1.6;
    var px = function (lg) { return 60 + (W - 90) * (lg - X0) / (X1 - X0); }, py = function (v) { return 30 + (H - 80) * (Y1 - v) / Y1; };
    function draw() {
      inp.value = m;
      inp.nextElementSibling.textContent = m.toFixed(2);
      var best = Math.min.apply(null, c.cands.map(function (x) { return x.loo; })), tied = c.cands.filter(function (x) { return x.loo <= best + m + 1e-12; }),
        chosen = tied.reduce(function (a, b) { return b.params < a.params ? b : a; });
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="training loss against leave-one-out error">';
      s += '<rect x="60" y="' + py(best + m) + '" width="' + (W - 90) + '" height="' + (py(best) - py(best + m)) + '" fill="var(--s1)" opacity="0.15"/>';
      [0, 0.5, 1.0, 1.5].forEach(function (t) { s += '<line x1="60" x2="' + (W - 30) + '" y1="' + py(t) + '" y2="' + py(t) + '" stroke="var(--line)"/><text x="54" y="' + (py(t) + 5) + '" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">' + t.toFixed(1) + "%</text>"; });
      [-14, -10, -6, -2].forEach(function (t) { s += '<text x="' + px(t) + '" y="' + (H - 30) + '" text-anchor="middle" font-size="' + FS + '" fill="var(--muted)">1e' + t + "</text>"; });
      s += '<text x="' + (W - 30) + '" y="' + (H - 8) + '" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">training loss (log)</text><text x="8" y="18" font-size="' + FS + '" fill="var(--muted)">leave-one-out field error</text>';
      c.cands.forEach(function (x) {
        var X = px(Math.log10(x.loss)), Y = py(x.loo), on = tied.indexOf(x) >= 0;
        s += '<circle cx="' + X + '" cy="' + Y + '" r="' + (x === chosen ? 9 : 6) + '" fill="' + (on ? "var(--s1)" : "var(--muted)") + '"' + (x === chosen ? ' stroke="var(--fg)" stroke-width="3"' : "") + "/>" +
          '<text x="' + (X + (x.dx || 10)) + '" y="' + (Y + (x.dy || -8)) + '" font-size="' + FS + '" fill="' + (on ? "var(--fg)" : "var(--muted)") + '">' + x.name + "</text>";
      });
      root.querySelector(".fig").innerHTML = s + "</svg>";
      root.querySelector(".msg").innerHTML = "Smallest leave-one-out error: <b>" + best.toFixed(3) + "%</b>. Within " + m.toFixed(2) + " points of it: " +
        tied.map(function (x) { return x.name + " (" + x.loo.toFixed(3) + "%, " + x.params + " parameters)"; }).join(", ") + ". Fewest parameters: <b>" + chosen.name + "</b>." +
        (Math.abs(m - c.margin) < 1e-9 ? " This is the course’s margin: the widest error band of the eight training cases." : " The course used " + c.margin.toFixed(2) + ", the widest error band of the training cases.");
    }
    inp.oninput = function () { m = +inp.value; draw(); };
    draw();
  }

  // L6: values on one number line, shown one step at a time (Re 60: two CFD answers, then the networks)
  function marks(root, c) {
    var shown = 1;
    root.innerHTML = '<div class="row"><button type="button" class="go">Show next</button><button type="button" class="back">Start over</button></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var W = 480, H = 190, FS = 15, px = function (v) { return 30 + (W - 60) * (v - c.min) / (c.max - c.min); };
    function draw() {
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + c.axis + ' on one line">';
      s += '<line x1="30" x2="' + (W - 30) + '" y1="120" y2="120" stroke="var(--muted)" stroke-width="2"/>';
      c.ticks.forEach(function (t) { s += '<line x1="' + px(t) + '" x2="' + px(t) + '" y1="114" y2="126" stroke="var(--muted)"/><text x="' + px(t) + '" y="146" text-anchor="middle" font-size="' + FS + '" fill="var(--muted)">' + t.toFixed(c.dp || 2) + "</text>"; });
      s += '<text x="' + (W - 30) + '" y="176" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">' + c.axis + "</text>";
      c.marks.slice(0, shown).forEach(function (m, i) {
        var x = px(m.v), col = m.color || "var(--fg)", y = 92 - 32 * (m.row || 0);
        if (m.range) s += '<line x1="' + px(m.range[0]) + '" x2="' + px(m.range[1]) + '" y1="120" y2="120" stroke="' + col + '" stroke-width="7" opacity="0.45"/>';
        if (m.band) s += '<rect x="' + px(m.v * (1 - m.band / 100)) + '" y="100" width="' + (px(m.v * (1 + m.band / 100)) - px(m.v * (1 - m.band / 100))) + '" height="40" fill="var(--s1)" opacity="0.25"/>';
        s += m.shape === "diamond" ? '<polygon points="' + x + ",108 " + (x + 11) + ",120 " + x + ",132 " + (x - 11) + ',120" fill="var(--card)" stroke="' + col + '" stroke-width="3"/>'
          : '<circle cx="' + x + '" cy="120" r="8" fill="' + (m.hollow ? "var(--card)" : col) + '" stroke="' + col + '" stroke-width="3"' + (m.hollow ? ' stroke-dasharray="3 3"' : "") + "/>";
        s += '<line x1="' + x + '" x2="' + x + '" y1="' + (y + 6) + '" y2="106" stroke="' + col + '" stroke-width="1.5"/>' +
          '<text x="' + x + '" y="' + y + '" text-anchor="' + (m.anchor || "middle") + '" font-size="' + FS + '" fill="' + col + '">' + m.label + " " + m.v.toFixed(4) + "</text>";
      });
      root.querySelector(".fig").innerHTML = s + "</svg>";
      root.querySelector(".msg").innerHTML = c.marks[shown - 1].text;
      root.querySelector(".go").disabled = shown >= c.marks.length;
    }
    root.querySelector(".go").onclick = function () { shown = Math.min(shown + 1, c.marks.length); draw(); };
    root.querySelector(".back").onclick = function () { shown = 1; draw(); };
    draw();
  }

  // L6: the spread of five networks against their actual error, both measured in spreads (bar length = error / spread)
  function spread(root, c) {
    var k = 0, X1 = c.max || 25;
    root.innerHTML = '<div class="row"><span>where:</span>' + c.cases.map(function (x, i) { return '<button type="button" data-k="' + i + '">' + x.label + "</button>"; }).join("") +
      '</div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var W = 480, H = 170, FS = 15, px = function (v) { return 90 + (W - 120) * v / X1; };
    function draw() {
      root.querySelectorAll("button[data-k]").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.k === k ? "true" : "false"); });
      var x = c.cases[k], r = x.ratio != null ? x.ratio : x.err / x.spread;
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="error against spread">';
      for (var t = 0; t <= X1; t += 5) s += '<line x1="' + px(t) + '" x2="' + px(t) + '" y1="20" y2="112" stroke="var(--line)"/><text x="' + px(t) + '" y="132" text-anchor="middle" font-size="' + FS + '" fill="var(--muted)">' + t + "</text>";
      s += '<text x="82" y="49" text-anchor="end" font-size="' + FS + '" fill="var(--fg)">spread</text><rect x="90" y="32" width="' + (px(1) - 90) + '" height="26" fill="var(--fg)"/>';
      s += '<text x="82" y="91" text-anchor="end" font-size="' + FS + '" fill="var(--s3)">error</text><rect x="90" y="74" width="' + (px(Math.min(r, X1)) - 90) + '" height="26" fill="var(--s3)"/>';
      s += '<text x="' + (W - 30) + '" y="160" text-anchor="end" font-size="' + FS + '" fill="var(--muted)">in units of the spread</text></svg>';
      root.querySelector(".fig").innerHTML = s;
      root.querySelector(".msg").innerHTML = "Error ÷ spread: <b>" + r.toFixed(r < 2 ? 2 : 0) + "</b>. " + x.text;
    }
    root.querySelectorAll("button[data-k]").forEach(function (b) { b.onclick = function () { k = +b.dataset.k; draw(); }; });
    draw();
  }

  // L7: the same three trained networks ranked by one number at a time (log scale for losses); terms a network was not
  // trained on are drawn hollow.  L8: `lines` adds dashed reference lines (an error band, a floor)
  function rank(root, c) {
    var k = 0;
    root.innerHTML = '<div class="row"><span>show:</span>' + c.metrics.map(function (m, i) { return '<button type="button" data-k="' + i + '">' + m.name + "</button>"; }).join("") +
      '</div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var W = 480, FS = 15, L = 150, H = 50 + 44 * c.items.length;
    function draw() {
      root.querySelectorAll("button[data-k]").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.k === k ? "true" : "false"); });
      var m = c.metrics[k], v = m.values, lo = m.log ? m.log[0] : 0, hi = m.log ? m.log[1] : m.max;
      var px = function (x) { var f = m.log ? (Math.log10(Math.max(x, Math.pow(10, lo))) - lo) / (hi - lo) : x / hi; return L + (W - L - 70) * Math.min(f, 1); };
      var s = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="' + m.name + ' of each network">';
      (m.log ? [] : [0, hi / 2, hi]).forEach(function (x) { s += '<text x="' + px(x) + '" y="' + (H - 6) + '" text-anchor="middle" font-size="' + FS + '" fill="var(--muted)">' + x + (m.unit || "") + "</text>"; });
      if (m.log) for (var e = lo; e <= hi; e += 2) s += '<text x="' + px(Math.pow(10, e)) + '" y="' + (H - 6) + '" text-anchor="middle" font-size="' + FS + '" fill="var(--muted)">1e' + e + "</text>";
      (m.lines || []).forEach(function (q) {
        s += '<line x1="' + px(q.v) + '" x2="' + px(q.v) + '" y1="6" y2="' + (H - 24) + '" stroke="var(--s1)" stroke-width="2" stroke-dasharray="5 4"/>' +
          '<text x="' + (px(q.v) + 4) + '" y="' + (H - 26) + '" font-size="' + FS + '" fill="var(--s1)">' + q.label + "</text>";
      });
      c.items.forEach(function (name, i) {
        var y = 14 + 44 * i, x = v[i], off = m.off && m.off[i];
        s += '<text x="' + (L - 8) + '" y="' + (y + 19) + '" text-anchor="end" font-size="' + FS + '" fill="var(--fg)">' + name + "</text>";
        s += '<rect x="' + L + '" y="' + y + '" width="' + Math.max(px(x) - L, 2) + '" height="26" fill="' + (off ? "var(--card)" : (i === m.hi ? "var(--s3)" : "var(--fg)")) + '" stroke="' + (i === m.hi ? "var(--s3)" : "var(--fg)") + '" stroke-width="2"' + (off ? ' stroke-dasharray="4 3"' : "") + "/>";
        s += '<text x="' + (Math.min(px(x), W - 70) + 6) + '" y="' + (y + 19) + '" font-size="' + FS + '" fill="var(--fg)">' + (m.fmt ? m.fmt[i] : x) + "</text>";
      });
      root.querySelector(".fig").innerHTML = s + "</svg>";
      root.querySelector(".msg").innerHTML = m.text;
    }
    root.querySelectorAll("button[data-k]").forEach(function (b) { b.onclick = function () { k = +b.dataset.k; draw(); }; });
    draw();
  }

  var KINDS = { quiz: quiz, interp: interp, grid: grid, band: band, modes: modes, alias: alias, pick: pick, marks: marks, spread: spread, rank: rank };
  document.querySelectorAll("[data-aic]").forEach(function (root) {
    try { KINDS[root.dataset.aic](root, JSON.parse(root.dataset.config)); root.classList.add("widget"); }
    catch (e) { root.innerHTML = '<p class="note">This figure needs JavaScript.</p>'; }
  });
})();
