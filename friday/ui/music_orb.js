// Music circle: cover, track tooltip, vinyl spin and the click that pauses / resumes Music.
// Loaded before app.js; app.js forwards window.fridayUi.setCover / setOrbTrack / setMusicPlaying here.
let currentCoverSrc = "";
let coverSwapToken = 0;
let coverSwapTimer = 0;
let tooltipPulseTimer = 0;
const COVER_FADE_MS = 620;
function decodeImg(img) {
  return typeof img.decode === "function"
    ? img.decode().catch(() => {})
    : Promise.resolve();
}
function resetNextCover(nextCover) {
  if (!nextCover) {
    return;
  }
  nextCover.classList.add("instant");
  nextCover.classList.remove("visible");
  void nextCover.offsetHeight;
  nextCover.classList.remove("instant");
  nextCover.removeAttribute("src");
}
function swapCoverSmooth(cover, nextCover, image, token) {
  resetNextCover(nextCover);
  if (!nextCover) {
    const loader = new Image();
    loader.src = image;
    decodeImg(loader).then(() => {
      if (token !== coverSwapToken) {
        return;
      }
      currentCoverSrc = image;
      cover.src = image;
    });
    return;
  }
  nextCover.src = image;
  decodeImg(nextCover).then(() => {
    if (token !== coverSwapToken) {
      return;
    }
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        if (token !== coverSwapToken) {
          return;
        }
        nextCover.classList.add("visible");
        coverSwapTimer = setTimeout(() => {
          coverSwapTimer = 0;
          if (token !== coverSwapToken) {
            return;
          }
          currentCoverSrc = image;
          cover.src = image;
          decodeImg(cover).then(() => {
            if (token !== coverSwapToken) {
              return;
            }
            requestAnimationFrame(() => {
              if (token !== coverSwapToken) {
                return;
              }
              resetNextCover(nextCover);
            });
          });
        }, COVER_FADE_MS);
      });
    });
  });
}
function positionOrbTooltip() {
  const wrap = document.getElementById("music-orb-wrap");
  const tip = document.getElementById("music-tooltip");
  if (!wrap || !tip) {
    return;
  }
  const wrapRect = wrap.getBoundingClientRect();
  const tipWidth = tip.offsetWidth;
  if (!wrapRect.width || !tipWidth) {
    return;
  }
  const pad = 12;
  const centerX = wrapRect.left + wrapRect.width / 2;
  const half = tipWidth / 2;
  let shift = 0;
  if (centerX + half > window.innerWidth - pad) {
    shift = (window.innerWidth - pad) - (centerX + half);
  } else if (centerX - half < pad) {
    shift = pad - (centerX - half);
  }
  tip.style.setProperty("--tip-shift", Math.round(shift) + "px");
  updateTipMarquee(tip);
}
// The tooltip is invisible (opacity 0) until the first hover, and the browser does not draw
// invisible things. So its first real show had to draw the layer, the shadow and the text in
// the middle of the animation. Once the circle and a track are there, the tooltip is drawn once
// at 1 % opacity (invisible, not clickable), like the settings overlay below.
const TIP_PRIME_DELAY_MS = 700;
const TIP_PRIME_HOLD_MS = 450;
let tipPrimed = false;
let tipPrimeTimer = 0;
function primeOrbTooltip() {
  if (tipPrimed || tipPrimeTimer) {
    return;
  }
  tipPrimeTimer = setTimeout(() => {
    tipPrimeTimer = 0;
    const orb = document.getElementById("music-orb");
    const tip = document.getElementById("music-tooltip");
    if (tipPrimed || !orb || !tip) {
      return;
    }
    if (orb.classList.contains("hidden") || !tip.classList.contains("has-track")) {
      return;
    }
    if (orb.matches(":hover, :focus-visible")) {
      return;
    }
    tipPrimed = true;
    positionOrbTooltip();
    tip.classList.add("tip-prime");
    setTimeout(() => tip.classList.remove("tip-prime"), TIP_PRIME_HOLD_MS);
  }, TIP_PRIME_DELAY_MS);
}
function clearOrbTrack() {
  const tip = document.getElementById("music-tooltip");
  const titleEl = document.getElementById("music-tooltip-title");
  const artistEl = document.getElementById("music-tooltip-artist");
  if (titleEl) {
    titleEl.textContent = "";
  }
  if (artistEl) {
    artistEl.textContent = "";
  }
  if (tip) {
    tip.classList.remove("has-track");
    tip.setAttribute("aria-hidden", "true");
  }
}
window.fridayOrb = {
  setCover(image) {
    const orb = document.getElementById("music-orb");
    const cover = document.getElementById("music-cover");
    const nextCover = document.getElementById("music-cover-next");
    coverSwapToken += 1;
    const token = coverSwapToken;
    if (coverSwapTimer) {
      clearTimeout(coverSwapTimer);
      coverSwapTimer = 0;
    }
    if (image) {
      const appearing = orb.classList.contains("hidden");
      if (appearing || !currentCoverSrc) {
        resetNextCover(nextCover);
        currentCoverSrc = image;
        cover.src = image;
        decodeImg(cover).then(() => {
          if (token !== coverSwapToken) {
            return;
          }
          requestAnimationFrame(() => {
            requestAnimationFrame(() => {
              if (token !== coverSwapToken) {
                return;
              }
              orb.classList.remove("hidden");
              orb.removeAttribute("aria-hidden");
              orb.tabIndex = 0;
              positionOrbTooltip();
              primeOrbTooltip();
            });
          });
        });
      } else if (image !== currentCoverSrc) {
        swapCoverSmooth(cover, nextCover, image, token);
      }
    } else {
      currentCoverSrc = "";
      resetNextCover(nextCover);
      orb.classList.add("hidden");
      orb.setAttribute("aria-hidden", "true");
      orb.tabIndex = -1;
      clearOrbTrack();
      window.fridayTint.clear();
    }
  },
  setOrbTrack(title, artist) {
    const tip = document.getElementById("music-tooltip");
    const textWrap = document.getElementById("music-tooltip-text");
    const titleEl = document.getElementById("music-tooltip-title");
    const artistEl = document.getElementById("music-tooltip-artist");
    if (!tip || !titleEl || !artistEl) {
      return;
    }
    const cleanTitle = typeof title === "string" ? title.trim() : "";
    const cleanArtist = typeof artist === "string" ? artist.trim() : "";
    const changed = titleEl.textContent !== cleanTitle || artistEl.textContent !== cleanArtist;
    const orb = document.getElementById("music-orb");
    const visible = Boolean(
      orb && !orb.classList.contains("hidden") && orb.matches(":hover, :focus-visible")
    );
    if (changed && visible && textWrap && (cleanTitle || cleanArtist)) {
      clearTimeout(tooltipPulseTimer);
      textWrap.classList.add("updating");
      tooltipPulseTimer = setTimeout(() => {
        titleEl.textContent = cleanTitle;
        artistEl.textContent = cleanArtist;
        tip.classList.add("has-track");
        tip.setAttribute("aria-hidden", "false");
        positionOrbTooltip();
        textWrap.classList.remove("updating");
      }, 130);
      return;
    }
    titleEl.textContent = cleanTitle;
    artistEl.textContent = cleanArtist;
    const hasTrack = Boolean(cleanTitle || cleanArtist);
    tip.classList.toggle("has-track", hasTrack);
    tip.setAttribute("aria-hidden", hasTrack ? "false" : "true");
    if (hasTrack) {
      positionOrbTooltip();
      primeOrbTooltip();
    }
  },
  setMusicPlaying(playing) {
    const orb = document.getElementById("music-orb");
    if (orb) {
      orb.classList.toggle("playing", Boolean(playing));
    }
  }
};

// Music circle: a click (or Enter / Space) pauses or resumes Yandex Music.
(function setupMusicOrb() {
  const orb = document.getElementById("music-orb");
  if (!orb) {
    return;
  }
  let pressTimer = 0;
  function pulseOrb(ms) {
    clearTimeout(pressTimer);
    if (ms > 0) {
      orb.classList.add("pressed");
      pressTimer = setTimeout(() => orb.classList.remove("pressed"), ms);
    }
  }
  orb.addEventListener("pointerenter", () => {
    positionOrbTooltip();
  });
  orb.addEventListener("focus", () => {
    positionOrbTooltip();
  });
  window.addEventListener("resize", () => {
    if (!orb.classList.contains("hidden")) {
      positionOrbTooltip();
    }
  });
  orb.addEventListener("pointerdown", () => {
    if (!orb.classList.contains("hidden")) {
      pulseOrb(220);
    }
  });
  async function toggleMusic() {
    if (orb.classList.contains("hidden")) {
      return;
    }
    const api = window.pywebview && window.pywebview.api;
    if (!api || !api.toggle_music) {
      return;
    }
    try {
      await api.toggle_music();
    } catch (error) {
      console.error(error);
    }
  }
  orb.addEventListener("click", () => {
    toggleMusic();
  });
  orb.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (!orb.classList.contains("hidden")) {
        pulseOrb(220);
      }
      toggleMusic();
    }
  });
})();
