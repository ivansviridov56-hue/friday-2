// Bridge between the Python assistant and the page (called through ui_bridge.py).
const LABELS = {
  loading: "Загружаюсь…",
  idle: "Готова",
  listening: "Слушаю…",
  thinking: "Думаю…",
  speaking: "Говорю…",
  error: "Ошибка запуска. Подробности в консоли.",
};

const status = document.getElementById("status");
const chat = document.getElementById("chat");

// Loudness: Python sends 0..1 about 20 times a second, the page eases towards it every frame.
const root = document.documentElement;
let levelTarget = 0;
let levelNow = 0;
let levelLoop = false;
window.fridayLevel = () => levelNow;

function stepLevel() {
  levelNow += (levelTarget - levelNow) * 0.12;
  if (Math.abs(levelTarget - levelNow) < 0.002) {
    levelNow = levelTarget;
  }
  root.style.setProperty("--lvl", levelNow.toFixed(3));
  if (levelNow === levelTarget) {
    levelLoop = false;
    return;
  }
  requestAnimationFrame(stepLevel);
}

// Accent colours: Python sends the final values, the page fades to them.
const ACCENT_FADE_MS = 1200;
let accentNow = null; // the values shown right now, so a new fade starts from them
let accentFrame = 0;

function parseAccentValue(value) {
  const hex = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(value);
  if (hex) {
    return { kind: "hex", rgb: [1, 2, 3].map((i) => parseInt(hex[i], 16)) };
  }
  const triplet = /^(\d+), (\d+), (\d+)$/.exec(value);
  if (triplet) {
    return { kind: "triplet", rgb: [1, 2, 3].map((i) => Number(triplet[i])) };
  }
  return null;
}

function formatAccentValue(kind, rgb) {
  const c = rgb.map((v) => Math.round(Math.min(255, Math.max(0, v))));
  if (kind === "hex") {
    return "#" + c.map((v) => v.toString(16).padStart(2, "0")).join("");
  }
  return c.join(", ");
}

function writeAccent(vars) {
  let style = document.getElementById("accent-style");
  if (!style) {
    style = document.createElement("style");
    style.id = "accent-style";
    document.head.appendChild(style);
  }
  const rules = Object.entries(vars).map(([k, v]) => k + ": " + v + ";").join(" ");
  style.textContent = ':root[data-theme="win11"] { ' + rules + " }";
}

function fadeAccent(target) {
  cancelAnimationFrame(accentFrame);
  if (!accentNow) {
    // The first accent is applied at once, there is nothing to fade from.
    accentNow = target;
    writeAccent(target);
    return;
  }
  const from = accentNow;
  const start = performance.now();
  let lastWrite = 0;
  // While the colours fade, the circles must not run their own 1.4 s CSS transition on top.
  root.classList.add("accent-fading");
  function step(now) {
    const t = Math.min(1, (now - start) / ACCENT_FADE_MS);
    if (t < 1 && now - lastWrite < 33) {
      accentFrame = requestAnimationFrame(step);
      return;
    }
    lastWrite = now;
    const eased = t * t * (3 - 2 * t);
    const frame = {};
    for (const [name, to] of Object.entries(target)) {
      const a = parseAccentValue(from[name] !== undefined ? from[name] : to);
      const b = parseAccentValue(to);
      frame[name] = a && b && a.kind === b.kind
        ? formatAccentValue(b.kind, b.rgb.map((v, i) => a.rgb[i] + (v - a.rgb[i]) * eased))
        : to;
    }
    accentNow = frame;
    writeAccent(frame);
    if (t < 1) {
      accentFrame = requestAnimationFrame(step);
    } else {
      root.classList.remove("accent-fading");
    }
  }
  accentFrame = requestAnimationFrame(step);
}

// Wallpaper change: Windows redraws the blur under the window abruptly, about 1.1 s after the
// wallpaper file changes. The page covers the window with a dark veil before that and lifts it
// smoothly once the new accent has arrived. Works in every theme.
const VEIL_FALLBACK_MS = 4000; // lifts by itself if no new accent comes (same accent as before)
const VEIL_RELEASE_DELAY_MS = 500; // after the accent arrives, give Windows time to finish
let veil = null;
let veilTimer = 0;

function releaseVeil() {
  clearTimeout(veilTimer);
  if (veil) {
    veil.classList.remove("on");
  }
}

function coverWallpaperChange() {
  if (!veil) {
    veil = document.createElement("div");
    veil.id = "wallpaper-veil";
    document.body.appendChild(veil);
    void veil.offsetHeight; // so the first fade-in is animated too
  }
  veil.classList.add("on");
  clearTimeout(veilTimer);
  veilTimer = setTimeout(releaseVeil, VEIL_FALLBACK_MS);
}

function releaseVeilSoon() {
  if (!veil || !veil.classList.contains("on")) {
    return;
  }
  clearTimeout(veilTimer);
  veilTimer = setTimeout(releaseVeil, VEIL_RELEASE_DELAY_MS);
}

// Smooth scroll of the chat to the bottom. Change CHAT_SCROLL_MS to make it faster or slower.
const CHAT_SCROLL_MS = 400;
let chatScrollFrame = 0;

function scrollChatToBottom(duration = CHAT_SCROLL_MS) {
  cancelAnimationFrame(chatScrollFrame);
  const from = chat.scrollTop;
  const start = performance.now();
  const step = (now) => {
    const t = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - t, 3);
    const to = chat.scrollHeight - chat.clientHeight;
    chat.scrollTop = from + (to - from) * eased;
    if (t < 1) chatScrollFrame = requestAnimationFrame(step);
  };
  chatScrollFrame = requestAnimationFrame(step);
}

let currentCoverSrc = "";
let coverSwapToken = 0;
let coverSwapTimer = 0;

function decodeCover(image) {
  const loader = new Image();
  loader.src = image;
  return typeof loader.decode === "function"
    ? loader.decode().catch(() => {})
    : Promise.resolve();
}

function swapCoverSmooth(cover, image, token) {
  decodeCover(image).then(() => {
    if (token !== coverSwapToken) {
      return;
    }
    cover.classList.add("swapping");
    coverSwapTimer = setTimeout(() => {
      coverSwapTimer = 0;
      if (token !== coverSwapToken) {
        return;
      }
      currentCoverSrc = image;
      cover.src = image;
      requestAnimationFrame(() => cover.classList.remove("swapping"));
    }, 180);
  });
}

window.fridayUi = {
  setState(state) {
    document.body.className = "state-" + state;
    status.textContent = LABELS[state] || state;
  },
  addMessage(role, text) {
    const el = document.createElement("div");
    el.className = "msg " + role;
    el.textContent = text;
    chat.appendChild(el);
    scrollChatToBottom();
  },
    setLevel(value) {
    levelTarget = Math.min(1, Math.max(0, Number(value) || 0));
    if (!levelLoop) {
      levelLoop = true;
      requestAnimationFrame(stepLevel);
    }
  },
  setCover(image) {
    const orb = document.getElementById("music-orb");
    const cover = document.getElementById("music-cover");
    coverSwapToken += 1;
    const token = coverSwapToken;
    if (coverSwapTimer) {
      clearTimeout(coverSwapTimer);
      coverSwapTimer = 0;
    }
    if (image) {
      const appearing = orb.classList.contains("hidden");
      if (appearing || !currentCoverSrc) {
        decodeCover(image).then(() => {
          if (token !== coverSwapToken) {
            return;
          }
          currentCoverSrc = image;
          cover.classList.remove("swapping");
          cover.src = image;
          const domReady = typeof cover.decode === "function"
            ? cover.decode().catch(() => {})
            : Promise.resolve();
          domReady.then(() => {
            if (token !== coverSwapToken) {
              return;
            }
            requestAnimationFrame(() => {
              requestAnimationFrame(() => {
                if (token !== coverSwapToken) {
                  return;
                }
                cancelOrbWarmUp(false);
                orb.classList.remove("hidden");
                orb.removeAttribute("aria-hidden");
                orb.tabIndex = 0;
                if (pageVisibleForWarmUp) {
                  scheduleLateOrbWarmUp();
                }
              });
            });
          });
        });
      } else if (image !== currentCoverSrc) {
        swapCoverSmooth(cover, image, token);
      }
    } else {
      currentCoverSrc = "";
      cover.classList.remove("swapping");
      cancelOrbWarmUp(false);
      orb.classList.add("hidden");
      orb.setAttribute("aria-hidden", "true");
      orb.tabIndex = -1;
      const tip = document.getElementById("music-tooltip");
      if (tip) {
        cancelTooltipWarmUp(false);
        tooltipWarmedTrack = "";
        tip.classList.remove("has-track");
        tip.setAttribute("aria-hidden", "true");
      }
    }
  },
  setCirclesStyle(name) {
    window.fridayCircles.use(name);
  },
  setMusicPlaying(playing) {
    const orb = document.getElementById("music-orb");
    if (orb) {
      orb.classList.toggle("playing", Boolean(playing));
    }
  },
  setOrbTrack(title, artist) {
    const tip = document.getElementById("music-tooltip");
    const titleEl = document.getElementById("music-tooltip-title");
    const artistEl = document.getElementById("music-tooltip-artist");
    if (!tip || !titleEl || !artistEl) {
      return;
    }
    const cleanTitle = typeof title === "string" ? title.trim() : "";
    const cleanArtist = typeof artist === "string" ? artist.trim() : "";
    if (titleEl.textContent !== cleanTitle) {
      titleEl.textContent = cleanTitle;
    }
    if (artistEl.textContent !== cleanArtist) {
      artistEl.textContent = cleanArtist;
    }
    const hasTrack = Boolean(cleanTitle || cleanArtist);
    tip.classList.toggle("has-track", hasTrack);
    tip.setAttribute("aria-hidden", hasTrack ? "false" : "true");
    if (hasTrack) {
      warmUpTooltip();
    } else {
      cancelTooltipWarmUp(false);
      tooltipWarmedTrack = "";
    }
  },
  setTheme(name) {
    transparencyLocalUntil = 0;
    document.documentElement.dataset.theme = name;
  },
  setTransparency(percent) {
    const value = Math.min(100, Math.max(0, Math.round(Number(percent) || 0)));
    if (transparencyDragging || transparencyPending !== null || transparencySending || performance.now() < transparencyLocalUntil) {
      return;
    }
    root.style.setProperty("--transparency", String(value));
    const slider = document.getElementById("transparency");
    const label = document.getElementById("transparency-value");
    if (slider) {
      slider.value = String(value);
      slider.style.setProperty("--p", value + "%");
    }
    if (label) {
      label.textContent = value + "%";
    }
  },
  setAccent(vars) {
    fadeAccent(vars);
    releaseVeilSoon();
  },
  wallpaperChanging() {
    coverWallpaperChange();
  },
};

// Text input: the page hands typed text to Python (friday/text_input.py).
// If Python refuses it (busy, still loading), the text stays in the field.
const composer = document.getElementById("composer");
const textInput = document.getElementById("text-input");
const sendButton = document.getElementById("send");

composer.addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = textInput.value.trim();
  if (!text) {
    return;
  }
  const api = window.pywebview && window.pywebview.api;
  if (!api || !api.submit_text) {
    return;
  }
  sendButton.disabled = true;
  try {
    const accepted = await api.submit_text(text);
    if (accepted) {
      textInput.value = "";
      fitInput();
    } else {
      textInput.classList.add("refused");
      setTimeout(() => textInput.classList.remove("refused"), 700);
    }
  } catch (error) {
    console.error(error);
  } finally {
    sendButton.disabled = false;
    textInput.focus();
  }
});

// Own window buttons (the window has no system frame).
function callApi(name) {
  const api = window.pywebview && window.pywebview.api;
  if (api && api[name]) {
    api[name]().catch((error) => console.error(error));
  }
}

document.getElementById("btn-minimize").addEventListener("click", () => callApi("minimize_window"));
document.getElementById("btn-close").addEventListener("click", () => callApi("close_window"));

// Resizing the frameless window: three invisible handles. While one is held, the page
// sends the wanted size to Python, one request at a time (the last wanted size wins).
(function () {
  let drag = null;
  let pending = null;
  let sending = false;

  function flush() {
    if (sending || !pending) {
      return;
    }
    const size = pending;
    pending = null;
    const api = window.pywebview && window.pywebview.api;
    if (!api || !api.resize_window) {
      return;
    }
    sending = true;
    api.resize_window(size.width, size.height)
      .catch((error) => console.error(error))
      .finally(() => {
        sending = false;
        flush();
      });
  }

  function onDown(event) {
    const mode = event.currentTarget.dataset.resize;
    event.preventDefault();
    event.currentTarget.setPointerCapture(event.pointerId);
    drag = {
      sx: event.screenX,
      sy: event.screenY,
      w: window.outerWidth,
      h: window.outerHeight,
      x: mode.includes("x"),
      y: mode.includes("y"),
    };
  }

  function onMove(event) {
    if (!drag) {
      return;
    }
    pending = {
      width: drag.x ? drag.w + (event.screenX - drag.sx) : drag.w,
      height: drag.y ? drag.h + (event.screenY - drag.sy) : drag.h,
    };
    flush();
  }

  function onUp() {
    drag = null;
  }

  document.querySelectorAll(".resize-handle").forEach((handle) => {
    handle.addEventListener("pointerdown", onDown);
    handle.addEventListener("pointermove", onMove);
    handle.addEventListener("pointerup", onUp);
    handle.addEventListener("pointercancel", onUp);
  });
})();

// Input island, take 2: a growing text area, Enter sends, Shift+Enter makes a new line,
// the placeholder shows what she is doing.
const MAX_INPUT_HEIGHT = 136;

function fitInput() {
  const from = composer.offsetHeight;
  composer.style.height = "auto";
  textInput.style.height = "auto";
  const full = textInput.scrollHeight;
  const to = Math.min(full, MAX_INPUT_HEIGHT);
  // The text area jumps to its final height at once, so the text never scrolls;
  // only the island animates (its bottom edge opens smoothly).
  textInput.style.height = to + "px";
  textInput.style.overflowY = full > MAX_INPUT_HEIGHT ? "auto" : "hidden";
  if (full <= MAX_INPUT_HEIGHT) textInput.scrollTop = 0;
  const target = composer.offsetHeight;
  if (from === target) {
    return;
  }
  composer.style.height = from + "px";
  void composer.offsetHeight; // force reflow so the transition starts from `from`
  composer.style.height = target + "px";
}

composer.addEventListener("transitionend", (event) => {
  if (event.target === composer && event.propertyName === "height") {
    composer.style.height = "";
  }
});

textInput.addEventListener("input", fitInput);
textInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    composer.requestSubmit();
  }
});


// Safety net: if no theme arrives, show the page with the classic one.
setTimeout(() => {
  if (!document.documentElement.dataset.theme) {
    window.fridayUi.setTheme("classic");
  }
}, 3000);


// Settings panel: the page only shows the choices and asks Python to change them.
const THEME_LABELS = { classic: "Синяя", windows: "Серая", black: "Чёрная", win11: "Windows 11" };
const CIRCLES_LABELS = {
  classic: "Классика",
  blobs: "Пятна",
  equalizer: "Эквалайзер",
  dots: "Точки",
};

const ISLAND_LABELS = { dot: "Точка", eyes: "Глаза", equalizer: "Эквалайзер", blobs: "Пятно" };
const ISLAND_EDGE_LABELS = {
  wave: "Выкл",
  smooth: "Спектр",
  contour: "Контур",
  bars: "Столбики",
  pulse: "Под бит",
};
const EYE_MUSIC_LABELS = {
  off: "Выкл",
  groove: "Грув",
  nod: "Кивок",
  sway: "Качание",
  bounce: "Пританцовка",
};
const EYE_BASS_LABELS = {
  off: "Выкл",
  pulse: "Пульс",
  wink: "Подмиг",
  spring: "Пружинка",
  drop: "Вайб",
};
const LYRICS_LABELS = { off: "Выкл", one: "Одна строка", two: "Две строки" };
const EXPAND_LABELS = { off: "Выкл", hover: "Наведение", keys: "Клавиши", both: "Оба" };
const ISLAND_VIEW_LABELS = { tint: "Прозрачный", matte: "Матовый", glass: "Стекло" };
const ISLAND_EDGE_LOOK_LABELS = { gradient: "Градиент", rim: "Кайма", both: "Оба" };
const ISLAND_NOISE_LABELS = { off: "Выкл", light: "Лёгкий", strong: "Сильный" };
const ISLAND_GLASS_LABELS = { acrylic: "Акрил", mica: "Мика", gloss: "Глянец" };
const ISLAND_TOGGLE_LABELS = { off: "Выкл", on: "Вкл" };
const ISLAND_NOTIF_STYLE_LABELS = { card: "Карточка", compact: "Компакт" };

const settingsPanel = document.getElementById("settings");
const settingsButton = document.getElementById("btn-settings");
let settingsData = null;

function renderOptions(boxId, names, labels, current, apiMethod, key) {
  const box = document.getElementById(boxId);
  if (!box) {
    return;
  }
  box.replaceChildren();
  for (const name of names) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "option" + (name === current ? " on" : "");
    if (boxId === "opt-theme") {
      const swatch = document.createElement("span");
      swatch.className = "theme-swatch theme-" + name;
      swatch.setAttribute("aria-hidden", "true");
      button.appendChild(swatch);
    }
    button.appendChild(document.createTextNode(labels[name] || name));
    button.addEventListener("click", async () => {
      const api = window.pywebview && window.pywebview.api;
      if (!api || !api[apiMethod]) {
        return;
      }
      try {
        if (await api[apiMethod](name)) {
          settingsData.current[key] = name;
          renderSettings();
        }
      } catch (error) {
        console.error(error);
      }
    });
    box.appendChild(button);
  }
}

function renderSwitch(boxId, current, apiMethod, key) {
  const box = document.getElementById(boxId);
  if (!box) {
    return;
  }
  box.replaceChildren();
  const isOn = current === "on";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "switch" + (isOn ? " on" : "");
  button.setAttribute("role", "switch");
  button.setAttribute("aria-checked", String(isOn));
  button.setAttribute("aria-label", ISLAND_TOGGLE_LABELS[current] || current || "");
  const thumb = document.createElement("span");
  thumb.className = "switch-thumb";
  button.appendChild(thumb);
  button.addEventListener("click", async () => {
    const next = settingsData && settingsData.current[key] === "on" ? "off" : "on";
    const api = window.pywebview && window.pywebview.api;
    if (!api || !api[apiMethod]) {
      return;
    }
    try {
      if (await api[apiMethod](next)) {
        settingsData.current[key] = next;
        renderSettings();
      }
    } catch (error) {
      console.error(error);
    }
  });
  box.appendChild(button);
}

function clampPercent(raw, fallback = 50) {
  if (raw === undefined || raw === null || raw === "") {
    return fallback;
  }
  const num = Number(raw);
  if (!Number.isFinite(num)) {
    return fallback;
  }
  return Math.min(100, Math.max(0, Math.round(num)));
}

function updateSensitivityControl(sliderId, labelId, rawValue) {
  const value = clampPercent(rawValue, 50);
  const slider = document.getElementById(sliderId);
  const label = document.getElementById(labelId);
  if (slider) {
    slider.value = String(value);
    slider.style.setProperty("--p", value + "%");
  }
  if (label) {
    label.textContent = value + "%";
  }
}

function renderSettings() {
  if (!settingsData || !settingsData.themes) {
    return;
  }
  // The chosen look of the circles is applied here too, not only by the event from Python:
  // an event that got lost left the circles as they were while the settings showed the new
  // choice. `use` does nothing when the look is already on.
  if (window.fridayCircles && settingsData.current && settingsData.current.circles) {
    window.fridayCircles.use(settingsData.current.circles);
  }
  renderOptions("opt-theme", settingsData.themes, THEME_LABELS,
                settingsData.current.theme, "set_theme", "theme");
  renderOptions("opt-circles", settingsData.circles, CIRCLES_LABELS,
                settingsData.current.circles, "set_circles_style", "circles");
  renderOptions("opt-island", settingsData.island_looks || [], ISLAND_LABELS,
                settingsData.current.island_look, "set_island_look", "island_look");
  renderOptions("opt-island-view", settingsData.island_views || [], ISLAND_VIEW_LABELS,
                settingsData.current.island_view, "set_island_view", "island_view");
  const matteRows = document.getElementById("island-matte-rows");
  if (matteRows) {
    matteRows.hidden = settingsData.current.island_view !== "matte";
  }
  renderOptions("opt-island-edge-look", settingsData.island_edge_looks || [],
                ISLAND_EDGE_LOOK_LABELS, settingsData.current.island_edge_look,
                "set_island_edge_look", "island_edge_look");
  renderOptions("opt-island-noise", settingsData.island_noises || [],
                ISLAND_NOISE_LABELS, settingsData.current.island_noise,
                "set_island_noise", "island_noise");
  const glassRows = document.getElementById("island-glass-rows");
  if (glassRows) {
    glassRows.hidden = settingsData.current.island_view !== "glass";
  }
  renderOptions("opt-island-glass", settingsData.island_glass_modes || [],
                ISLAND_GLASS_LABELS, settingsData.current.island_glass,
                "set_island_glass", "island_glass");
  renderOptions("opt-island-edge", settingsData.island_edges || [], ISLAND_EDGE_LABELS,
                settingsData.current.island_edge, "set_island_edge", "island_edge");
  const edgeSensSection = document.getElementById("sec-edge-sensitivity");
  if (edgeSensSection) {
    edgeSensSection.hidden = settingsData.current.island_edge === "wave";
  }
  updateSensitivityControl(
    "edge-sensitivity",
    "edge-sensitivity-value",
    settingsData.edge_sensitivity
  );
  renderOptions("opt-eye-music", settingsData.eye_music_choices || [], EYE_MUSIC_LABELS,
                settingsData.current.eye_music, "set_eye_music", "eye_music");
  const eyeBassSection = document.getElementById("sec-eye-bass");
  if (eyeBassSection) {
    eyeBassSection.hidden = settingsData.current.eye_music === "off";
  }
  renderOptions("opt-eye-bass", settingsData.eye_bass_choices || [], EYE_BASS_LABELS,
                settingsData.current.eye_bass, "set_eye_bass", "eye_bass");
  const eyeSensSection = document.getElementById("sec-eye-sensitivity");
  if (eyeSensSection) {
    eyeSensSection.hidden = settingsData.current.eye_music === "off";
  }
  updateSensitivityControl(
    "eye-sensitivity",
    "eye-sensitivity-value",
    settingsData.eye_sensitivity
  );
  renderOptions("opt-lyrics", settingsData.lyrics_modes || [], LYRICS_LABELS,
                settingsData.current.lyrics, "set_lyrics", "lyrics");
  renderOptions("opt-island-expand", settingsData.island_expand_modes || [], EXPAND_LABELS,
                settingsData.current.island_expand, "set_island_expand", "island_expand");
  const hotkeyRow = document.getElementById("island-hotkey-row");
  const expandMode = settingsData.current.island_expand;
  hotkeyRow.hidden = expandMode !== "keys" && expandMode !== "both";
  renderHotkeyField();
  renderSwitch("opt-island-notifications", settingsData.current.island_notifications,
               "set_island_notifications", "island_notifications");
  const notifRows = document.getElementById("island-notif-rows");
  if (notifRows) {
    notifRows.hidden = settingsData.current.island_notifications !== "on";
  }
  renderOptions("opt-island-notif-style", settingsData.island_notif_styles || [],
                ISLAND_NOTIF_STYLE_LABELS, settingsData.current.island_notif_style,
                "set_island_notif_style", "island_notif_style");
  renderSwitch("opt-island-language", settingsData.current.island_language,
               "set_island_language", "island_language");
  renderSwitch("opt-island-caps", settingsData.current.island_caps,
               "set_island_caps", "island_caps");
  const islandPercents = settingsData.island_percents || {};
  const islandPercent = islandPercents[settingsData.current.theme];
  updateSensitivityControl(
    "island-transparency",
    "island-transparency-value",
    islandPercent === undefined ? 0 : islandPercent
  );
}

// Hotkey of the island panel: click the field, press the combination. Esc cancels,
// Backspace / Delete clears. The text form is the one of friday/hotkey_spec.py.
const HOTKEY_NAMES = { ctrl: "Ctrl", alt: "Alt", shift: "Shift", win: "Win" };
const HOTKEY_CODES = {
  Space: "space", Enter: "enter", NumpadEnter: "enter", Tab: "tab",
  ArrowUp: "up", ArrowDown: "down", ArrowLeft: "left", ArrowRight: "right",
  Home: "home", End: "end", PageUp: "pageup", PageDown: "pagedown",
  Insert: "insert", Delete: "delete",
  Backquote: "`", Minus: "-", Equal: "=", BracketLeft: "[", BracketRight: "]",
  Backslash: "\\", Semicolon: ";", Quote: "'", Comma: ",", Period: ".", Slash: "/",
};
// For now the hotkey is fixed: the field only shows it. Keep it equal to ISLAND_HOTKEY in
// friday/island_expand.py.
const ISLAND_HOTKEY = "ctrl+`";
const hotkeyField = document.getElementById("hotkey-field");
let hotkeyCapturing = false;

function hotkeyText(hotkey) {
  if (!hotkey) {
    return "Не задана";
  }
  return hotkey.split("+")
    .map((part) => HOTKEY_NAMES[part] || part.charAt(0).toUpperCase() + part.slice(1))
    .join("+");
}

function renderHotkeyField() {
  if (hotkeyCapturing) {
    return;
  }
  hotkeyField.disabled = true;
  hotkeyField.textContent = hotkeyText(ISLAND_HOTKEY);
}

function hotkeyFromEvent(event) {
  const code = event.code || "";
  let key = null;
  let match;
  if ((match = /^Key([A-Z])$/.exec(code))) {
    key = match[1].toLowerCase();
  } else if ((match = /^Digit(\d)$/.exec(code))) {
    key = match[1];
  } else if ((match = /^F(\d{1,2})$/.exec(code)) && Number(match[1]) <= 24) {
    key = "f" + match[1];
  } else if (HOTKEY_CODES[code]) {
    key = HOTKEY_CODES[code];
  }
  const mods = [];
  if (event.ctrlKey) mods.push("ctrl");
  if (event.altKey) mods.push("alt");
  if (event.shiftKey) mods.push("shift");
  if (event.metaKey) mods.push("win");
  if (!key || mods.length === 0) {
    return null;
  }
  return [...mods, key].join("+");
}

function stopHotkeyCapture() {
  hotkeyCapturing = false;
  hotkeyField.classList.remove("capturing");
  renderHotkeyField();
}

async function saveHotkey(text) {
  const api = window.pywebview && window.pywebview.api;
  if (!api || !api.set_island_hotkey) {
    return;
  }
  try {
    if (await api.set_island_hotkey(text)) {
      settingsData = await api.get_settings();
    }
  } catch (error) {
    console.error(error);
  }
}

hotkeyField.addEventListener("click", () => {
  hotkeyCapturing = true;
  hotkeyField.classList.add("capturing");
  hotkeyField.textContent = "Нажмите комбинацию…";
});
hotkeyField.addEventListener("keydown", async (event) => {
  if (!hotkeyCapturing) {
    return;
  }
  event.preventDefault();
  event.stopPropagation();
  if (["Control", "Alt", "Shift", "Meta"].includes(event.key)) {
    return; // wait for the main key
  }
  if (event.key === "Escape") {
    stopHotkeyCapture();
    return;
  }
  const plain = !event.ctrlKey && !event.altKey && !event.shiftKey && !event.metaKey;
  if (plain && (event.key === "Backspace" || event.key === "Delete")) {
    await saveHotkey("");
    stopHotkeyCapture();
    return;
  }
  const combo = hotkeyFromEvent(event);
  if (combo) {
    await saveHotkey(combo);
    stopHotkeyCapture();
  } else {
    hotkeyField.textContent = "Нужен Ctrl, Alt, Shift или Win и клавиша";
  }
});
hotkeyField.addEventListener("keyup", (event) => {
  if (hotkeyCapturing) {
    event.preventDefault();
  }
});
hotkeyField.addEventListener("blur", () => {
  if (hotkeyCapturing) {
    stopHotkeyCapture();
  }
});

const settingsBackdrop = document.getElementById("settings-backdrop");

// Load and draw the settings once at start, so the first opening has no heavy work left.
async function prepareSettings() {
  const api = window.pywebview && window.pywebview.api;
  if (!api || !api.get_settings) {
    return;
  }
  try {
    settingsData = await api.get_settings();
    renderSettings();
  } catch (error) {
    console.error(error);
  }
}

window.addEventListener("pywebviewready", prepareSettings);
if (window.pywebview && window.pywebview.api) {
  prepareSettings();
}

// The first time the blurred overlay is drawn, the video card needs a moment to set up
// the blur, and the opening animation was swallowed by that pause. So once the page is
// visible, the overlay is shown for a moment at 1 % opacity (invisible, not clickable).
const WARM_UP_DELAY_MS = 900;
const WARM_UP_HOLD_MS = 500;
// WindowReveal (0.6 s backdrop + 0.6 s settle + 0.35 s opacity fade) finishes around 1.7 s.
// Orb & tooltip GPU warm-up must run only after the window is uncloaked on Windows 11.
const ORB_WARM_UP_DELAY_MS = 2200;
let settingsWarmedUp = false;
let pageVisibleForWarmUp = false;
let orbLayersWarmed = false;
let orbWarmTimer = 0;
let orbWarmFrame = 0;
let lateOrbWarmTimer = 0;
let tooltipWarmedTrack = "";
let tooltipWarmTimer = 0;
let tooltipWarmFrame = 0;

function cancelOrbWarmUp(preserveTransition) {
  if (lateOrbWarmTimer) {
    clearTimeout(lateOrbWarmTimer);
    lateOrbWarmTimer = 0;
  }
  if (orbWarmFrame) {
    cancelAnimationFrame(orbWarmFrame);
    orbWarmFrame = 0;
  }
  if (orbWarmTimer) {
    clearTimeout(orbWarmTimer);
    orbWarmTimer = 0;
  }
  const orb = document.getElementById("music-orb");
  if (!orb) {
    return;
  }
  if (
    !orb.classList.contains("warm-orb") &&
    !orb.classList.contains("warm-orb-prep") &&
    !orb.classList.contains("warm-orb-reset")
  ) {
    return;
  }
  if (preserveTransition) {
    orb.classList.remove("warm-orb-prep", "warm-orb", "warm-orb-reset");
    return;
  }
  orb.classList.add("warm-orb-reset");
  orb.classList.remove("warm-orb-prep", "warm-orb");
  void orb.offsetHeight;
  orb.classList.remove("warm-orb-reset");
}

function warmUpOrbLayers() {
  if (orbLayersWarmed || !pageVisibleForWarmUp) {
    return;
  }
  const orb = document.getElementById("music-orb");
  if (!orb || orb.matches(":hover, :focus-visible, :active") || orb.classList.contains("pressed")) {
    return;
  }
  orbLayersWarmed = true;
  cancelOrbWarmUp(false);
  orb.classList.add("warm-orb-prep");
  void orb.offsetHeight;
  orbWarmFrame = requestAnimationFrame(() => {
    orbWarmFrame = 0;
    if (!orb.classList.contains("warm-orb-prep")) {
      return;
    }
    orb.classList.remove("warm-orb-prep");
    orb.classList.add("warm-orb");
    orbWarmTimer = setTimeout(() => {
      orbWarmTimer = 0;
      cancelOrbWarmUp(false);
    }, WARM_UP_HOLD_MS);
  });
}

function scheduleLateOrbWarmUp() {
  if (lateOrbWarmTimer) {
    clearTimeout(lateOrbWarmTimer);
  }
  lateOrbWarmTimer = setTimeout(() => {
    lateOrbWarmTimer = 0;
    orbLayersWarmed = false;
    tooltipWarmedTrack = "";
    warmUpOrbLayers();
    warmUpTooltip();
  }, 520);
}

function cancelTooltipWarmUp(preserveTransition) {
  if (tooltipWarmFrame) {
    cancelAnimationFrame(tooltipWarmFrame);
    tooltipWarmFrame = 0;
  }
  if (tooltipWarmTimer) {
    clearTimeout(tooltipWarmTimer);
    tooltipWarmTimer = 0;
  }
  const tip = document.getElementById("music-tooltip");
  if (!tip) {
    return;
  }
  if (
    !tip.classList.contains("warm-tip") &&
    !tip.classList.contains("warm-tip-prep") &&
    !tip.classList.contains("warm-tip-reset")
  ) {
    return;
  }
  if (preserveTransition) {
    tip.classList.remove("warm-tip-prep", "warm-tip", "warm-tip-reset");
    return;
  }
  tip.classList.add("warm-tip-reset");
  tip.classList.remove("warm-tip-prep", "warm-tip");
  void tip.offsetHeight;
  tip.classList.remove("warm-tip-reset");
}

function warmUpTooltip() {
  if (!pageVisibleForWarmUp) {
    return;
  }
  const orb = document.getElementById("music-orb");
  const tip = document.getElementById("music-tooltip");
  const titleEl = document.getElementById("music-tooltip-title");
  const artistEl = document.getElementById("music-tooltip-artist");
  if (!orb || !tip || !tip.classList.contains("has-track")) {
    return;
  }
  if (orb.matches(":hover, :focus-visible")) {
    return;
  }
  const trackKey = (titleEl ? titleEl.textContent : "") + "\n" + (artistEl ? artistEl.textContent : "");
  if (!trackKey.trim() || trackKey === tooltipWarmedTrack) {
    return;
  }
  tooltipWarmedTrack = trackKey;
  cancelTooltipWarmUp(false);
  tip.classList.add("warm-tip-prep");
  void tip.offsetHeight;
  tooltipWarmFrame = requestAnimationFrame(() => {
    tooltipWarmFrame = 0;
    if (!tip.classList.contains("warm-tip-prep")) {
      return;
    }
    tip.classList.remove("warm-tip-prep");
    tip.classList.add("warm-tip");
    tooltipWarmTimer = setTimeout(() => {
      tooltipWarmTimer = 0;
      cancelTooltipWarmUp(false);
    }, WARM_UP_HOLD_MS);
  });
}

function warmUpSettings() {
  if (settingsWarmedUp || !settingsPanel || !settingsPanel.classList.contains("closed")) {
    return;
  }
  settingsWarmedUp = true;
  const layers = [settingsBackdrop, settingsPanel].filter(Boolean);
  layers.forEach((layer) => layer.classList.add("warm"));
  settingsPanel.inert = true;
  setTimeout(() => {
    layers.forEach((layer) => layer.classList.remove("warm"));
    settingsPanel.inert = false;
  }, WARM_UP_HOLD_MS);
}

function scheduleSettingsWarmUp() {
  // Wait for the theme (the page is hidden until then), then for the page fade-in.
  const timer = setInterval(() => {
    if (document.documentElement.dataset.theme) {
      clearInterval(timer);
      setTimeout(warmUpSettings, WARM_UP_DELAY_MS);
      setTimeout(() => {
        pageVisibleForWarmUp = true;
        warmUpOrbLayers();
        warmUpTooltip();
      }, ORB_WARM_UP_DELAY_MS);
    }
  }, 100);
}

scheduleSettingsWarmUp();

async function openSettings() {
  await prepareSettings();
  settingsPanel.classList.remove("warm");
  if (settingsBackdrop) {
    settingsBackdrop.classList.remove("warm");
  }
  if (settingsBackdrop) {
    settingsBackdrop.classList.remove("closed");
    settingsBackdrop.setAttribute("aria-hidden", "false");
  }
  settingsPanel.classList.remove("closed");
  settingsPanel.setAttribute("aria-hidden", "false");
  const activeTab = settingsPanel.querySelector(".nav-tab.active");
  if (activeTab) {
    activeTab.focus({ preventScroll: true });
  }
}

function closeSettings() {
  if (settingsPanel.classList.contains("closed")) {
    return;
  }
  const hadFocus = settingsPanel.contains(document.activeElement);
  if (settingsBackdrop) {
    settingsBackdrop.classList.add("closed");
    settingsBackdrop.setAttribute("aria-hidden", "true");
  }
  settingsPanel.classList.add("closed");
  settingsPanel.setAttribute("aria-hidden", "true");
  if (hadFocus) {
    settingsButton.focus({ preventScroll: true });
  }
}

// Keep Tab / Shift+Tab inside the open settings dialog.
function settingsFocusables() {
  const selector = 'button, input, select, textarea, [tabindex]:not([tabindex="-1"])';
  return Array.from(settingsPanel.querySelectorAll(selector)).filter(
    (el) => !el.disabled && el.getClientRects().length > 0
  );
}

settingsPanel.addEventListener("keydown", (event) => {
  if (event.key !== "Tab") {
    return;
  }
  const items = settingsFocusables();
  if (items.length === 0) {
    return;
  }
  const first = items[0];
  const last = items[items.length - 1];
  const current = document.activeElement;
  if (event.shiftKey && (current === first || !settingsPanel.contains(current))) {
    event.preventDefault();
    last.focus();
  } else if (!event.shiftKey && (current === last || !settingsPanel.contains(current))) {
    event.preventDefault();
    first.focus();
  }
});

if (settingsBackdrop) {
  settingsBackdrop.addEventListener("click", closeSettings);
}

settingsButton.addEventListener("click", () => {
  if (settingsPanel.classList.contains("closed")) {
    openSettings();
  } else {
    closeSettings();
  }
});
document.getElementById("settings-close").addEventListener("click", closeSettings);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape") {
    closeSettings();
  }
});

// Transparency slider: live preview in Python too (save=false while dragging, save=true on release).
const transparencySlider = document.getElementById("transparency");
const transparencyLabel = document.getElementById("transparency-value");
let transparencyPending = null;
let transparencySending = false;
let transparencyDragging = false;
let transparencyLocalUntil = 0;

async function flushTransparency() {
  if (transparencySending || transparencyPending === null) {
    return;
  }
  const next = transparencyPending;
  transparencyPending = null;
  const api = window.pywebview && window.pywebview.api;
  if (!api || !api.set_transparency) {
    return;
  }
  transparencySending = true;
  try {
    await api.set_transparency(next.value, next.save);
  } catch (error) {
    console.error(error);
  } finally {
    transparencySending = false;
    flushTransparency();
  }
}

function updateTransparencySlider(value, save) {
  transparencyLocalUntil = performance.now() + 400;
  const clean = clampPercent(value, 0);
  root.style.setProperty("--transparency", String(clean));
  transparencySlider.style.setProperty("--p", clean + "%");
  if (transparencyLabel) {
    transparencyLabel.textContent = clean + "%";
  }
  if (settingsData && settingsData.percents) {
    settingsData.percents[settingsData.current.theme] = clean;
  }
  transparencyPending = {
    value: clean,
    save: save || Boolean(transparencyPending && transparencyPending.save),
  };
  flushTransparency();
}

transparencySlider.addEventListener("pointerdown", () => {
  transparencyDragging = true;
});
window.addEventListener("pointerup", () => {
  transparencyDragging = false;
});
transparencySlider.addEventListener("blur", () => {
  transparencyDragging = false;
});

transparencySlider.addEventListener("input", () => {
  updateTransparencySlider(transparencySlider.value, false);
});

transparencySlider.addEventListener("change", () => {
  transparencyDragging = false;
  updateTransparencySlider(transparencySlider.value, true);
});
// Island sensitivity sliders: live preview while dragging, save to disk on release.
function bindSensitivitySlider(sliderId, labelId, key, apiMethod) {
  const slider = document.getElementById(sliderId);
  const label = document.getElementById(labelId);
  if (!slider) {
    return;
  }
  let pending = null;
  let sending = false;

  async function flush() {
    if (sending || pending === null) {
      return;
    }
    const next = pending;
    pending = null;
    const api = window.pywebview && window.pywebview.api;
    if (!api || !api[apiMethod]) {
      return;
    }
    sending = true;
    try {
      await api[apiMethod](next.value, next.save);
    } catch (error) {
      console.error(error);
    } finally {
      sending = false;
      flush();
    }
  }

  slider.addEventListener("input", () => {
    const value = clampPercent(slider.value, 50);
    slider.style.setProperty("--p", value + "%");
    if (label) {
      label.textContent = value + "%";
    }
    if (settingsData) {
      settingsData[key] = value;
    }
    pending = { value, save: pending ? pending.save : false };
    flush();
  });

  slider.addEventListener("change", () => {
    const value = clampPercent(slider.value, 50);
    slider.style.setProperty("--p", value + "%");
    if (label) {
      label.textContent = value + "%";
    }
    if (settingsData) {
      settingsData[key] = value;
    }
    pending = { value, save: true };
    flush();
  });
}

bindSensitivitySlider(
  "edge-sensitivity",
  "edge-sensitivity-value",
  "edge_sensitivity",
  "set_edge_sensitivity"
);
bindSensitivitySlider(
  "eye-sensitivity",
  "eye-sensitivity-value",
  "eye_sensitivity",
  "set_eye_sensitivity"
);
bindSensitivitySlider(
  "island-transparency",
  "island-transparency-value",
  "island_transparency",
  "set_island_transparency"
);
// Keep the per-theme island values in the page data in step with the slider.
const islandSlider = document.getElementById("island-transparency");
if (islandSlider) {
  islandSlider.addEventListener("input", () => {
    if (settingsData && settingsData.island_percents) {
      settingsData.island_percents[settingsData.current.theme] =
        clampPercent(islandSlider.value, 0);
    }
  });
}
const settingsBody = document.getElementById("settings-body");
const settingsTabs = Array.from(document.querySelectorAll(".nav-tab"));

function activateSettingsTab(tab, moveFocus) {
  const target = tab.dataset.tab;
  for (const btn of settingsTabs) {
    const active = btn === tab;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
    btn.tabIndex = active ? 0 : -1;
  }
  for (const pane of document.querySelectorAll(".tab-pane")) {
    const active = pane.dataset.pane === target;
    pane.classList.toggle("active", active);
    pane.hidden = !active;
  }
  if (settingsBody) {
    settingsBody.scrollTop = 0;
  }
  if (moveFocus) {
    tab.focus();
  }
}

for (const tab of settingsTabs) {
  tab.addEventListener("click", () => activateSettingsTab(tab, false));
  tab.addEventListener("keydown", (event) => {
    const index = settingsTabs.indexOf(tab);
    let next = -1;
    if (event.key === "ArrowDown" || event.key === "ArrowRight") {
      next = (index + 1) % settingsTabs.length;
    } else if (event.key === "ArrowUp" || event.key === "ArrowLeft") {
      next = (index - 1 + settingsTabs.length) % settingsTabs.length;
    } else if (event.key === "Home") {
      next = 0;
    } else if (event.key === "End") {
      next = settingsTabs.length - 1;
    }
    if (next >= 0) {
      event.preventDefault();
      activateSettingsTab(settingsTabs[next], true);
    }
  });
}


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
    cancelOrbWarmUp(true);
    cancelTooltipWarmUp(true);
  });
  orb.addEventListener("focus", () => {
    cancelOrbWarmUp(true);
    cancelTooltipWarmUp(true);
  });
  orb.addEventListener("pointerdown", () => {
    cancelOrbWarmUp(true);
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
