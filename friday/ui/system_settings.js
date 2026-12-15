// Windows autostart and shortcut controls inside the "Ассистент" settings tab.
// Loaded before app.js; app.js calls window.fridaySystemSettings.refresh().
(function () {
  const section = document.getElementById("sec-system-launch");
  const switchHost = document.getElementById("opt-autostart");
  const shortcutBtn = document.getElementById("create-shortcuts-btn");
  const statusEl = document.getElementById("system-launch-status");
  let autostartEnabled = false;
  let autostartSupported = false;
  let feedbackTimer = 0;

  function setFeedback(text, kind) {
    clearTimeout(feedbackTimer);
    if (!statusEl) return;
    if (!text) {
      statusEl.hidden = true;
      statusEl.textContent = "";
      statusEl.className = "setting-feedback";
      return;
    }
    statusEl.textContent = text;
    statusEl.className = "setting-feedback " + (kind === "error" ? "is-error" : "is-ok");
    statusEl.hidden = false;
    if (kind === "ok") {
      feedbackTimer = setTimeout(() => setFeedback("", ""), 3000);
    }
  }

  function renderSwitch() {
    if (!switchHost) return;
    switchHost.replaceChildren();
    const btn = document.createElement("button");
    btn.type = "button";
    btn.id = "autostart-switch";
    btn.className = "switch" + (autostartEnabled ? " on" : "");
    btn.setAttribute("role", "switch");
    btn.setAttribute("aria-checked", String(autostartEnabled));
    btn.setAttribute("aria-label", "Запускать вместе с Windows");
    btn.disabled = !autostartSupported;
    const thumb = document.createElement("span");
    thumb.className = "switch-thumb";
    btn.appendChild(thumb);
    btn.addEventListener("click", async () => {
      const api = window.pywebview && window.pywebview.api;
      if (!api || !api.set_autostart || btn.disabled) return;
      const target = !autostartEnabled;
      btn.disabled = true;
      try {
        const res = await api.set_autostart(target);
        if (res && res.ok) {
          autostartEnabled = Boolean(res.enabled);
          setFeedback(autostartEnabled ? "Автозапуск включён" : "Автозапуск выключен", "ok");
        } else {
          if (res && typeof res.enabled === "boolean") {
            autostartEnabled = res.enabled;
          }
          setFeedback((res && res.error) || "Не удалось изменить автозапуск", "error");
        }
      } catch (err) {
        console.error(err);
        setFeedback("Не удалось изменить автозапуск", "error");
      } finally {
        renderSwitch();
      }
    });
    switchHost.appendChild(btn);
  }

  async function refresh() {
    const api = window.pywebview && window.pywebview.api;
    if (!api || !api.get_system_integration) {
      if (section) section.hidden = true;
      return;
    }
    try {
      const info = await api.get_system_integration();
      autostartEnabled = Boolean(info && info.autostart);
      autostartSupported = Boolean(info && info.autostart_supported);
      const shortcutsSupported = Boolean(info && info.shortcuts_supported);
      if (section) {
        section.hidden = !autostartSupported && !shortcutsSupported;
      }
      if (shortcutBtn) {
        shortcutBtn.disabled = !shortcutsSupported;
      }
      renderSwitch();
    } catch (err) {
      console.error(err);
    }
  }

  if (shortcutBtn) {
    shortcutBtn.addEventListener("click", async () => {
      const api = window.pywebview && window.pywebview.api;
      if (!api || !api.create_desktop_shortcuts || shortcutBtn.disabled) return;
      shortcutBtn.disabled = true;
      try {
        const res = await api.create_desktop_shortcuts();
        if (res && res.ok) {
          setFeedback("Ярлык создан на рабочем столе и в меню «Пуск»", "ok");
        } else {
          setFeedback((res && res.error) || "Не удалось создать ярлык", "error");
        }
      } catch (err) {
        console.error(err);
        setFeedback("Не удалось создать ярлык", "error");
      } finally {
        shortcutBtn.disabled = false;
      }
    });
  }

  renderSwitch();
  window.fridaySystemSettings = {
    refresh,
    clearFeedback: () => setFeedback("", ""),
  };
})();
