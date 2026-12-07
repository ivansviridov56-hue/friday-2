// Debug only (FRIDAY_PERF=1, injected by friday/perf_probe.py, not loaded by index.html).
// Collects timings into a buffer that Python reads. No track text is collected.
(function () {
  if (window.__fridayPerf) {
    return;
  }
  const t0 = performance.now();
  const buf = [];
  function log(kind, detail) {
    buf.push(Math.round(performance.now() - t0) + "ms " + kind + (detail ? " " + detail : ""));
    if (buf.length > 300) {
      buf.shift();
    }
  }
  try {
    new PerformanceObserver((list) => {
      list.getEntries().forEach((e) => log("longtask", Math.round(e.duration) + "ms"));
    }).observe({ entryTypes: ["longtask"] });
  } catch (error) { /* not supported */ }
  try {
    new PerformanceObserver((list) => {
      list.getEntries().forEach((e) => {
        const scripts = (e.scripts || []).reduce((sum, item) => sum + item.duration, 0);
        const styleLayout = e.styleAndLayoutStart ? e.startTime + e.duration - e.styleAndLayoutStart : 0;
        const beforeRender = e.renderStart ? e.renderStart - e.startTime : 0;
        log(
          "long-animation-frame",
          Math.round(e.duration) + "ms blocking=" + Math.round(e.blockingDuration || 0) +
            "ms scripts=" + Math.round(scripts) + "ms before-render=" + Math.round(beforeRender) +
            "ms style+layout+paint=" + Math.round(styleLayout) + "ms"
        );
      });
    }).observe({ type: "long-animation-frame", buffered: false });
  } catch (error) { /* not supported */ }
  let last = performance.now();
  function tick(now) {
    const gap = now - last;
    last = now;
    if (gap > 40) {
      log("frame-gap", Math.round(gap) + "ms");
    }
    requestAnimationFrame(tick);
  }
  requestAnimationFrame(tick);
  window.addEventListener("focus", () => log("window focus"));
  window.addEventListener("blur", () => log("window blur"));
  document.addEventListener("visibilitychange", () => log("visibilitychange", document.visibilityState));
  log("start hasFocus=" + document.hasFocus());
  const orb = document.getElementById("music-orb");
  const tip = document.getElementById("music-tooltip");
  if (orb) {
    ["pointerenter", "pointerleave", "pointerdown", "click"].forEach((name) => {
      orb.addEventListener(name, () => log("EVENT", name, "hasFocus=" + document.hasFocus()), true);
    });
    new MutationObserver(() => log("orb-class", orb.className)).observe(orb, { attributes: true, attributeFilter: ["class"] });
  }
  if (tip) {
    ["transitionstart", "transitionend"].forEach((name) => {
      tip.addEventListener(name, (e) => log("tooltip " + name, e.propertyName));
    });
    new MutationObserver(() => log("tooltip-class", tip.className)).observe(tip, { attributes: true, attributeFilter: ["class"] });
  }
  window.__fridayPerf = {
    drain() {
      return buf.splice(0).join("\n");
    },
  };
  log("probe-installed");
})();
