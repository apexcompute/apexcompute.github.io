/* AI Surrogates for CFD II: Start to Finish. Interactive figures for the episode pages.
   Each widget is a <div data-pai="..."> with its settings as JSON in data-config. Every number comes from the
   course's frozen results (the episode's results table and the delivery package); nothing is fetched. No libraries. */
(function () {
  "use strict";

  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function el(tag, attrs, html) {
    var e = document.createElement(tag);
    for (var k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (html != null) e.innerHTML = html;
    return e;
  }
  // n significant digits, a real minus sign
  function num(x, n) {
    if (x == null || !isFinite(x)) return "–";
    var s = Number(x).toPrecision(n || 3);
    if (s.indexOf("e") < 0 && s.indexOf(".") >= 0) s = s.replace(/0+$/, "").replace(/\.$/, "");
    return s.replace("-", "−");
  }
  function fixed(x, d) { return Number(x).toFixed(d).replace("-", "−"); }

  /* ---------- a small SVG chart: axes, ticks, a shaded band, lines and points ---------- */
  function chart(o) {
    // o: {w, h, x: [lo, hi], y: [lo, hi], xticks, yticks, xfmt / yfmt: function (tick) -> label, xlabel, ylabel, band: [x0, x1, label], zero: bool}
    var W = o.w || 480, H = o.h || 330, L = 54, R = 14, T = 16, B = 46;
    var sx = function (x) { return L + (x - o.x[0]) / (o.x[1] - o.x[0]) * (W - L - R); };
    var sy = function (y) { return T + (o.y[1] - y) / (o.y[1] - o.y[0]) * (H - T - B); };
    var g = [];
    if (o.band) g.push('<rect x="' + sx(o.band[0]) + '" y="' + T + '" width="' + (sx(o.band[1]) - sx(o.band[0])) + '" height="' + (H - T - B) +
      '" fill="var(--hit)" opacity=".7"/><text x="' + (sx(o.band[0]) + 6) + '" y="' + (T + 16) + '" font-size="13" fill="var(--muted)">' + esc(o.band[2]) + "</text>");
    if (o.zero && o.y[0] < 0 && o.y[1] > 0) g.push('<line x1="' + L + '" x2="' + (W - R) + '" y1="' + sy(0) + '" y2="' + sy(0) + '" stroke="var(--line)" stroke-width="1.5"/>');
    g.push('<line x1="' + L + '" x2="' + L + '" y1="' + T + '" y2="' + (H - B) + '" stroke="var(--muted)"/>' +
      '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + (H - B) + '" y2="' + (H - B) + '" stroke="var(--muted)"/>');
    (o.xticks || []).forEach(function (t) {
      g.push('<line x1="' + sx(t) + '" x2="' + sx(t) + '" y1="' + (H - B) + '" y2="' + (H - B + 5) + '" stroke="var(--muted)"/>' +
        '<text x="' + sx(t) + '" y="' + (H - B + 20) + '" font-size="13" text-anchor="middle" fill="var(--muted)">' + (o.xfmt ? o.xfmt(t) : num(t, 4)) + "</text>");
    });
    (o.yticks || []).forEach(function (t) {
      g.push('<line x1="' + (L - 5) + '" x2="' + L + '" y1="' + sy(t) + '" y2="' + sy(t) + '" stroke="var(--muted)"/>' +
        '<text x="' + (L - 8) + '" y="' + (sy(t) + 4) + '" font-size="13" text-anchor="end" fill="var(--muted)">' + (o.yfmt ? o.yfmt(t) : num(t, 4)) + "</text>");
    });
    if (o.xlabel) g.push('<text x="' + ((L + W - R) / 2) + '" y="' + (H - 6) + '" font-size="14" text-anchor="middle" fill="var(--fg)">' + esc(o.xlabel) + "</text>");
    if (o.ylabel) g.push('<text x="14" y="' + ((T + H - B) / 2) + '" font-size="14" text-anchor="middle" fill="var(--fg)" transform="rotate(-90 14 ' + ((T + H - B) / 2) + ')">' + esc(o.ylabel) + "</text>");
    return {
      sx: sx, sy: sy, W: W, H: H, L: L, R: R, T: T, B: B,
      frame: g.join(""),
      line: function (pts, color, width, dash) {
        var segs = [], cur = [];
        pts.forEach(function (p) {
          if (p == null || !isFinite(p[1]) || p[1] < o.y[0] || p[1] > o.y[1]) { if (cur.length) segs.push(cur); cur = []; return; }
          cur.push(sx(p[0]).toFixed(1) + "," + sy(p[1]).toFixed(1));
        });
        if (cur.length) segs.push(cur);
        return segs.map(function (s) {
          return '<polyline points="' + s.join(" ") + '" fill="none" stroke="' + color + '" stroke-width="' + (width || 3) + '"' +
            (dash ? ' stroke-dasharray="' + dash + '"' : "") + ' stroke-linejoin="round" stroke-linecap="round"/>';
        }).join("");
      },
      dot: function (x, y, r, fill, stroke, title) {
        if (y < o.y[0] || y > o.y[1]) return "";
        return '<circle cx="' + sx(x) + '" cy="' + sy(y) + '" r="' + r + '" fill="' + fill + '"' + (stroke ? ' stroke="' + stroke + '" stroke-width="2.5"' : "") + ">" +
          (title ? "<title>" + esc(title) + "</title>" : "") + "</circle>";
      }
    };
  }
  function svg(c, inner, label) {
    return '<svg viewBox="0 0 ' + c.W + " " + c.H + '" role="img" aria-label="' + esc(label || "") + '">' + c.frame + inner + "</svg>";
  }

  /* ---------- 1. Guess first: pick one, then every option is explained ---------- */
  // config: {question, options: [{id, text}], answer, explain: {A: "...", ...}, reveal: ["terminal line", ...], intro}
  function bet(root, c) {
    root.innerHTML = '<p><b>' + esc(c.question) + "</b></p>" + '<div class="row choices"></div>' +
      '<div class="out"></div><p class="msg" aria-live="polite"></p>';
    var row = root.querySelector(".choices");
    c.options.forEach(function (o) {
      var b = el("button", { type: "button", "aria-pressed": "false" }, "<b>" + esc(o.id) + "</b> " + esc(o.text));
      b.onclick = function () {
        row.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); x.disabled = true; });
        var right = o.id === c.answer;
        var out = "";
        if (c.reveal) out += "<pre><code>" + esc(c.reveal.join("\n")) + "</code></pre>";
        out += "<ul>" + c.options.map(function (p) {
          return "<li" + (p.id === c.answer ? ' class="ok"' : "") + "><b>" + esc(p.id) + (p.id === c.answer ? " (the answer)" : "") + ".</b> " + esc(c.explain[p.id] || "") + "</li>";
        }).join("") + "</ul>";
        root.querySelector(".out").innerHTML = out;
        root.querySelector(".msg").innerHTML = '<span class="' + (right ? "ok" : "bad") + '">' + (right ? "Right." : "Not this time: the answer is " + esc(c.answer) + ".") +
          "</span> " + esc(c.after || "");
      };
      row.appendChild(b);
    });
  }

  /* ---------- 2. Step through the recorded output of a course command, block by block ---------- */
  // config: {cmd, head: ["line", ...], blocks: [{lines: [...], note, hot: ["substring", ...]}]}
  function term(root, c) {
    var at = 0;
    root.innerHTML = '<div class="row"><button type="button" class="back">Back</button><button type="button" class="next">Next block</button>' +
      '<span class="note step"></span></div><pre class="term"><code></code></pre><p class="msg" aria-live="polite"></p>';
    function draw() {
      var html = "$ " + esc(c.cmd) + "\n" + (c.head || []).map(esc).join("\n");
      c.blocks.slice(0, at + 1).forEach(function (b, k) {
        html += (html.slice(-1) === "\n" ? "" : "\n") + b.lines.map(function (l) {
          var t = esc(l);
          if (k === at) (b.hot || []).forEach(function (h) { t = t.split(esc(h)).join("<mark>" + esc(h) + "</mark>"); });
          return k === at ? "<b>" + t + "</b>" : t;
        }).join("\n");
      });
      root.querySelector("code").innerHTML = html;
      root.querySelector(".msg").textContent = c.blocks[at].note || "";
      root.querySelector(".step").textContent = "block " + (at + 1) + " of " + c.blocks.length;
      root.querySelector(".back").disabled = at === 0;
      root.querySelector(".next").disabled = at === c.blocks.length - 1;
    }
    root.querySelector(".next").onclick = function () { at++; draw(); };
    root.querySelector(".back").onclick = function () { at--; draw(); };
    draw();
  }

  /* ---------- 3. L1: build the delivery package yourself ---------- */
  // The network is the course's own: 1 input, one layer of 8 tanh neurons, 5 outputs (61 parameters, weights.npz of the
  // frozen package). The browser runs the same forward pass; at Re = 42 it gives the numbers `pai l1` prints.
  // config: {net: {W1, b1, W2, b2}, lo, hi, mu: [5], sd: [5], cfd: {Re: Cd}, field42, slots: [5 names]}
  function pack(root, c) {
    var on = [true, false, false, false, false];
    var names = ["a1", "a2", "a3", "a4", "C_d"];
    function forward(x) {
      var h = c.net.W1.map(function (w, i) { return Math.tanh(w * x + c.net.b1[i]); });
      return c.net.W2.map(function (row, j) { return row.reduce(function (s, w, i) { return s + w * h[i]; }, c.net.b2[j]); });
    }
    function ask(Re) {          // what the package answers, given the slots that are in it
      if (on[4] && (Re < c.lo || Re > c.hi)) return { out: true };
      var x = on[1] ? 2 * (Re - c.lo) / (c.hi - c.lo) - 1 : Re;
      var y = forward(x);
      if (on[2]) y = y.map(function (v, j) { return v * c.sd[j] + c.mu[j]; });
      return { x: x, y: y };
    }
    root.innerHTML = '<div class="row slots"></div>' +
      '<div class="row"><label>Request: Re = <input type="range" min="5" max="60" step="1" value="42"> <b class="re">42</b></label></div>' +
      '<div class="fig"></div><div class="read"></div><p class="msg" aria-live="polite"></p>';
    var row = root.querySelector(".slots");
    c.slots.forEach(function (s, k) {
      var b = el("button", { type: "button", "aria-pressed": on[k] ? "true" : "false" }, (k + 1) + ". " + esc(s));
      if (k === 0) b.disabled = true;
      b.onclick = function () { on[k] = !on[k]; b.setAttribute("aria-pressed", on[k] ? "true" : "false"); draw(); };
      row.appendChild(b);
    });
    var slider = root.querySelector("input");
    function draw() {
      var Re = +slider.value;
      root.querySelector(".re").textContent = Re;
      var ch = chart({ x: [5, 60], y: [-2.6, 4.8], xticks: [5, 10, 20, 30, 40, 50, 60], yticks: [-2, -1, 0, 1, 2, 3, 4],
        xlabel: "Reynolds number Re", ylabel: "output in the C_d slot", band: [c.lo, c.hi, "training range"], zero: true });
      var pts = [];
      for (var r = 5; r <= 60.001; r += 0.25) { var a = ask(r); pts.push(a.out ? null : [r, a.y[4]]); }
      var g = ch.line(pts, "var(--s2)", 3.5);
      Object.keys(c.cfd).forEach(function (k) { g += ch.dot(+k, c.cfd[k], 5.5, "var(--fg)", null, "CFD, Re = " + k + ": C_d = " + c.cfd[k]); });
      var now = ask(Re);
      if (!now.out) g += ch.dot(Re, now.y[4], 8, "none", "var(--s2)", "the package, Re = " + Re);
      g += '<line x1="' + ch.sx(Re) + '" x2="' + ch.sx(Re) + '" y1="' + ch.T + '" y2="' + (ch.H - ch.B) + '" stroke="var(--s2)" stroke-dasharray="4 4" opacity=".6"/>';
      g += '<text x="' + (ch.W - 20) + '" y="' + (ch.H - ch.B - 12) + '" font-size="13" text-anchor="end" fill="var(--muted)">● CFD (frozen)  — package</text>';
      root.querySelector(".fig").innerHTML = svg(ch, g, "C_d against Reynolds number: frozen CFD points and what the package returns");
      var cfd = c.cfd[String(Re)];
      var read, msg;
      if (now.out) {
        read = "<p><b>Answer:</b> out of range: Re = " + Re + " is not in the training range " + c.lo + "–" + c.hi + ", no number given.</p>";
        msg = "Slot 5 is in: the package checks the request before it runs the network.";
      } else {
        read = "<p><b>Input to the network:</b> " + (on[1] ? fixed(now.x, 4) + " (scaled)" : Re + " (as is)") + "<br><b>Outputs:</b> " +
          now.y.map(function (v, j) { return names[j] + " position " + num(v, 3); }).join(" · ") + "</p>";
        var cd = now.y[4];
        if (!on[2]) msg = "The last output is " + num(cd, 3) + ", but without slot 3 it is still a scaled number, not a drag coefficient.";
        else if (!on[1]) msg = "Unscaled at the output, but Re went in as is: " + num(cd, 3) + " is far from any C_d the network was trained on.";
        else msg = "C_d (package) = " + fixed(cd, 4) + (cfd != null ? ", C_d (CFD) = " + fixed(cfd, 4) + ", relative difference " + fixed(Math.abs(cd - cfd) / cfd * 100, 2) + "%" : " (no frozen CFD case at this Re)") + ".";
        msg += on[3] ? (on[1] && on[2] ? " Slot 4 is in: the 4 coefficients times the modes, plus the mean field, put back on the mesh, give a flow field" +
          (Re === 42 ? " (field error against CFD at Re = 42: " + c.field42 + ")." : ".") : " Slot 4 is in, but the coefficients are not real POD coefficients yet.") :
          " No flow field: the mean field, the modes and the mesh are missing.";
        if (!on[4] && (Re < c.lo || Re > c.hi)) msg += " Re = " + Re + " is outside 10–45, and nothing in the package says so.";
      }
      root.querySelector(".read").innerHTML = read;
      root.querySelector(".msg").textContent = msg;
    }
    slider.oninput = draw;
    draw();
  }

  /* ---------- 4. A plain chart with a legend you can switch (for any lesson's frozen numbers) ---------- */
  // config: {x: [lo, hi], y: [lo, hi], xticks, yticks, xlabel, ylabel, band, series: [{name, pts: [[x, y], ...], kind: "line"|"points", color: "s1", dash, width}]}
  function plot(root, c) {
    var show = c.series.map(function () { return true; });
    root.innerHTML = '<div class="row legend"></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var row = root.querySelector(".legend");
    c.series.forEach(function (s, k) {
      var b = el("button", { type: "button", "aria-pressed": "true" }, '<span style="color:var(--' + (s.color || "s1") + ')">●</span> ' + esc(s.name));
      b.onclick = function () { show[k] = !show[k]; b.setAttribute("aria-pressed", show[k] ? "true" : "false"); draw(); };
      row.appendChild(b);
    });
    function draw() {
      var ch = chart(c), g = "";
      c.series.forEach(function (s, k) {
        if (!show[k]) return;
        var col = "var(--" + (s.color || "s1") + ")";
        if (s.kind !== "points") g += ch.line(s.pts, col, s.width || 3, s.dash);
        if (s.kind !== "line") s.pts.forEach(function (p) { g += ch.dot(p[0], p[1], 5, col, null, s.name + ": " + num(p[0], 4) + ", " + num(p[1], 4)); });
      });
      root.querySelector(".fig").innerHTML = svg(ch, g, c.label || "chart");
      root.querySelector(".msg").textContent = c.note || "";
    }
    draw();
  }

  /* ---------- 5. L2: add the drag up one wall face at a time ---------- */
  // config: {faces: [[x, y, pressure part, viscous part from the wall values, viscous part from the cell next to the wall], ...]
  //          (each already divided by 1/2 U^2 D t), ref: C_d written by forceCoeffs, ref_label}
  function wall(root, c) {
    var mode = 3, n = c.faces.length;
    root.innerHTML = '<div class="row modes"></div>' +
      '<div class="row"><label>Faces added: <input type="range" min="0" max="' + n + '" step="1" value="' + n + '"> <b class="k">' + n + "</b> of " + n + "</label></div>" +
      '<div class="fig"></div><div class="read"></div><p class="msg" aria-live="polite"></p>';
    var row = root.querySelector(".modes");
    [[3, "viscous part from the wall values (save option 3)"], [2, "viscous part from the cell next to the wall (save option 2)"]].forEach(function (m) {
      var b = el("button", { type: "button", "aria-pressed": m[0] === mode ? "true" : "false" }, esc(m[1]));
      b.onclick = function () { mode = m[0]; row.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); }); draw(); };
      row.appendChild(b);
    });
    var slider = root.querySelector("input");
    var big = Math.max.apply(null, c.faces.map(function (f) { return Math.abs(f[2] + f[3]); }));
    function draw() {
      var k = +slider.value, W = 480, H = 330, cx = 240, cy = 165, R = 92, L = 58 / big, g = [];
      root.querySelector(".k").textContent = k;
      g.push('<text x="16" y="' + (cy + 5) + '" font-size="14" fill="var(--muted)">flow →</text>');
      c.faces.forEach(function (f, i) {
        var r = Math.hypot(f[0], f[1]), ux = f[0] / r, uy = -f[1] / r, v = f[2] + (mode === 3 ? f[3] : f[4]);
        var x0 = cx + R * ux, y0 = cy + R * uy;
        if (i < k) {
          var x1 = cx + (R + v * L) * ux, y1 = cy + (R + v * L) * uy;
          g.push('<line x1="' + x0.toFixed(1) + '" y1="' + y0.toFixed(1) + '" x2="' + x1.toFixed(1) + '" y2="' + y1.toFixed(1) +
            '" stroke="var(--' + (v >= 0 ? "s1" : "s2") + ')" stroke-width="2.4"/>');
        }
        g.push('<circle cx="' + x0.toFixed(1) + '" cy="' + y0.toFixed(1) + '" r="' + (i < k ? 1.8 : 1.2) + '" fill="' + (i < k ? "var(--fg)" : "var(--line)") + '"/>');
      });
      g.push('<text x="' + (W - 12) + '" y="' + (H - 12) + '" font-size="13" text-anchor="end" fill="var(--muted)">out: adds drag · in: takes some away</text>');
      root.querySelector(".fig").innerHTML = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="the 160 wall faces of the cylinder, each with its share of the drag">' + g.join("") + "</svg>";
      var sp = 0, sv = 0;
      for (var i = 0; i < k; i++) { sp += c.faces[i][2]; sv += mode === 3 ? c.faces[i][3] : c.faces[i][4]; }
      root.querySelector(".read").innerHTML = "<p><b>So far:</b> pressure part " + fixed(sp, 4) + " + viscous part " + fixed(sv, 4) + " = <b>C_d " + fixed(sp + sv, 4) + "</b></p>";
      root.querySelector(".msg").textContent = k < n ? "Keep going round: the drag is a sum over every wall face, front and back." :
        c.ref_label + " " + fixed(c.ref, 4) + "; " + (mode === 3 ? (Math.abs((sp + sv) / c.ref - 1) < 1e-9 ? "this sum gives the same number, down to rounding." : "this sum is off by " + fixed(((sp + sv) / c.ref - 1) * 100, 4) + "%.") : "this sum is off by " + fixed(((sp + sv) / c.ref - 1) * 100, 3) + "%.");
    }
    slider.oninput = draw;
    draw();
  }

  /* ---------- 6. L3: stop the run at step N; which filter rule catches it? ---------- */
  // config: {res: [[p, Ux, Uy] initial residuals per step (the last one the log writes in that step)], cd: [...], cl: [...] per step,
  //          converged: the step where the solver wrote its "converged" line, cap: the step limit of the unfinished case}
  function stop(root, c) {
    var n = c.cd.length, fin = c.cd[n - 1], ROWS = 50;
    root.innerHTML = '<div class="row"><label>Stop the run at step <input type="range" min="' + ROWS + '" max="' + n + '" step="1" value="' + c.cap + '"> <b class="k"></b></label></div>' +
      '<div class="fig"></div><div class="read"></div><p class="msg" aria-live="polite"></p>';
    var slider = root.querySelector("input"), lg = function (x) { return Math.log(Math.max(x, 1e-12)) / Math.LN10; };
    var sup = { "-": "⁻", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹" };
    var pow = function (t) { return "10" + String(t).replace(/[-0-9]/g, function (ch) { return sup[ch]; }); };
    var sci = function (x) { var e = Math.floor(lg(x)); return fixed(x / Math.pow(10, e), 1) + " × " + pow(e); };
    function draw() {
      var N = +slider.value;
      root.querySelector(".k").textContent = N;
      var ch = chart({ x: [0, n], y: [-10, 0], xticks: [0, 100, 200, 300, 400, 500], yticks: [0, -2, -4, -6, -8, -10], yfmt: pow,
        xlabel: "iteration step", ylabel: "size (log scale)" });
      var cols = ["var(--s2)", "var(--muted)", "var(--muted)"], g = [];
      g.push('<line x1="' + ch.sx(0) + '" x2="' + ch.sx(n) + '" y1="' + ch.sy(-6) + '" y2="' + ch.sy(-6) + '" stroke="var(--fg)" stroke-dasharray="6 5"/>' +
        '<text x="' + (ch.sx(n) - 4) + '" y="' + (ch.sy(-6) - 6) + '" font-size="13" text-anchor="end" fill="var(--fg)">residual line 10⁻⁶</text>');
      [0, 1, 2].forEach(function (j) {
        var pts = c.res.map(function (r, i) { return [i + 1, lg(r[j])]; });
        g.push(ch.line(pts.slice(N - 1), "var(--line)", 1.5) + ch.line(pts.slice(0, N), cols[j], j ? 1.5 : 2.2));
      });
      var d = c.cd.map(function (x, i) { return [i + 1, lg(Math.abs(x / fin - 1))]; });
      g.push(ch.line(d.slice(N - 1, n - 1), "var(--line)", 2.5, "5 4") + ch.line(d.slice(0, N), "var(--s1)", 3.2));
      g.push('<line x1="' + ch.sx(N) + '" x2="' + ch.sx(N) + '" y1="' + ch.T + '" y2="' + (ch.H - ch.B) + '" stroke="var(--fg)" stroke-width="1.5"/>');
      g.push('<text x="' + (ch.L + 8) + '" y="' + (ch.sy(-1) + 4) + '" font-size="13" fill="var(--s1)">C_d: distance to its converged value</text>' +
        '<text x="' + (ch.L + 8) + '" y="' + (ch.sy(-9.3) + 4) + '" font-size="13" fill="var(--s2)">initial residuals (p bold; Ux, Uy thin)</text>');
      root.querySelector(".fig").innerHTML = svg(ch, g.join(""), "residuals and drag coefficient of the Re = 30 run, step by step");
      var r = c.res[N - 1], w = c.cd.slice(N - ROWS, N), l = c.cl.slice(N - ROWS, N);
      var mean = w.reduce(function (a, b) { return a + b; }, 0) / ROWS;
      var rcd = (Math.max.apply(null, w) - Math.min.apply(null, w)) / Math.abs(mean), acl = Math.max.apply(null, l) - Math.min.apply(null, l);
      var resOK = Math.max(r[0], r[1], r[2]) < 1e-6, conv = N === c.converged, swingOK = rcd < 1e-7 && acl < 1e-7;
      var mark = function (ok) { return ok ? "<b>let through</b>" : "<b>blocked</b>"; };
      root.querySelector(".read").innerHTML =
        "<p>Residuals at step " + N + ": p " + sci(r[0]) + ", Ux " + sci(r[1]) + ", Uy " + sci(r[2]) + ". Residuals-only rule: " + mark(resOK) + ".</p>" +
        "<p>Course-wide rule: ① converged line " + (conv ? "written" : "missing (stopped at the step limit)") +
        "; ② last 50 steps, C_d relative change " + sci(rcd) + ", C_l change " + sci(acl) + " (both must be below 10⁻⁷): " + (swingOK ? "yes" : "no") +
        ". Verdict: " + mark(conv && swingOK) + ".</p>";
      root.querySelector(".msg").textContent = resOK && !(conv && swingOK) ?
        "Residuals already below the line, but C_d is still moving: only the course-wide rule blocks this one." :
        (conv && swingOK ? "This is where the solver stopped on its own: the finished case." : "Residuals not yet below the line: both rules block it.");
    }
    slider.oninput = draw;
    draw();
  }

  /* ---------- 7. L4: a square-grid round trip, level by level, against the shape's own error bands ---------- */
  // config: {levels: ["64x32", ...], spacing: {level: grid spacing}, qty: [3 names],
  //          shapes: [{name, band: [3 percent], err: {level: [3 percent]}, wd: [min, median, max wall distance], face}]}
  function trip(root, c) {
    var si = 0, li = c.levels.length - 1, lg = function (x) { return Math.log(x) / Math.LN10; };
    root.innerHTML = '<div class="row shapes"></div><div class="row levels"></div><div class="fig"></div><div class="read"></div><p class="msg" aria-live="polite"></p>';
    function buttons(sel, names, get, set) {
      var row = root.querySelector(sel);
      names.forEach(function (n, k) {
        var b = el("button", { type: "button" }, esc(n));
        b.onclick = function () { set(k); draw(); };
        row.appendChild(b);
      });
      return function () { row.querySelectorAll("button").forEach(function (b, k) { b.setAttribute("aria-pressed", k === get() ? "true" : "false"); }); };
    }
    var mark1 = buttons(".shapes", c.shapes.map(function (s) { return s.name; }), function () { return si; }, function (k) { si = k; });
    var mark2 = buttons(".levels", c.levels.map(function (l) { return l.replace("x", " × "); }), function () { return li; }, function (k) { li = k; });
    function draw() {
      mark1(); mark2();
      var S = c.shapes[si], lv = c.levels[li], e = S.err[lv];
      var ch = chart({ w: 400, h: 290, x: [-1, 3.15], y: [0, 3], xticks: [-1, 0, 1, 2, 3], xfmt: function (t) { return ["0.1%", "1%", "10%", "100%", "1000%"][t + 1]; },
        xlabel: "round-trip error, % (log scale)" });
      var g = "", inside = [];
      c.qty.forEach(function (q, k) {
        var y = 2.5 - k, ok = e[k] <= S.band[k];
        inside.push(ok);
        g += '<rect x="' + ch.sx(-1) + '" y="' + ch.sy(y + 0.22) + '" width="' + (ch.sx(lg(S.band[k])) - ch.sx(-1)) + '" height="' + (ch.sy(y - 0.22) - ch.sy(y + 0.22)) +
          '" fill="var(--hit)"/>';
        g += '<line x1="' + ch.sx(lg(S.band[k])) + '" x2="' + ch.sx(lg(S.band[k])) + '" y1="' + ch.sy(y + 0.26) + '" y2="' + ch.sy(y - 0.26) + '" stroke="var(--s2)" stroke-width="2.5"/>';
        g += '<text x="' + (ch.L + 6) + '" y="' + (ch.sy(y + 0.3)) + '" font-size="13" fill="var(--fg)">' + esc(q) + " · band " + num(S.band[k], 3) + "%</text>";
        g += ch.dot(Math.min(lg(e[k]), 2.95), y, 8, ok ? "var(--ok)" : "var(--bad)", null, q + ": " + num(e[k], 4) + "%");
        g += '<text x="' + (ch.sx(Math.min(lg(e[k]), 2.95)) + (lg(e[k]) > 2.3 ? -12 : 12)) + '" y="' + (ch.sy(y) + 5) + '" font-size="14" font-weight="bold" text-anchor="' + (lg(e[k]) > 2.3 ? "end" : "start") +
          '" fill="var(--fg)">' + num(e[k], 4) + "%</text>";
      });
      root.querySelector(".fig").innerHTML = svg(ch, g, "round-trip errors of the " + S.name + " at " + lv + " against its own error bands");
      var spc = c.spacing[lv];
      root.querySelector(".read").innerHTML = "<p>Grid spacing at " + esc(lv.replace("x", " × ")) + ": " + num(spc, 2) + ". The cells touching the " + esc(S.name) + "'s wall have their centres " +
        num(S.wd[0], 2) + " to " + num(S.wd[2], 2) + " from it (median " + num(S.wd[1], 2) + "); the wall faces are about " + num(S.face, 2) + " long.</p>";
      var all = inside.every(Boolean), ok = c.shapes[si].err, coarsest = null;
      c.levels.forEach(function (l) { if (!coarsest && ok[l].every(function (v, k) { return v <= S.band[k]; })) coarsest = l; });
      root.querySelector(".msg").innerHTML = (all ? '<span class="ok">All three inside their bands.</span>' : '<span class="bad">' + (3 - inside.filter(Boolean).length) + " of 3 outside their bands.</span>") +
        " Coarsest grid that is enough for this shape: <b>" + (coarsest ? esc(coarsest.replace("x", " × ")) : "none of the three") + "</b>.";
    }
    draw();
  }

  /* ---------- 8. L5: L layers reach L hops; how much of the wake is that? ---------- */
  // config: {line: [[x, hops], ...] cells on the centre line behind the body, wake_hops: [count of wake cells at 0, 1, 2 ... hops],
  //          wake_n, wake_x: [x0, x1], x: [lo, hi], y: [lo, hi], L: start value, max}
  function reach(root, c) {
    root.innerHTML = '<div class="row"><label>Layers (hops) <input type="range" min="1" max="' + c.max + '" step="1" value="' + c.L + '"> <b class="k"></b></label></div>' +
      '<div class="row marks"></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var slider = root.querySelector("input");
    [2, 6, 15].forEach(function (L) {
      var b = el("button", { type: "button" }, L + " layers");
      b.onclick = function () { slider.value = L; draw(); };
      root.querySelector(".marks").appendChild(b);
    });
    function draw() {
      var L = +slider.value;
      root.querySelector(".k").textContent = L;
      var ch = chart({ x: c.x, y: c.y, xticks: [1, 2, 3, 4, 5, 6, 7, 8], yticks: [0, 20, 40, 60, 80, 100, 120], band: [c.wake_x[0], c.wake_x[1], "wake"],
        xlabel: "x on the centre line behind the circle (body centre at 0)", ylabel: "hops from the wall" });
      var g = '<rect x="' + ch.L + '" y="' + ch.sy(Math.min(L, c.y[1])) + '" width="' + (ch.W - ch.L - ch.R) + '" height="' + (ch.sy(0) - ch.sy(Math.min(L, c.y[1]))) +
        '" fill="var(--s1)" opacity=".14"/>';
      var far = 0;
      c.line.forEach(function (p) {
        var ok = p[1] <= L;
        if (ok) far = Math.max(far, p[0]);
        g += ch.dot(p[0], p[1], 3.2, ok ? "var(--s1)" : "var(--muted)");
      });
      root.querySelector(".fig").innerHTML = svg(ch, g, "hop count from the wall along the centre line behind the circle");
      var n = 0;
      c.wake_hops.forEach(function (k, h) { if (h <= L) n += k; });
      root.querySelector(".msg").innerHTML = "With " + L + " layer" + (L > 1 ? "s" : "") + ", a cell hears from the wall only within " + L + " hop" + (L > 1 ? "s" : "") +
        ". Wake cells within reach: <b>" + n + " of " + c.wake_n + "</b> (" + fixed(100 * n / c.wake_n, 0) + "%). On the centre line it reaches x = " + fixed(far, 2) + ".";
    }
    slider.oninput = draw;
    draw();
  }

  /* ---------- 9. Two settings side by side, row by row (L6: two ways of feeding a point cloud model) ---------- */
  // config: {series: [{name, color}] (two or more), sets: [{name, max?, rows: [[label, [v1, v2, ...], [seeds1], [seeds2]], ...]}] (seeds optional; max overrides the groups' scale),
  //          groups: [{title, from, to, max}] row ranges drawn on one shared scale, unit: "%"}
  function pairs(root, c) {
    var si = 0;
    root.innerHTML = '<div class="row sets"></div><div class="row legend"></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var row = root.querySelector(".sets");
    c.sets.forEach(function (st, k) {
      var b = el("button", { type: "button" }, esc(st.name));
      b.onclick = function () { si = k; draw(); };
      row.appendChild(b);
    });
    root.querySelector(".legend").innerHTML = c.series.map(function (sr) {
      return '<span class="note"><span style="color:var(--' + sr.color + ')">■</span> ' + esc(sr.name) + "</span>";
    }).join(" ");
    function draw() {
      row.querySelectorAll("button").forEach(function (b, k) { b.setAttribute("aria-pressed", k === si ? "true" : "false"); });
      var st = c.sets[si], W = 340, L = 4, R = 62, bh = 15, y = 8, g = "";
      c.groups.forEach(function (gr) {
        g += '<text x="' + L + '" y="' + (y + 14) + '" font-size="14" font-weight="bold" fill="var(--fg)">' + esc(gr.title) + "</text>";
        y += 24;
        st.rows.slice(gr.from, gr.to).forEach(function (r) {
          if (gr.to - gr.from > 1) g += '<text x="' + L + '" y="' + (y + 12) + '" font-size="13" fill="var(--muted)">' + esc(r[0]) + "</text>";
          if (gr.to - gr.from > 1) y += 17;
          r[1].map(function (_, k) { return k; }).forEach(function (j) {
            var v = r[1][j], w = Math.max(1, (W - L - R) * Math.min(v, (st.max || gr.max)) / (st.max || gr.max)), col = "var(--" + c.series[j].color + ")";
            g += '<rect x="' + L + '" y="' + y + '" width="' + w + '" height="' + bh + '" fill="' + col + '" rx="2"><title>' + esc(c.series[j].name + ": " + fixed(v, 2) + c.unit) + "</title></rect>";
            var tx = L + w;
            (r[2 + j] || []).forEach(function (sv) {
              var x = L + (W - L - R) * Math.min(sv, (st.max || gr.max)) / (st.max || gr.max);
              tx = Math.max(tx, x);
              g += '<line x1="' + x + '" x2="' + x + '" y1="' + (y - 2) + '" y2="' + (y + bh + 2) + '" stroke="var(--fg)" stroke-width="1.5" opacity=".6"/>';
            });
            g += '<text x="' + (tx + 5) + '" y="' + (y + 12) + '" font-size="13" font-weight="bold" fill="var(--fg)">' + fixed(v, 2) + c.unit + "</text>";
            y += bh + 3;
          });
          y += 8;
        });
        y += 6;
      });
      root.querySelector(".fig").innerHTML = '<svg viewBox="0 0 ' + W + " " + y + '" role="img" aria-label="' + esc(st.name) + '">' + g + "</svg>";
      root.querySelector(".msg").textContent = st.note || "";
    }
    draw();
  }

  /* ---------- 10. Who gets the votes (L7: the same prediction under two weightings) ---------- */
  // config: {regions: [names] (three, colours s1..s3), fixed: [{label, parts}] always shown,
  //          dims: [{name, options: [{id, text}]}] (two), data: {"<id1>|<id2>": {label, parts, note}}}
  function share(root, c) {
    var pick = c.dims.map(function () { return 0; });
    root.innerHTML = c.dims.map(function (d, k) { return '<div class="row" data-dim="' + k + '"></div>'; }).join("") +
      '<div class="row legend"></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    c.dims.forEach(function (d, k) {
      var row = root.querySelector('[data-dim="' + k + '"]');
      d.options.forEach(function (o, j) {
        var b = el("button", { type: "button" }, esc(o.text));
        b.onclick = function () { pick[k] = j; draw(); };
        row.appendChild(b);
      });
    });
    root.querySelector(".legend").innerHTML = c.regions.map(function (r, k) {
      return '<span class="note"><span style="color:var(--s' + (k + 1) + ')">■</span> ' + esc(r) + "</span>";
    }).join(" ");
    function bar(label, parts, y, W, bold) {
      var g = '<text x="0" y="' + (y + 13) + '" font-size="13" ' + (bold ? 'font-weight="bold" fill="var(--fg)"' : 'fill="var(--muted)"') + ">" + esc(label) + "</text>";
      var x = 0, tot = parts.reduce(function (a, b) { return a + b; }, 0);
      y += 18;
      parts.forEach(function (v, k) {
        var w = W * v / tot;
        g += '<rect x="' + x + '" y="' + y + '" width="' + w + '" height="22" fill="var(--s' + (k + 1) + ')"><title>' + esc(c.regions[k] + ": " + fixed(100 * v / tot, 1) + "%") + "</title></rect>";
        if (w > 34) g += '<text x="' + (x + w / 2) + '" y="' + (y + 15) + '" font-size="12" font-weight="bold" fill="#fff" text-anchor="middle">' + fixed(100 * v / tot, 1) + "%</text>";
        x += w;
      });
      return [g, y + 32];
    }
    function draw() {
      c.dims.forEach(function (d, k) {
        root.querySelectorAll('[data-dim="' + k + '"] button').forEach(function (b, j) { b.setAttribute("aria-pressed", j === pick[k] ? "true" : "false"); });
      });
      var key = c.dims.map(function (d, k) { return d.options[pick[k]].id; }).join("|"), cur = c.data[key];
      var W = 340, y = 4, g = "", r;
      c.fixed.forEach(function (f) { r = bar(f.label, f.parts, y, W, false); g += r[0]; y = r[1]; });
      r = bar(cur.label, cur.parts, y + 6, W, true); g += r[0]; y = r[1];
      root.querySelector(".fig").innerHTML = '<svg viewBox="0 0 ' + W + " " + y + '" role="img" aria-label="' + esc(cur.label) + '">' + g + "</svg>";
      root.querySelector(".msg").textContent = cur.note || "";
    }
    draw();
  }

  /* ---------- 11. Paired intervals against 0 (L8: which model holds up) ---------- */
  // config: {sets: [{name, n, x: [lo, hi], ticks: [...], rows: [{label, mean, lo, hi}], note}], unit: " pts"}
  function ci(root, c) {
    var si = 0;
    root.innerHTML = '<div class="row sets"></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var row = root.querySelector(".sets");
    c.sets.forEach(function (st, k) {
      var b = el("button", { type: "button" }, esc(st.name));
      b.onclick = function () { si = k; draw(); };
      row.appendChild(b);
    });
    function draw() {
      row.querySelectorAll("button").forEach(function (b, k) { b.setAttribute("aria-pressed", k === si ? "true" : "false"); });
      var st = c.sets[si], W = 340, L = 8, R = 8, y = 6, g = "";
      var X = function (v) { return L + (W - L - R) * (v - st.x[0]) / (st.x[1] - st.x[0]); };
      var bottom;
      st.rows.forEach(function (r) {
        var m1 = r.label.split(" − ")[0];
        var verdict = r.lo <= 0 && 0 <= r.hi ? "cannot tell apart" : (r.hi < 0 ? m1 + " more accurate" : m1 + " worse");
        var col = r.lo <= 0 && 0 <= r.hi ? "var(--muted)" : (r.hi < 0 ? "var(--ok)" : "var(--bad)");
        g += '<text x="' + L + '" y="' + (y + 13) + '" font-size="13" font-weight="bold" fill="var(--fg)">' + esc(r.label) + "</text>";
        g += '<text x="' + L + '" y="' + (y + 29) + '" font-size="12" fill="' + col + '">' + fixed(r.lo, 2) + " to " + fixed(r.hi, 2) + c.unit + ": " + verdict + "</text>";
        y += 36;
        g += '<line x1="' + X(0) + '" x2="' + X(0) + '" y1="' + (y - 4) + '" y2="' + (y + 22) + '" stroke="var(--fg)" stroke-dasharray="3 3" opacity=".7"/>';
        g += '<line x1="' + X(r.lo) + '" x2="' + X(r.hi) + '" y1="' + (y + 8) + '" y2="' + (y + 8) + '" stroke="' + col + '" stroke-width="6" stroke-linecap="round"/>';
        g += '<circle cx="' + X(r.mean) + '" cy="' + (y + 8) + '" r="5.5" fill="var(--fg)"><title>mean ' + fixed(r.mean, 2) + c.unit + "</title></circle>";
        y += 26;
      });
      bottom = y;
      g += '<line x1="' + L + '" x2="' + (W - R) + '" y1="' + bottom + '" y2="' + bottom + '" stroke="var(--muted)"/>';
      st.ticks.forEach(function (t) {
        g += '<text x="' + X(t) + '" y="' + (bottom + 15) + '" font-size="11" fill="var(--muted)" text-anchor="middle">' + fixed(t, 0) + "</text>";
      });
      y = bottom + 20;
      root.querySelector(".fig").innerHTML = '<svg viewBox="0 0 ' + W + " " + y + '" role="img" aria-label="' + esc(st.name) + '">' + g + "</svg>";
      root.querySelector(".msg").textContent = st.note || "";
    }
    draw();
  }

  /* ---------- 12. Four starts, one stop (L9: residual histories of four initial fields) ---------- */
  // config: {shapes: [{name, note, series: [{name, color, steps, pts: [[step, log10 residual], ...]}]}],
  //          x: [0, max step], y: [lo, hi] in log10, stop: log10 of the stop line, stop_label}
  function starts(root, c) {
    var si = 0, show = c.shapes[0].series.map(function () { return true; });
    root.innerHTML = '<div class="row sets"></div><div class="row legend"></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var row = root.querySelector(".sets"), leg = root.querySelector(".legend");
    c.shapes.forEach(function (sh, k) {
      var b = el("button", { type: "button" }, esc(sh.name));
      b.onclick = function () { si = k; draw(); };
      row.appendChild(b);
    });
    c.shapes[0].series.forEach(function (s, k) {
      var b = el("button", { type: "button", "aria-pressed": "true" }, '<span style="color:var(--' + s.color + ')">●</span> ' + esc(s.name));
      b.onclick = function () { show[k] = !show[k]; b.setAttribute("aria-pressed", show[k] ? "true" : "false"); draw(); };
      leg.appendChild(b);
    });
    function draw() {
      row.querySelectorAll("button").forEach(function (b, k) { b.setAttribute("aria-pressed", k === si ? "true" : "false"); });
      var sh = c.shapes[si], yt = [];
      for (var t = Math.ceil(c.y[0]); t <= c.y[1]; t += 2) yt.push(t);
      var ch = chart({ w: 480, h: 330, x: c.x, y: c.y, xticks: [0, 200, 400, 600, 800, 1000].filter(function (t) { return t <= c.x[1]; }),
        yticks: yt, yfmt: function (t) {
          var sup = { "-": "⁻", "0": "⁰", "1": "¹", "2": "²", "3": "³", "4": "⁴", "5": "⁵", "6": "⁶", "7": "⁷", "8": "⁸", "9": "⁹" };
          return t === 0 ? "1" : "10" + String(t).split("").map(function (ch) { return sup[ch]; }).join("");
        },
        xlabel: "iteration step", ylabel: "pressure residual" }), g = "";
      g += '<line x1="' + ch.sx(c.x[0]) + '" x2="' + ch.sx(c.x[1]) + '" y1="' + ch.sy(c.stop) + '" y2="' + ch.sy(c.stop) + '" stroke="var(--fg)" stroke-dasharray="5 4" opacity=".6"/>' +
        '<text x="' + (ch.sx(c.x[0]) + 6) + '" y="' + (ch.sy(c.stop) - 6) + '" font-size="12" fill="var(--muted)">' + esc(c.stop_label) + "</text>";
      var lines = [];
      sh.series.forEach(function (s, k) {
        if (!show[k]) return;
        var col = "var(--" + s.color + ")", last = s.pts[s.pts.length - 1];
        g += ch.line(s.pts, col, 2.5);
        g += ch.dot(last[0], last[1], 5.5, col, null, s.name + ": " + s.steps + " steps");
        lines.push(s.name + " " + s.steps);
      });
      root.querySelector(".fig").innerHTML = svg(ch, g, sh.name);
      root.querySelector(".msg").textContent = (lines.length ? "Steps to stop: " + lines.join(", ") + ". " : "Tap a start to show it. ") + (sh.note || "");
    }
    draw();
  }

  /* ---------- 13. Ask the service (L10: the written answer rules on the parameter plane) ---------- */
  // config: {train: [[z1, z2], ...], card: [{name, z: [z1, z2], err}], edge: 0.05}
  // Sliders give the aspect ratio (log scale) and the corner ratio; two switches break the format or the version.
  function ask(root, c) {
    root.innerHTML =
      '<div class="row"><label>Aspect ratio <input type="range" class="ar" min="-2" max="2" step="0.01" value="0"> <b class="k ark"></b></label></div>' +
      '<div class="row"><label>Corner ratio <input type="range" class="rho" min="0" max="1.2" step="0.005" value="0.625"> <b class="k rhok"></b></label></div>' +
      '<div class="row sw"></div><div class="fig"></div><p class="msg" aria-live="polite"></p>';
    var ar = root.querySelector(".ar"), rho = root.querySelector(".rho"), units = "D", ver = true;
    var sw = root.querySelector(".sw");
    var bu = el("button", { type: "button", "aria-pressed": "false" }, "units written as m");
    bu.onclick = function () { units = units === "D" ? "m" : "D"; bu.setAttribute("aria-pressed", units === "m" ? "true" : "false"); draw(); };
    var bv = el("button", { type: "button", "aria-pressed": "false" }, "another model version");
    bv.onclick = function () { ver = !ver; bv.setAttribute("aria-pressed", ver ? "false" : "true"); draw(); };
    sw.appendChild(bu); sw.appendChild(bv);
    ar.oninput = rho.oninput = draw;
    function draw() {
      var a = Math.pow(2, +ar.value), r = +rho.value;
      root.querySelector(".ark").textContent = fixed(a, 2);
      root.querySelector(".rhok").textContent = fixed(r, 3);
      var z1 = (Math.log(a) / Math.LN2 + 1) / 2, z2 = (r - 0.25) / 0.75, ans, why = "";
      if (units !== "D") { ans = "refuse"; why = "format: the only unit accepted is D"; }
      else if (!ver) { ans = "refuse"; why = "version: the service only answers for its own model"; }
      else if (z1 < 0 || z1 > 1 || z2 < 0 || z2 > 1) { ans = "refuse"; why = "out of range"; }
      else if (Math.min(z1, 1 - z1, z2, 1 - z2) < c.edge) { ans = "answer + warning"; why = "near the edge"; }
      else ans = "answer";
      var W = 340, P = 26, lo = -0.3, hi = 1.3, inner = W - 2 * P;       // plane from z = -0.3 to 1.3 on both axes
      var sx = function (z) { return P + (z - lo) / (hi - lo) * inner; }, sy = function (z) { return 8 + (hi - z) / (hi - lo) * inner; };
      var H = 8 + inner + 26, g = "";
      g += '<rect x="' + sx(0) + '" y="' + sy(1) + '" width="' + (sx(1) - sx(0)) + '" height="' + (sy(0) - sy(1)) + '" fill="var(--hit)"/>';
      g += '<rect x="' + sx(c.edge) + '" y="' + sy(1 - c.edge) + '" width="' + (sx(1 - c.edge) - sx(c.edge)) + '" height="' + (sy(c.edge) - sy(1 - c.edge)) + '" fill="var(--card)"/>';
      g += '<rect x="' + sx(0) + '" y="' + sy(1) + '" width="' + (sx(1) - sx(0)) + '" height="' + (sy(0) - sy(1)) + '" fill="none" stroke="var(--fg)" stroke-width="1.5"/>';
      c.train.forEach(function (p) { g += '<circle cx="' + sx(p[0]) + '" cy="' + sy(p[1]) + '" r="2.6" fill="var(--muted)"/>'; });
      var near = c.card.map(function (v) { return { v: v, d: Math.hypot(v.z[0] - z1, v.z[1] - z2) }; })
        .sort(function (p, q) { return p.d - q.d || (p.v.name < q.v.name ? -1 : 1); }).slice(0, 4);
      var answered = ans !== "refuse";
      c.card.forEach(function (v) {
        var hit = answered && near.some(function (n) { return n.v === v; });
        g += '<rect x="' + (sx(v.z[0]) - 4) + '" y="' + (sy(v.z[1]) - 4) + '" width="8" height="8" fill="' + (hit ? "var(--s1)" : "none") + '" stroke="var(--s1)" stroke-width="1.5"><title>' + esc(v.name + ": drag error " + fixed(v.err, 2) + "%") + "</title></rect>";
      });
      var cx = Math.max(lo + 0.02, Math.min(hi - 0.02, z1)), cy = Math.max(lo + 0.02, Math.min(hi - 0.02, z2));
      g += '<circle cx="' + sx(cx) + '" cy="' + sy(cy) + '" r="7" fill="' + (ans === "refuse" ? "var(--bad)" : ans === "answer" ? "var(--ok)" : "var(--s3)") + '" stroke="var(--card)" stroke-width="2"/>';
      g += '<text x="' + sx(0.5) + '" y="' + (H - 6) + '" font-size="12" text-anchor="middle" fill="var(--muted)">z1 (aspect ratio)</text>';
      g += '<text x="12" y="' + sy(0.5) + '" font-size="12" text-anchor="middle" fill="var(--muted)" transform="rotate(-90 12 ' + sy(0.5) + ')">z2 (corner ratio)</text>';
      root.querySelector(".fig").innerHTML = '<svg viewBox="0 0 ' + W + " " + H + '" role="img" aria-label="parameter plane">' + g + "</svg>";
      var msg = ans.toUpperCase() + (why ? " (" + why + ")" : "") + ". z1 = " + fixed(z1, 3) + ", z2 = " + fixed(z2, 3) + ".";
      if (answered) {
        var e = near.map(function (n) { return n.v.err; }).sort(function (p, q) { return p - q; });
        msg += " Nearest validation shapes " + near.map(function (n) { return n.v.name; }).join(", ") + ": drag error median " +
          fixed((e[1] + e[2]) / 2, 2) + "%, max " + fixed(e[3], 2) + "% (not the error of this request).";
      } else msg += " No number at all.";
      root.querySelector(".msg").textContent = msg;
    }
    draw();
  }

  var KINDS = { bet: bet, term: term, pack: pack, plot: plot, wall: wall, stop: stop, trip: trip, reach: reach, pairs: pairs, share: share, ci: ci, starts: starts, ask: ask };
  document.querySelectorAll("[data-pai]").forEach(function (root) {
    try { KINDS[root.dataset.pai](root, JSON.parse(root.dataset.config)); root.classList.add("widget"); }
    catch (e) { root.innerHTML = '<p class="note">This figure needs JavaScript.</p>'; }
  });
})();
