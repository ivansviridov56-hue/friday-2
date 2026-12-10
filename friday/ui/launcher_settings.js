// Settings UI inside the "Ассистент" tab for custom launcher apps, websites and scenes.
// Loaded before app.js; app.js calls window.fridayLauncherSettings.render(settingsData, onUpdate).
(function () {
  const MAX_TARGETS = 40, MAX_SCENES = 20, MAX_STEPS = 8, MAX_ALIASES = 12;
  const $ = (id) => document.getElementById("launcher-" + id);
  const mk = (tag, cls, text) => {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined) n.textContent = text;
    return n;
  };
  const onEnter = (el, fn) => el && el.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); fn(); }
  });

  let currentData = null, onUpdateData = null, draftSteps = [];
  const timers = { target: 0, scene: 0 };

  function cleanText(raw, maxLen) {
    const s = String(raw || "").trim().replace(/\s+/g, " ");
    return !s || s.length > maxLen || /[\x00-\x1f]/.test(s) ? "" : s;
  }

  function parseAliasesText(raw) {
    const out = [], seen = new Set();
    for (const part of String(raw || "").split(",")) {
      const cleaned = cleanText(part, 60);
      if (!cleaned) continue;
      const norm = cleaned.toLowerCase().replace(/ё/g, "е");
      if (seen.has(norm)) continue;
      seen.add(norm);
      out.push(cleaned);
      if (out.length > MAX_ALIASES) return null;
    }
    return out;
  }

  function setFeedback(box, key, text, kind) {
    clearTimeout(timers[key]);
    if (!box) return;
    box.hidden = !text;
    box.textContent = text || "";
    box.className = text ? "setting-feedback " + (kind === "error" ? "is-error" : "is-ok") : "setting-feedback";
    if (text && kind === "ok") timers[key] = setTimeout(() => setFeedback(box, key, "", ""), 2500);
  }

  function availableChoices(data) {
    const builtins = (data && Array.isArray(data.launcher_builtin_targets)) ? data.launcher_builtin_targets : [];
    const custom = Object.entries((data && data.launcher_targets) || {}).map(([key, spec]) => ({
      key, label: (spec && spec.label) || key,
    }));
    return builtins.map((i) => ({ key: i.key, label: i.label })).concat(custom);
  }

  function syncKindUi() {
    const kind = $("target-kind"), val = $("target-value"), browse = $("target-browse");
    if (kind && val && browse) {
      browse.hidden = kind.value !== "exe";
      val.placeholder = kind.value === "url" ? "https://..."
        : kind.value === "exe" ? "C:\\Program Files\\...\\app.exe" : "Publisher.App_id!App";
    }
    const sk = $("step-kind"), st = $("step-target"), sv = $("step-volume-wrap");
    if (sk && st && sv) { st.hidden = sk.value !== "open"; sv.hidden = sk.value !== "volume_set"; }
  }

  function describeStep(step, choices) {
    if (step.kind === "music_pause") return "Пауза музыки";
    if (step.kind === "volume_set") return "Громкость " + step.percent + "%";
    const found = choices.find((c) => c.key === step.target);
    return "Открыть " + (found ? found.label : step.target);
  }

  function buildItemRow(titleNode, metaText, delLabel, onDelete) {
    const row = mk("div", "launcher-item-row"), info = mk("div", "launcher-item-info");
    info.append(titleNode, mk("span", "launcher-item-meta", metaText));
    const del = mk("button", "launcher-del-btn", "✕");
    del.type = "button";
    del.setAttribute("aria-label", delLabel);
    del.addEventListener("click", onDelete);
    row.append(info, del);
    return row;
  }

  function renderStepDropdown(data) {
    const select = $("step-target");
    if (!select) return;
    const prev = select.value, choices = availableChoices(data);
    select.replaceChildren(...choices.map((c) => {
      const opt = mk("option", "", c.label);
      opt.value = c.key;
      return opt;
    }));
    if (choices.some((c) => c.key === prev)) select.value = prev;
  }

  function renderDraftSteps() {
    const box = $("scene-steps");
    if (!box) return;
    box.replaceChildren();
    if (!draftSteps.length) { box.appendChild(mk("span", "setting-hint", "Шаги не добавлены")); return; }
    const choices = availableChoices(currentData);
    draftSteps.forEach((step, idx) => {
      const chip = mk("span", "launcher-step-chip"), rm = mk("button", "launcher-chip-del", "✕");
      rm.type = "button";
      rm.setAttribute("aria-label", "Убрать шаг");
      rm.addEventListener("click", () => { draftSteps.splice(idx, 1); renderDraftSteps(); });
      chip.append(mk("span", "", (idx + 1) + ". " + describeStep(step, choices)), rm);
      box.appendChild(chip);
    });
  }

  function renderTargetsList(data) {
    const box = $("targets-list");
    if (!box) return;
    const entries = Object.entries((data && data.launcher_targets) || {});
    box.replaceChildren();
    if (!entries.length) { box.appendChild(mk("p", "setting-hint", "Пока нет своих программ или сайтов")); return; }
    for (const [name, spec] of entries) {
      const label = (spec && spec.label) || name, title = mk("span", "launcher-item-title");
      title.append(mk("span", "launcher-item-badge", spec.url ? "Сайт" : "Программа"), document.createTextNode(label));
      const aliases = Array.isArray(spec.aliases) && spec.aliases.length ? " · фразы: " + spec.aliases.join(", ") : "";
      box.appendChild(buildItemRow(title, (spec.url || spec.exe || spec.aumid || "") + aliases, "Удалить " + label, () => {
        const next = { ...((currentData && currentData.launcher_targets) || {}) };
        delete next[name];
        saveApi("set_launcher_targets", [next], $("target-status"), "target", "Проверьте название, путь или ссылку", "Удалено");
      }));
    }
  }

  function renderScenesList(data) {
    const box = $("scenes-list");
    if (!box) return;
    const entries = Object.entries((data && data.launcher_scenes) || {});
    const aliasesMap = (data && data.launcher_scene_aliases) || {}, choices = availableChoices(data);
    box.replaceChildren();
    if (!entries.length) { box.appendChild(mk("p", "setting-hint", "Пока нет своих сцен")); return; }
    for (const [name, steps] of entries) {
      const summary = (steps || []).map((st) => describeStep(st, choices)).join(" · ");
      const al = Array.isArray(aliasesMap[name]) && aliasesMap[name].length ? " · фразы: " + aliasesMap[name].join(", ") : "";
      box.appendChild(buildItemRow(mk("span", "launcher-item-title", name), summary + al, "Удалить сцену " + name, () => {
        const nextScenes = { ...((currentData && currentData.launcher_scenes) || {}) };
        const nextAliases = { ...((currentData && currentData.launcher_scene_aliases) || {}) };
        delete nextScenes[name]; delete nextAliases[name];
        saveApi("set_launcher_scenes", [nextScenes, nextAliases], $("scene-status"), "scene", "Проверьте название сцены и шаги", "Сцена удалена");
      }));
    }
  }

  async function saveApi(method, args, statusEl, timerKey, errMsg, okMsg, onSaved) {
    const api = window.pywebview && window.pywebview.api;
    if (!api || !api[method]) return;
    try {
      if (!(await api[method](...args))) return setFeedback(statusEl, timerKey, errMsg, "error");
      if (onSaved) onSaved();
      currentData = await api.get_settings();
      if (onUpdateData) onUpdateData(currentData);
      renderAll(currentData);
      setFeedback(statusEl, timerKey, okMsg, "ok");
    } catch (error) {
      console.error(error);
      setFeedback(statusEl, timerKey, "Не удалось сохранить", "error");
    }
  }

  function submitTarget() {
    const statusEl = $("target-status"), nameEl = $("target-name"), kindEl = $("target-kind");
    const valEl = $("target-value"), aliasesEl = $("target-aliases");
    const name = cleanText(nameEl && nameEl.value, 60), kind = kindEl ? kindEl.value : "url";
    let val = cleanText(valEl && valEl.value, 512);
    if (kind === "exe") val = val.replace(/^"(.*)"$/, "$1").trim();
    const aliases = parseAliasesText(aliasesEl && aliasesEl.value);
    if (!name || !val) return setFeedback(statusEl, "target", "Укажите название и адрес или путь", "error");
    if (kind === "url" && !/^https?:\/\/\S+/i.test(val)) {
      return setFeedback(statusEl, "target", "Ссылка должна начинаться с http:// или https://", "error");
    }
    if (aliases === null) return setFeedback(statusEl, "target", "Слишком много синонимов (макс. 12)", "error");
    const next = { ...((currentData && currentData.launcher_targets) || {}) };
    if (!next[name] && Object.keys(next).length >= MAX_TARGETS) {
      return setFeedback(statusEl, "target", "Можно добавить не более 40 программ и сайтов", "error");
    }
    next[name] = aliases.length ? { label: name, [kind]: val, aliases } : { label: name, [kind]: val };
    saveApi("set_launcher_targets", [next], statusEl, "target", "Проверьте название, путь или ссылку", "Добавлено", () => {
      nameEl.value = ""; valEl.value = ""; if (aliasesEl) aliasesEl.value = "";
    });
  }

  function addDraftStep() {
    const statusEl = $("scene-status");
    const maxSteps = (currentData && currentData.launcher_max_scene_steps) || MAX_STEPS;
    if (draftSteps.length >= maxSteps) return setFeedback(statusEl, "scene", "Максимум " + maxSteps + " шагов в сцене", "error");
    const kind = ($("step-kind") && $("step-kind").value) || "open";
    if (kind === "music_pause") {
      draftSteps.push({ kind: "music_pause" });
    } else if (kind === "volume_set") {
      const raw = $("step-volume") ? String($("step-volume").value).trim() : "";
      const pct = raw === "" ? NaN : Math.min(100, Math.max(0, Math.round(Number(raw))));
      if (!Number.isFinite(pct)) return setFeedback(statusEl, "scene", "Громкость от 0 до 100%", "error");
      draftSteps.push({ kind: "volume_set", percent: pct });
    } else if ($("step-target") && $("step-target").value) {
      draftSteps.push({ kind: "open", target: $("step-target").value });
    }
    setFeedback(statusEl, "scene", "", "");
    renderDraftSteps();
  }

  function submitScene() {
    const statusEl = $("scene-status"), nameEl = $("scene-name"), aliasesEl = $("scene-aliases");
    const name = cleanText(nameEl && nameEl.value, 60), aliases = parseAliasesText(aliasesEl && aliasesEl.value);
    if (!name) return setFeedback(statusEl, "scene", "Введите название сцены", "error");
    if (!draftSteps.length) return setFeedback(statusEl, "scene", "Добавьте хотя бы один шаг", "error");
    if (aliases === null) return setFeedback(statusEl, "scene", "Слишком много синонимов (макс. 12)", "error");
    const nextScenes = { ...((currentData && currentData.launcher_scenes) || {}) };
    if (!nextScenes[name] && Object.keys(nextScenes).length >= MAX_SCENES) {
      return setFeedback(statusEl, "scene", "Можно добавить не более 20 сцен", "error");
    }
    const nextAliases = { ...((currentData && currentData.launcher_scene_aliases) || {}) };
    nextScenes[name] = draftSteps.map((s) => ({ ...s }));
    if (aliases.length) nextAliases[name] = aliases; else delete nextAliases[name];
    saveApi("set_launcher_scenes", [nextScenes, nextAliases], statusEl, "scene", "Проверьте название сцены и шаги", "Сцена сохранена", () => {
      nameEl.value = ""; if (aliasesEl) aliasesEl.value = ""; draftSteps = [];
    });
  }

  if ($("target-kind")) $("target-kind").addEventListener("change", syncKindUi);
  if ($("step-kind")) $("step-kind").addEventListener("change", syncKindUi);
  if ($("target-browse")) {
    $("target-browse").addEventListener("click", async () => {
      const api = window.pywebview && window.pywebview.api;
      if (!api || !api.browse_launcher_exe) return;
      try {
        const picked = await api.browse_launcher_exe();
        if (!picked) return;
        $("target-value").value = picked;
        if (!$("target-name").value.trim()) $("target-name").value = (picked.split(/[\\/]/).pop() || "").replace(/\.exe$/i, "");
        setFeedback($("target-status"), "target", "", "");
      } catch (error) { console.error(error); }
    });
  }
  if ($("target-add")) $("target-add").addEventListener("click", submitTarget);
  if ($("step-add")) $("step-add").addEventListener("click", addDraftStep);
  if ($("scene-save")) $("scene-save").addEventListener("click", submitScene);
  ["target-name", "target-value", "target-aliases"].forEach((id) => onEnter($(id), submitTarget));
  onEnter($("step-volume"), addDraftStep);
  ["scene-name", "scene-aliases"].forEach((id) => onEnter($(id), submitScene));

  function renderAll(data) {
    currentData = data; syncKindUi(); renderStepDropdown(data);
    renderTargetsList(data); renderScenesList(data); renderDraftSteps();
  }

  window.fridayLauncherSettings = {
    render(data, onUpdate) { onUpdateData = onUpdate || onUpdateData; renderAll(data); },
    clearFeedback() { setFeedback($("target-status"), "target", "", ""); setFeedback($("scene-status"), "scene", "", ""); },
  };
})();
