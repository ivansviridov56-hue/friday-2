// Running line of the music tooltip (stage 19e-1). Loaded before music_orb.js, which calls updateTipMarquee.
// A title or artist that does not fit slides to its end and back while the tooltip is shown (CSS does the
// moving). Here only the distance and the length of one round are worked out, and only when they change.
const MARQUEE_PX_PER_S = 35;
const MARQUEE_MOVING_SHARE = 0.35; // share of one round spent moving, the rest is holding still
const MARQUEE_MIN_S = 4;
function updateTipMarquee(tip) {
  tip.querySelectorAll(".tip-line").forEach((line) => {
    const overflow = Math.max(0, Math.ceil(line.scrollWidth - line.clientWidth));
    if (line.dataset.overflow === String(overflow)) {
      return;
    }
    line.dataset.overflow = String(overflow);
    line.classList.toggle("marquee", overflow > 1);
    if (overflow > 1) {
      const seconds = Math.max(MARQUEE_MIN_S, overflow / MARQUEE_PX_PER_S / MARQUEE_MOVING_SHARE);
      line.style.setProperty("--marq-shift", "-" + overflow + "px");
      line.style.setProperty("--marq-dur", seconds.toFixed(1) + "s");
    }
  });
}
