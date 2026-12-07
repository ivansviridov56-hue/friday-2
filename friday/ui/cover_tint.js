// Colour of the current cover on the music circle and its tooltip (stage 19e-2).
// Python sends "r, g, b" (friday/cover_color.py); CSS does the colouring and the fade.
// Loaded before music_orb.js, which calls window.fridayTint.clear() when the circle hides.
(function () {
  const RGB = /^(\d{1,3}), (\d{1,3}), (\d{1,3})$/;
  let instantTimer = 0;
  function wrap() {
    return document.getElementById("music-orb-wrap");
  }
  window.fridayTint = {
    set(rgb) {
      const box = wrap();
      const match = typeof rgb === "string" ? RGB.exec(rgb) : null;
      if (!box || !match || match.slice(1).some((n) => Number(n) > 255)) {
        return;
      }
      const first = !box.classList.contains("tinted");
      if (first) {
        // The first colour appears at once; only later changes fade from the old colour.
        box.classList.add("tint-instant");
      }
      box.style.setProperty("--cover-color", "rgb(" + rgb.replace(/, /g, " ") + ")");
      box.classList.add("tinted");
      if (first) {
        clearTimeout(instantTimer);
        instantTimer = setTimeout(() => box.classList.remove("tint-instant"), 100);
      }
    },
    clear() {
      const box = wrap();
      if (!box) {
        return;
      }
      clearTimeout(instantTimer);
      box.classList.remove("tinted", "tint-instant");
      box.style.removeProperty("--cover-color");
    },
  };
})();
