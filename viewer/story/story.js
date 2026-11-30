// Explainer page: scroll-triggered reveals and the problem card typing itself out.
// No network, no storage. With prefers-reduced-motion (or no IntersectionObserver) nothing animates and the
// page keeps its final state, which is also what the HTML shows without this script.
(function () {
  "use strict";
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce || !("IntersectionObserver" in window)) return;

  var root = document.documentElement;
  root.classList.add("motion");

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

  function onEnter(el) {
    el.classList.add("in");
    if (el.id === "problem") {
      var pre = document.getElementById("rx");
      if (pre) typeOut(pre);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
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
