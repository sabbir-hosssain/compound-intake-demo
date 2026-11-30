// Explainer page: scroll-triggered reveals, the problem card typing itself out, and the pipeline (section 4)
// played from the committed replay traces. Fetches only same-origin traces/; no storage.
// With prefers-reduced-motion (or no IntersectionObserver) nothing animates: every diagram is drawn in its
// final state. Without this script the HTML text equivalents still tell the whole story.
(function () {
  "use strict";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var motion = !reduce && "IntersectionObserver" in window;
  if (motion) document.documentElement.classList.add("motion");

  // --- 2 the problem card ---------------------------------------------------------------------------

  function typeOut(pre) {
    var walker = document.createTreeWalker(pre, NodeFilter.SHOW_TEXT);
    var nodes = [];
    while (walker.nextNode()) nodes.push({ node: walker.currentNode, text: walker.currentNode.nodeValue });
    nodes.forEach(function (n) { n.node.nodeValue = ""; });
    pre.classList.add("typing");
    pre.setAttribute("aria-busy", "true");
    var i = 0, pos = 0;
    function finish() {
      nodes.forEach(function (n) { n.node.nodeValue = n.text; });
      pre.querySelectorAll(".q").forEach(function (q) { q.classList.add("shown"); });
      pre.removeAttribute("aria-busy");
    }
    function tick() {
      if (i >= nodes.length) return finish();
      var n = nodes[i];
      pos += 2;
      n.node.nodeValue = n.text.slice(0, pos);
      if (pos >= n.text.length) {
        var mark = n.node.parentNode;
        if (mark.classList && mark.classList.contains("q")) mark.classList.add("shown");
        i += 1;
        pos = 0;
      }
      window.setTimeout(tick, 22);
    }
    tick();
  }

  // --- 4 the pipeline -------------------------------------------------------------------------------
  // Stage order, names and kinds come from trace.pipeline; flags from trace.stages[key].flags; whether
  // CONFIRM is open from trace.review.confirm_blockers. Flags are only ever appended to the tray. Switching
  // scenario discards the whole view and draws it again from the other trace.

  var MODEL_KIND = "LLM"; // the dashed "model → record" arrow starts at stages of this kind
  var CONFIRM = "CONFIRM";
  var STEP_MS = 750;
  var pipe = { traces: [], sc: 0, timer: null, seen: false, step: -1, host: null, body: null, buttons: [] };

  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&apos;" }[c];
    });
  }
  function kindClass(kind) { return "k-" + String(kind).toLowerCase(); }
  function stageFlags(trace, stage) {
    var data = trace.stages[stage.key];
    return data && Array.isArray(data.flags) ? data.flags : [];
  }
  var NARROW = "(max-width: 960px)"; // at or below this the pipeline is drawn as a column
  function narrow() { return !!(window.matchMedia && window.matchMedia(NARROW).matches); }

  function geometry(n, thin) {
    var nodes = [], i, w, h, gap;
    if (!thin) {
      w = 104; h = 64; gap = 16;
      for (i = 0; i < n; i++) nodes.push({ x: 8 + i * (w + gap), y: 8, w: w, h: h });
      var last = nodes[n - 1];
      return { thin: false, nodes: nodes, audit: { x: last.x, y: 150, w: w, h: 50 }, W: last.x + w + 8, H: 210 };
    }
    w = 212; h = 40; gap = 14;
    for (i = 0; i < n; i++) nodes.push({ x: 8, y: 8 + i * (h + gap), w: w, h: h });
    var end = nodes[n - 1];
    var audit = { x: 8, y: end.y + h + 44, w: w, h: 46 };
    return { thin: true, nodes: nodes, audit: audit, W: 324, H: audit.y + audit.h + 8 };
  }

  function nameLines(name, thin) {
    var words = String(name).split(" ");
    if (thin || words.length < 2 || name.length <= 10) return [name];
    return [words[0], words.slice(1).join(" ")];
  }

  function nodeSvg(stage, i, box, thin, lit) {
    var cls = "pnode " + kindClass(stage.kind) + (lit ? " on" : "");
    var out = '<g class="' + cls + '" data-i="' + i + '">';
    out += '<rect x="' + box.x + '" y="' + box.y + '" width="' + box.w + '" height="' + box.h + '" rx="9"/>';
    if (thin) {
      out += '<text class="pname" x="' + (box.x + 12) + '" y="' + (box.y + 25) + '">' + esc(stage.name) + "</text>";
      out += '<text class="pkind" x="' + (box.x + box.w - 10) + '" y="' + (box.y + 24) + '" text-anchor="end">' + esc(stage.kind) + "</text>";
    } else {
      var cx = box.x + box.w / 2;
      out += '<text class="pkind" x="' + cx + '" y="' + (box.y + 18) + '" text-anchor="middle">' + esc(stage.kind) + "</text>";
      nameLines(stage.name, thin).forEach(function (line, j) {
        out += '<text class="pname" x="' + cx + '" y="' + (box.y + 36 + j * 15) + '" text-anchor="middle">' + esc(line) + "</text>";
      });
    }
    return out + "</g>";
  }

  function link(a, b, thin) {
    if (thin) return '<line class="plink" x1="' + (a.x + 30) + '" y1="' + (a.y + a.h) + '" x2="' + (b.x + 30) + '" y2="' + (b.y - 2) + '" marker-end="url(#pipe-arrow)"/>';
    return '<line class="plink" x1="' + (a.x + a.w) + '" y1="' + (a.y + a.h / 2) + '" x2="' + (b.x - 2) + '" y2="' + (b.y + b.h / 2) + '" marker-end="url(#pipe-arrow)"/>';
  }

  function stopSign(cx, cy) {
    return '<g class="stop"><circle cx="' + cx + '" cy="' + cy + '" r="11"/><line x1="' + (cx - 7) + '" y1="' + (cy + 7) + '" x2="' + (cx + 7) + '" y2="' + (cy - 7) + '"/></g>';
  }

  // The dashed path from every model stage towards the audit log; it ends at a stop sign short of the box.
  function blockedArrow(g, models) {
    var a = g.audit, out = '<g class="blocked">', d = "";
    if (!g.thin) {
      var lane = a.y + a.h / 2, stopX = a.x - 26;
      models.forEach(function (b) { d += "M" + (b.x + b.w / 2) + " " + (b.y + b.h) + "V" + lane + " "; });
      var x0 = models[0].x + models[0].w / 2;
      d += "M" + x0 + " " + lane + "H" + (stopX - 14);
      out += '<path class="dash" d="' + d + '"/>' + stopSign(stopX, lane);
      out += '<text class="dash-label" x="' + ((x0 + stopX) / 2) + '" y="' + (lane - 9) + '" text-anchor="middle">model → record: no code path</text>';
    } else {
      var laneX = g.W - 34, mid = a.y + a.h / 2, sx = a.x + a.w + 20;
      models.forEach(function (b) { d += "M" + (b.x + b.w) + " " + (b.y + b.h / 2) + "H" + laneX + " "; });
      d += "M" + laneX + " " + (models[0].y + models[0].h / 2) + "V" + mid + "H" + (sx + 14);
      out += '<path class="dash" d="' + d + '"/>' + stopSign(sx, mid);
      out += '<text class="dash-label" transform="translate(' + (laneX + 14) + " " + ((models[0].y + mid) / 2) + ') rotate(90)" text-anchor="middle">model → record: no code path</text>';
    }
    return out + "</g>";
  }

  function pipelineSvg(trace, lit) {
    var stages = trace.pipeline, g = geometry(stages.length, narrow()), last = g.nodes[stages.length - 1];
    var models = g.nodes.filter(function (_, i) { return stages[i].kind === MODEL_KIND; });
    var label = trace.scenario.label;
    var out = '<svg class="pipe-svg' + (g.thin ? " thin" : "") + '" viewBox="0 0 ' + g.W + " " + g.H + '" role="img" aria-labelledby="pipe-t pipe-d">';
    out += '<title id="pipe-t">The pipeline, stage by stage: ' + esc(label) + " recorded case</title>";
    out += '<desc id="pipe-d">' + esc(stages.map(function (s) { return s.name + " (" + s.kind + ")"; }).join(", then ")) +
      ". Only the last stage writes to the audit log. A dashed arrow from the model stages towards the audit log is stopped: there is no code path from model output to the record.</desc>";
    out += '<defs><marker id="pipe-arrow" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L8 4L0 8z"/></marker></defs>';
    for (var i = 1; i < stages.length; i++) out += link(g.nodes[i - 1], g.nodes[i], g.thin);
    if (models.length) out += blockedArrow(g, models);
    var ax = last.x + (g.thin ? 30 : last.w / 2);
    out += '<line class="commit" x1="' + ax + '" y1="' + (last.y + last.h) + '" x2="' + ax + '" y2="' + (g.audit.y - 2) + '" marker-end="url(#pipe-arrow)"/>';
    out += '<text class="commit-label" x="' + (g.thin ? ax + 8 : ax - 8) + '" y="' + ((last.y + last.h + g.audit.y) / 2 + 4) +
      '" text-anchor="' + (g.thin ? "start" : "end") + '">the only write</text>';
    out += '<g class="audit"><rect x="' + g.audit.x + '" y="' + g.audit.y + '" width="' + g.audit.w + '" height="' + g.audit.h + '" rx="9"/>';
    out += '<text x="' + (g.audit.x + g.audit.w / 2) + '" y="' + (g.audit.y + g.audit.h / 2 - 2) + '" text-anchor="middle">Audit log</text>';
    out += '<text class="sub" x="' + (g.audit.x + g.audit.w / 2) + '" y="' + (g.audit.y + g.audit.h / 2 + 12) + '" text-anchor="middle">hash-chained</text></g>';
    stages.forEach(function (s, j) { out += nodeSvg(s, j, g.nodes[j], g.thin, lit); });
    return out + "</svg>";
  }

  function actionsHtml(trace) {
    var blockers = trace.review.confirm_blockers || [];
    var items = Object.keys(trace.review.reason_codes).map(function (action) {
      var off = action === CONFIRM && blockers.length > 0;
      return '<li class="act' + (off ? " off" : "") + '">' + esc(action) + (off ? ' <span class="act-state">disabled</span>' : "") + "</li>";
    }).join("");
    var why = blockers.length
      ? '<p class="blockers">' + esc(blockers.join(" ")) + "</p>"
      : '<p class="blockers ok">No blocker: the pharmacist may confirm after reviewing.</p>';
    return '<ul class="acts" aria-label="The pharmacist\'s actions">' + items + "</ul>" + why;
  }

  function summary(trace) {
    var stages = trace.pipeline, parts = [], blockers = trace.review.confirm_blockers || [];
    stages.forEach(function (s) {
      stageFlags(trace, s).forEach(function (f) { parts.push(f.rule_id + " (" + f.severity + ", added by " + s.name + ")"); });
    });
    var text = trace.scenario.label + " recorded case: " + (parts.length ? "flags raised: " + parts.join("; ") + "." : "no flags raised.");
    text += blockers.length ? " " + CONFIRM + " is disabled: " + blockers.join(" ") : " " + CONFIRM + " is available to the pharmacist.";
    return text;
  }

  function addFlags(trace, i) {
    var stage = trace.pipeline[i], list = pipe.body.querySelector(".tray-list");
    stageFlags(trace, stage).forEach(function (f) {
      var li = document.createElement("li");
      li.className = "tray-flag sev-" + String(f.severity).toLowerCase();
      li.innerHTML = '<span class="tray-id">' + esc(f.rule_id) + '</span> <span class="tray-sev">' + esc(f.severity) +
        '</span><span class="tray-msg">' + esc(f.message) + '</span><span class="tray-by">Added by ' + esc(stage.name) + "</span>";
      list.appendChild(li);
      var node = pipe.body.querySelector('.pnode[data-i="' + i + '"]');
      if (node) node.classList.add("flagged");
    });
  }

  function light(i) {
    var trace = pipe.traces[pipe.sc], node = pipe.body.querySelector('.pnode[data-i="' + i + '"]');
    if (node) node.classList.add("on");
    addFlags(trace, i);
    pipe.step = i;
    if (i === trace.pipeline.length - 1) finishView(trace);
  }

  function finishView(trace) {
    pipe.body.querySelector(".gate-panel").classList.add("on");
    pipe.body.querySelector(".pipe-svg").classList.add("tried");
    pipe.body.querySelector(".pipe-status").textContent = summary(trace);
  }

  // Discard the whole view and draw it again for the current scenario: final state, or ready to play.
  function buildView(animate) {
    window.clearTimeout(pipe.timer);
    var trace = pipe.traces[pipe.sc];
    pipe.step = -1;
    pipe.body.innerHTML =
      '<p class="pipe-blurb">' + esc(trace.scenario.blurb) + "</p>" +
      '<div class="pipe-wrap">' + pipelineSvg(trace, !animate) + "</div>" +
      '<div class="pipe-lower">' +
      '<div class="tray"><h3>Flag tray</h3><ul class="tray-list" aria-label="Flags raised"></ul>' +
      '<p class="tray-empty">No flags raised in this case.</p><p class="tray-note">Flags are only ever added. None leaves the tray.</p></div>' +
      '<div class="gate-panel"><h3>At the gate</h3>' + actionsHtml(trace) + "</div></div>" +
      '<p class="pipe-status" aria-live="polite"></p>';
    if (!animate) {
      trace.pipeline.forEach(function (_, i) { light(i); });
      return;
    }
    function next() {
      light(pipe.step + 1);
      if (pipe.step < trace.pipeline.length - 1) pipe.timer = window.setTimeout(next, STEP_MS);
    }
    pipe.timer = window.setTimeout(next, 300);
  }

  function select(i) {
    pipe.sc = i;
    pipe.buttons.forEach(function (b, j) { b.setAttribute("aria-pressed", j === i ? "true" : "false"); });
    buildView(motion && pipe.seen);
  }

  function buildControls() {
    var bar = document.createElement("div");
    bar.className = "pipe-controls";
    bar.setAttribute("role", "group");
    bar.setAttribute("aria-label", "Recorded case to play");
    pipe.traces.forEach(function (trace, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "seg-btn";
      b.textContent = trace.scenario.label;
      b.setAttribute("aria-pressed", i === pipe.sc ? "true" : "false");
      b.addEventListener("click", function () { select(i); });
      pipe.buttons.push(b);
      bar.appendChild(b);
    });
    if (motion) {
      var again = document.createElement("button");
      again.type = "button";
      again.className = "seg-btn replay";
      again.textContent = "Play again";
      again.addEventListener("click", function () { buildView(true); });
      bar.appendChild(again);
    }
    pipe.host.appendChild(bar);
    pipe.body = document.createElement("div");
    pipe.body.className = "pipe-body";
    pipe.host.appendChild(pipe.body);
  }

  function getJson(response) {
    if (!response.ok) throw new Error(response.status);
    return response.json();
  }

  function initPipeline() {
    pipe.host = document.getElementById("pipeline-stage");
    if (!pipe.host) return;
    Promise.all([
      fetch("traces/clean.json").then(getJson),
      fetch("traces/unsafe.json").then(getJson),
    ]).then(function (traces) {
      pipe.traces = traces;
      buildControls();
      buildView(motion && pipe.seen);
      if (window.matchMedia) {
        var mq = window.matchMedia(NARROW);
        var redraw = function () { buildView(false); };
        if (mq.addEventListener) mq.addEventListener("change", redraw);
      }
    }).catch(function () {
      pipe.host.innerHTML = '<p class="caption">The animated pipeline needs the recorded traces, which could not be loaded here. The list below tells the same story in words.</p>';
    });
  }

  function startPipeline() {
    if (pipe.seen) return;
    pipe.seen = true;
    if (pipe.body && pipe.traces.length) buildView(true);
  }

  // --- 6 evidence, 7 build: every figure comes from story/facts.json --------------------------------
  // index.html holds the copy and marks each slot with data-fact="<id>"; data-show picks what to print
  // (default: count, rate, interval and a bar). This code writes no number of its own: tests check that no
  // digit in this file can reach the page as text. Milestones are the "build" facts that name one.

  var facts = {};
  function fact(id) { return facts[id]; }

  function sectionName(locator) {
    return String(locator.section).replace(/^#+\s*/, "").replace(/\s*\(.*\)\s*$/, "");
  }

  // Decorative: the rate as a bar, the interval as a pale band behind it. The numbers are in the text.
  function bar(f) {
    var track = document.createElement("span"), band = document.createElement("span"), fill = document.createElement("span");
    track.className = "bar";
    track.setAttribute("aria-hidden", "true");
    band.className = "bar-ci";
    fill.className = "bar-fill";
    var ci = /^\[(\d+)–(\d+)\]$/.exec(f.interval || "");
    if (ci) {
      band.style.left = ci[1] + "%";
      band.style.width = (ci[2] - ci[1]) + "%";
    }
    fill.style.width = parseFloat(f.rate) + "%";
    track.appendChild(band);
    track.appendChild(fill);
    return track;
  }

  function renderFact(el, f, show) {
    if (!f) return;
    if (show === "count") el.textContent = f.count || f.value;
    else if (show === "value") el.textContent = f.value;
    else if (show === "tag") el.textContent = f.tag || "";
    else if (show === "run") el.textContent = "LIVE run " + f.locator.row;
    else {
      el.innerHTML = '<span class="num">' + esc(f.count || f.value) + "</span>" +
        (f.rate ? ' <span class="rate">' + esc(f.rate) + "</span>" : "") +
        (f.interval ? ' <span class="ival">' + esc(f.interval) + "</span>" : "");
      if (f.rate) el.appendChild(bar(f));
    }
  }

  function tileSources(list) {
    var parts = [];
    list.forEach(function (f) {
      var part = f.source + " · " + sectionName(f.locator);
      if (parts.indexOf(part) < 0) parts.push(part);
    });
    return "Source: " + parts.join("; ");
  }

  function cellSources(list) {
    var groups = {}, order = [];
    list.forEach(function (f) {
      var key = f.source + ", row " + f.locator.row;
      if (!groups[key]) { groups[key] = []; order.push(key); }
      if (groups[key].indexOf(f.locator.column) < 0) groups[key].push(f.locator.column);
    });
    return "Source: " + order.map(function (k) { return k + " (" + groups[k].join(", ") + ")"; }).join("; ");
  }

  function renderTimeline(list) {
    var ol = document.getElementById("built-timeline");
    if (!ol) return;
    var byMilestone = {}, order = [];
    list.forEach(function (f) {
      if (f.group !== "build" || !f.milestone) return;
      if (!byMilestone[f.milestone]) { byMilestone[f.milestone] = []; order.push(f.milestone); }
      byMilestone[f.milestone].push(f);
    });
    order.forEach(function (name) {
      var li = document.createElement("li");
      li.className = "ms";
      li.innerHTML = '<span class="ms-name">' + esc(name) + '</span><dl class="ms-counts">' +
        byMilestone[name].map(function (f) {
          return "<div><dt>" + esc(f.label) + "</dt><dd>" + esc(f.value) + "</dd></div>";
        }).join("") + "</dl>";
      ol.appendChild(li);
    });
  }

  function present(list) { return list.filter(function (f) { return !!f; }); }

  function initFacts() {
    var tiles = document.getElementById("evidence-tiles");
    if (!tiles) return;
    fetch("story/facts.json").then(getJson).then(function (data) {
      data.facts.forEach(function (f) { facts[f.id] = f; });
      document.querySelectorAll("[data-fact]").forEach(function (el) {
        renderFact(el, fact(el.getAttribute("data-fact")), el.getAttribute("data-show"));
      });
      document.querySelectorAll(".tile").forEach(function (tile) {
        var src = tile.querySelector(".tile-src");
        var shown = [].map.call(tile.querySelectorAll("dd[data-fact]"), function (el) { return fact(el.getAttribute("data-fact")); });
        if (src) src.textContent = tileSources(present(shown));
      });
      document.querySelectorAll("[data-src]").forEach(function (el) {
        el.textContent = cellSources(present(el.getAttribute("data-src").split(" ").map(fact)));
      });
      renderTimeline(data.facts);
    }).catch(function () {
      var note = document.createElement("p");
      note.className = "caption";
      note.textContent = "The figures come from story/facts.json, which could not be loaded here. The text below still says what each tile measures.";
      tiles.parentNode.insertBefore(note, tiles);
    });
  }

  // The agent loop (section 7) is static SVG in index.html, drawn in its final state; CSS animates it once
  // the section scrolls in. These buttons only pick which path to highlight.
  var LOOP_VARIANTS = [
    { key: "all", label: "Whole loop", say: "The whole loop: architect, orchestrator, builder, reviewer, CI, merge, STATE.md." },
    { key: "fix", label: "Fix round", say: "Fix round: the reviewer or CI sends the change back to the builder, who fixes it on the same branch." },
    { key: "esc", label: "blocked:architect", say: "Escalation: the builder stops and the issue is labelled blocked:architect, for example when the fix needs a protected path." },
  ];

  function initLoop() {
    var fig = document.getElementById("built-loop"), bar = document.getElementById("loop-controls");
    var status = document.getElementById("loop-status");
    if (!fig || !bar) return;
    var section = document.getElementById("built");
    fig.addEventListener("animationend", function (e) {
      var cls = e.target.classList;
      if (section && cls && cls.contains("variant")) section.classList.add("loop-done");
    });
    var buttons = [];
    LOOP_VARIANTS.forEach(function (v) {
      var b = document.createElement("button");
      b.type = "button";
      b.className = "seg-btn";
      b.textContent = v.label;
      b.setAttribute("aria-pressed", v.key === fig.getAttribute("data-variant") ? "true" : "false");
      b.addEventListener("click", function () {
        fig.setAttribute("data-variant", v.key);
        buttons.forEach(function (o) { o.setAttribute("aria-pressed", o === b ? "true" : "false"); });
        if (status) status.textContent = v.say;
      });
      buttons.push(b);
      bar.appendChild(b);
    });
  }

  // --- scroll triggers ------------------------------------------------------------------------------

  function onEnter(el) {
    el.classList.add("in");
    if (el.id === "problem") {
      var pre = document.getElementById("rx");
      if (pre) typeOut(pre);
    }
    if (el.id === "pipeline") startPipeline();
  }

  document.addEventListener("DOMContentLoaded", function () {
    initPipeline();
    initFacts();
    initLoop();
    if (!motion) return;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        io.unobserve(e.target);
        onEnter(e.target);
      });
    }, { threshold: 0, rootMargin: "0px 0px -15% 0px" });
    document.querySelectorAll(".reveal").forEach(function (el) { io.observe(el); });
  });
})();
