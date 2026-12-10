// Settings UI inside the "Ассистент" tab for custom launcher apps, websites and scenes.
// Loaded before app.js; app.js calls window.fridayLauncherSettings.render(settingsData, onUpdate).
(function () {
  const MAX_TARGETS = 40, MAX_SCENES = 20, MAX_STEPS = 8, MAX_ALIASES = 12;
  const $ = (id) => document.getElementById("launcher-" + id);
  const valOf = (id) => ($(id) ? $(id).value : "");
  const setVal = (id, v) => { if ($(id)) $(id).value = v; };
  const setText = (id, t) => { if ($(id)) $(id).textContent = t; };
  const setHidden = (id, h) => { if ($(id)) $(id).hidden = h; };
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
  let editingTarget = null, editingScene = null;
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

  function normalizeUrlInput(raw) {
    if (/^(?:localhost(?::\d+)?(?:\/\S*)?|[^\s/:]+\.[^\s/]+(?:\/\S*)?)$/i.test(raw)) {
      return (/^localhost(?::|\/|$)/i.test(raw) ? "http://" : "https://") + raw;
    }
    return raw;
  }

  function availableChoices(data) {
    const builtins = (data && Array.isArray(data.launcher_builtin_targets)) ? data.launcher_builtin_targets : [];
    const custom = Object.entries((data && data.launcher_targets) || {}).map(([key, spec]) => ({
      key, label: (spec && spec.label) || key,
    }));
    return builtins.map((i) => ({ key: i.key, label: i.label })).concat(custom);
  }

  function syncKindUi() {
    const kind = valOf("target-kind"), val = $("target-value");
    setHidden("target-browse", kind !== "exe");
    if (val) val.placeholder = kind === "url" ? "https://..." : kind === "exe" ? "C:\\Program Files\\...\\app.exe" : "Publisher.App_id!App";
    const sk = valOf("step-kind");
    setHidden("step-target", sk !== "open");
    setHidden("step-volume-wrap", sk !== "volume_set");
  }

  function describeStep(step, choices) {
    if (step.kind === "music_pause") return "Пауза музыки";
    if (step.kind === "volume_set") return "Громкость " + step.percent + "%";
    const found = choices.find((c) => c.key === step.target);
    return "Открыть " + (found ? found.label : step.target);
  }

  function makeIconBtn(cls, icon, label, tip, onClick) {
    const btn = mk("button", cls, icon);
    btn.type = "button"; btn.title = tip; btn.setAttribute("aria-label", label);
    btn.addEventListener("click", onClick);
    return btn;
  }

  function buildItemRow(titleNode, metaText, tip, isEditing, editLabel, onEdit, delLabel, onDelete) {
    const row = mk("div", "launcher-item-row" + (isEditing ? " is-editing" : ""));
    const info = mk("div", "launcher-item-info");
    if (tip) info.title = tip;
    info.append(titleNode, mk("span", "launcher-item-meta", metaText));
    const actions = mk("div", "launcher-row-actions");
    actions.append(makeIconBtn("launcher-edit-btn", "✎", editLabel, "Редактировать", onEdit), makeIconBtn("launcher-del-btn", "✕", delLabel, "Удалить", onDelete));
    row.append(info, actions);
    return row;
  }

  function resetTargetForm(rerender) {
    editingTarget = null;
    setVal("target-name", ""); setVal("target-value", ""); setVal("target-aliases", "");
    setText("target-add", "Добавить"); setHidden("target-cancel", true);
    if (rerender) renderTargetsList(currentData);
  }

  function startEditTarget(name, spec) {
    editingTarget = name;
    setVal("target-name", name); setVal("target-kind", spec.url ? "url" : spec.exe ? "exe" : "aumid");
    setVal("target-value", spec.url || spec.exe || spec.aumid || "");
    setVal("target-aliases", Array.isArray(spec.aliases) ? spec.aliases.join(", ") : "");
    setText("target-add", "Сохранить"); setHidden("target-cancel", false);
    syncKindUi(); setFeedback($("target-status"), "target", "", ""); renderTargetsList(currentData);
    if ($("target-name")) $("target-name").focus();
  }

  function resetSceneForm(rerender) {
    editingScene = null; draftSteps = [];
    setVal("scene-name", ""); setVal("scene-aliases", "");
    setText("scene-save", "Сохранить сцену"); setHidden("scene-cancel", true);
    renderDraftSteps(); if (rerender) renderScenesList(currentData);
  }

  function startEditScene(name, steps, aliases) {
    editingScene = name; draftSteps = (steps || []).map((st) => ({ ...st }));
    setVal("scene-name", name); setVal("scene-aliases", Array.isArray(aliases) ? aliases.join(", ") : "");
    setText("scene-save", "Сохранить"); setHidden("scene-cancel", false);
    setFeedback($("scene-status"), "scene", "", ""); renderDraftSteps(); renderScenesList(currentData);
    if ($("scene-name")) $("scene-name").focus();
  }

  function renderStepDropdown(data) {
    const select = $("step-target");
    if (!select) return;
    const prev = select.value, choices = availableChoices(data);
    select.replaceChildren(...choices.map((c) => { const o = mk("option", "", c.label); o.value = c.key; return o; }));
    if (choices.some((c) => c.key === prev)) select.value = prev;
  }

  function renderDraftSteps() {
    const box = $("scene-steps");
    if (!box) return;
    box.replaceChildren();
    if (!draftSteps.length) { box.appendChild(mk("span", "setting-hint", "Шаги не добавлены")); return; }
    const choices = availableChoices(currentData);
    draftSteps.forEach((step, idx) => {
      const chip = mk("span", "launcher-step-chip");
      const rm = makeIconBtn("launcher-chip-del", "✕", "Убрать шаг", "Убрать шаг", () => { draftSteps.splice(idx, 1); renderDraftSteps(); });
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
      const meta = (spec.url || spec.exe || spec.aumid || "") + aliases;
      box.appendChild(buildItemRow(title, meta, label + " — " + meta, editingTarget === name, "Редактировать " + label, () => startEditTarget(name, spec), "Удалить " + label, () => {
        const next = { ...((currentData && currentData.launcher_targets) || {}) };
        delete next[name];
        saveApi("set_launcher_targets", [next], $("target-status"), "target", "Проверьте название, путь или ссылку", "Удалено", () => { if (editingTarget === name) resetTargetForm(false); });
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
      const meta = summary + al;
      box.appendChild(buildItemRow(mk("span", "launcher-item-title", name), meta, name + " — " + meta, editingScene === name, "Редактировать сцену " + name, () => startEditScene(name, steps, aliasesMap[name]), "Удалить сцену " + name, () => {
        const nextScenes = { ...((currentData && currentData.launcher_scenes) || {}) };
        const nextAliases = { ...((currentData && currentData.launcher_scene_aliases) || {}) };
        delete nextScenes[name]; delete nextAliases[name];
        saveApi("set_launcher_scenes", [nextScenes, nextAliases], $("scene-status"), "scene", "Проверьте название сцены и шаги", "Сцена удалена", () => { if (editingScene === name) resetSceneForm(false); });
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
    const statusEl = $("target-status"), name = cleanText(valOf("target-name"), 60), kind = valOf("target-kind") || "url";
    let val = cleanText(valOf("target-value"), 512);
    if (kind === "exe") val = val.replace(/^"(.*)"$/, "$1").trim();
    if (kind === "url") val = normalizeUrlInput(val);
    const aliases = parseAliasesText(valOf("target-aliases"));
    if (!name || !val) return setFeedback(statusEl, "target", "Укажите название и адрес или путь", "error");
    if (kind === "url" && !/^https?:\/\/\S+/i.test(val)) return setFeedback(statusEl, "target", "Ссылка должна начинаться с http:// или https://", "error");
    if (aliases === null) return setFeedback(statusEl, "target", "Слишком много синонимов (макс. 12)", "error");
    const next = { ...((currentData && currentData.launcher_targets) || {}) };
    if (editingTarget && editingTarget !== name) delete next[editingTarget];
    if (!next[name] && Object.keys(next).length >= MAX_TARGETS) return setFeedback(statusEl, "target", "Можно добавить не более 40 программ и сайтов", "error");
    next[name] = aliases.length ? { label: name, [kind]: val, aliases } : { label: name, [kind]: val };
    saveApi("set_launcher_targets", [next], statusEl, "target", "Проверьте название, путь или ссылку", editingTarget ? "Сохранено" : "Добавлено", () => resetTargetForm(false));
  }

  function addDraftStep() {
    const statusEl = $("scene-status"), maxSteps = (currentData && currentData.launcher_max_scene_steps) || MAX_STEPS;
    if (draftSteps.length >= maxSteps) return setFeedback(statusEl, "scene", "Максимум " + maxSteps + " шагов в сцене", "error");
    const kind = valOf("step-kind") || "open";
    if (kind === "music_pause") draftSteps.push({ kind: "music_pause" });
    else if (kind === "volume_set") {
      const raw = String(valOf("step-volume")).trim();
      const pct = raw === "" ? NaN : Math.min(100, Math.max(0, Math.round(Number(raw))));
      if (!Number.isFinite(pct)) return setFeedback(statusEl, "scene", "Громкость от 0 до 100%", "error");
      draftSteps.push({ kind: "volume_set", percent: pct });
    } else if (valOf("step-target")) draftSteps.push({ kind: "open", target: valOf("step-target") });
    setFeedback(statusEl, "scene", "", ""); renderDraftSteps();
  }

  function submitScene() {
    const statusEl = $("scene-status"), name = cleanText(valOf("scene-name"), 60), aliases = parseAliasesText(valOf("scene-aliases"));
    if (!name) return setFeedback(statusEl, "scene", "Введите название сцены", "error");
    if (!draftSteps.length) return setFeedback(statusEl, "scene", "Добавьте хотя бы один шаг", "error");
    if (aliases === null) return setFeedback(statusEl, "scene", "Слишком много синонимов (макс. 12)", "error");
    const nextScenes = { ...((currentData && currentData.launcher_scenes) || {}) };
    const nextAliases = { ...((currentData && currentData.launcher_scene_aliases) || {}) };
    if (editingScene && editingScene !== name) { delete nextScenes[editingScene]; delete nextAliases[editingScene]; }
    if (!nextScenes[name] && Object.keys(nextScenes).length >= MAX_SCENES) return setFeedback(statusEl, "scene", "Можно добавить не более 20 сцен", "error");
    nextScenes[name] = draftSteps.map((s) => ({ ...s }));
    if (aliases.length) nextAliases[name] = aliases; else delete nextAliases[name];
    saveApi("set_launcher_scenes", [nextScenes, nextAliases], statusEl, "scene", "Проверьте название сцены и шаги", "Сцена сохранена", () => resetSceneForm(false));
  }

  if ($("target-kind")) $("target-kind").addEventListener("change", syncKindUi);
  if ($("step-kind")) $("step-kind").addEventListener("change", syncKindUi);
  if ($("target-browse")) $("target-browse").addEventListener("click", async () => {
    const api = window.pywebview && window.pywebview.api;
    if (!api || !api.browse_launcher_exe) return;
    try {
      const picked = await api.browse_launcher_exe();
      if (!picked) return;
      setVal("target-value", picked);
      if (!valOf("target-name").trim()) setVal("target-name", (picked.split(/[\\/]/).pop() || "").replace(/\.exe$/i, ""));
      setFeedback($("target-status"), "target", "", "");
    } catch (error) { console.error(error); }
  });
  if ($("target-add")) $("target-add").addEventListener("click", submitTarget);
  if ($("target-cancel")) $("target-cancel").addEventListener("click", () => { resetTargetForm(true); setFeedback($("target-status"), "target", "", ""); });
  if ($("step-add")) $("step-add").addEventListener("click", addDraftStep);
  if ($("scene-save")) $("scene-save").addEventListener("click", submitScene);
  if ($("scene-cancel")) $("scene-cancel").addEventListener("click", () => { resetSceneForm(true); setFeedback($("scene-status"), "scene", "", ""); });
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
