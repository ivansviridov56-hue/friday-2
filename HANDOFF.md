# Handoff (read this first in a new chat)

1. Read CLAUDE.md, then PROGRESS.md (old stages are in PROGRESS_ARCHIVE.md). Get push access to the repo and work as in CLAUDE.md rule 10.
2. Check the latest test baseline in PROGRESS.md. Verify the working branch on Windows before merging.
3. Continue from the "Next" section of PROGRESS.md. Unchosen ideas are in IDEAS.md (the user picked none on 2026-12-06).
4. At the end of the session, update PROGRESS.md and this file.

## Current state

**Working branch: island-frame-refactor**. Windows tests on 1d4552e:
4004 passed in 23.43 s. The user ran the probe with the main window
minimized throughout on a 165 Hz screen. Keep the existing frame rate.
Only the island player expands in step 3. No merge without approval.
Windows on c6b46b9: 4007 passed in 12.29 s and live check OK at 125%.
Windows on f52e716: 4009 passed in 13.26 s and live check OK.
Windows on 189e6cf: 4010 passed in 12.98 s and live check OK.
Live check on 16baa21 OK. Windows on 7d66105: 4016 passed in 13.79 s,
live check OK. Windows on aaca7d7: 4019 passed in 12.13 s, Low and Normal
confirmed, restore OK. Windows on 9d982c6: 4024 passed in 13.65 s.
Windows on 820038a: 4029 passed in 12.62 s. Repeated voice memory stabilized.
Windows on 4d403d2: 4034 passed in 12.33 s. Keep default Silero settings.
Windows on cac2fb6: 4045 passed in 13.16 s. Synthetic probe complete.
Windows on 039ed62: 4054 passed in 12.74 s. Keep Whisper float16 and
current warm-up. User declined recognition tuning and a precision switch.
Two Windows listening runs on ee60e85 failed with RuntimeError on v5_6_ru.
Windows listening on c04f125 succeeded. Keep v5_ru (4 wins, 3 ties,
1 win for v5_6_ru). No paid voices or repeat Edge test.
Windows GigaAM probe completed. Live STT now auto-selects cached GigaAM.
Windows speech warm-up confirmed. Three commands at a distance took 531,
343 and 531 ms. Live E2E-only decoding and timing added. Linux 4092 passed,
two Windows skips. Next check live CUDA timing at normal distance after idle.
Keep data/gigaam-env separate. No change to Silero or Whisper precision.
The entries below are historical.

Stages 0-8e done: persona, LLM client with fallback chain, TTS (with retry), STT,
microphone capture, push-to-talk on mouse side button X2, dialogue memory,
conversation loop, desktop window (PyWebView, dark theme, chat + state indicator
with loading and error states), Yandex Music (control, play a song by name,
play an artist by name).
Stage 9: My Wave by voice.
Run it with `python -m friday.voice`. Repo is public on GitHub, CI should be green.
Stage 10 (screen vision) done. 
Stage 11 (wake word) done: 11a-11e. The listener is wired into voice.py and OFF by default
(WAKE_WORD=1 in .env turns it on; WAKE_DEBUG=1 prints what was heard, for tuning only). Checked in
a quiet room and with music on speakers. 
Stage 12 (TTS fallback) done: Edge first (one try), the local Windows voice Irina for chunks Edge
cannot voice. Stage 13a done: music commands tolerate recognition slips (glued and smeared words).
Stage 13b done: My Wave works with a minimized Yandex Music window (a tray-hidden Music is not handled, see PROGRESS notes). The My Wave handler had been dropped from voice.py in stage 10d
and is wired in again.
Stage 13c done: after My Wave starts, a Yandex Music window that Friday restored is minimized back.
Stage 13d done: the handler chain is built by name in friday/command_chain.py (a missing handler fails at startup).
Stage 13e done: My Wave also works with Yandex Music closed (the wave link is opened only when no Music process exists).
Stage 13f done: the main voice is local Silero v5_ru (kseniya); Edge is an option via TTS_ENGINE=edge.
Stage 13g done: Latin words are spelled in Cyrillic before the Silero voice (friday/translit.py).
Stage 15a done: new window design (friday/ui/: index.html, styles.css, app.js), circle colour follows the state.
Stage 15b done: circles follow the microphone loudness while listening (level_meter.py, level_publisher.py).
Stage 16 done: text input in the window (friday/text_input.py, field under the chat); typed text goes the same way as a phrase from the wake listener.
Stage 17 done: frameless window with own minimize / close buttons, drag by the header, resize by the right / bottom edge and corner (friday/window_controls.py, friday/window_api.py).
Stage 18 done: window layout (chat column on the left, island input bar, music circle placeholder); the look of the circles is open.
Stage 18b done: input island (compact, opens on hover / focus / text, grows with the text, Enter sends, Shift+Enter adds a line). Slight text jitter on fast typing is a known postponed issue.
Stage 18c done: input island smaller, slower opening, raised. Stage 19a done: the music circle shows the cover of the current Yandex Music track (hidden when Music is closed, stays on pause); friday/cover_publisher.py + cover_source.py; animations of the circle postponed.
Stage 20a done: the look of the background circles is switchable by CIRCLES in .env (classic, blobs, equalizer, dots); each look is one file in friday/ui/circles/; the choice in the app settings comes later.
Stage 21 done: colour themes (THEME in .env: classic, windows, black; one CSS file per theme in friday/ui/themes/) and state colours for the 
grey themes; the choice in the app settings comes later.
Stage 22a done: settings screen (gear in the header, panel on the right) with the theme and the look of the circles; the choice is saved in data/settings.json and wins over .env.
Stage 23 done: theme "win11" with a real blurred window background (friday/backdrop_logic.py, friday/win_backdrop.py, friday/ui/themes/win11.css); the blur stays when the window is inactive. Accent is fixed for now.
Stage 23d done: the accent colour of the win11 theme follows the Windows accent (friday/accent_*.py), re-read every 3 s.
Stage 23e done: a dark veil hides the abrupt blur redraw when the wallpaper changes (friday/wallpaper_source.py, friday/wallpaper_watcher.py, event WallpaperChanging); now works in every theme (stage 24f).
Stage 24 done: window transparency slider in the settings, saved per theme (friday/transparency.py, friday/backdrop_tint.py, class Backdrop in friday/win_backdrop.py); in win11 it moves the Windows tint, in the other themes it thins the page background over a fixed tint.
Stage 24e done: each theme has its own colour under the transparent page (TINT_COLORS and tint_for in friday/backdrop_logic.py: classic #0c0f1d, windows #202020, black #010101, win11 #202020); the page no longer paints its own background; at 100 % only the blur is left. Black uses #010101, because a fully black tint with opacity 0 makes Windows draw its own black (guarded by a test).
Stage 24f done: the wallpaper veil works in every theme, not only in win11 (the win11-only check was removed from coverWallpaperChange in friday/ui/app.js; the veil rules moved from themes/win11.css to styles.css; the veil colour follows the theme: classic #0c0f1d, black #010101, others #202020).
Stage 25a done: tray icon (friday/tray.py, pystray + pillow) with the menu "Открыть" / "Выйти"; the window's X button and Alt+F4 only hide the window, the app exits only through the tray "Выйти" (friday/window_lifecycle.py, wired in friday/window.py and friday/voice.py). Voice, wake word and X2 keep working with the window hidden. The minimize button still minimizes to the taskbar.
Stage 25b done: the top-edge island is a Qt (PySide6) window in its own process (friday/island_qt.py window, island_process.py control, island_bridge.py forwarding of state, theme and answer text, island_logic.py colours and clip_text); hangs from the top edge like a notch, colours follow the window theme, shows her answer (up to two lines) and hides it 1.5 s after she stops speaking; always visible for now. Next: replace the dot, island settings.
Stage 25b-7 done (wavy edge of the island, transparency fixed). Stage 26 done: the island reveals the
answer text in step with her voice (text_reveal.py, SpeechChunkStarted, reveal / chunk / done channels).
Stage 27 done (smoother island, fps counter FRIDAY_ISLAND_FPS=1). Stage 28 done: the island is a Qt Quick
window (friday/island_quick.py, friday/ui/island.qml, island_model.py, island_shape.py), the old island_qt.py
is removed; the jitter is gone (the layered-window hypothesis was right). The protocol (stdin) and
island_process.py / island_bridge.py are unchanged. Postponed by the user. Stage 27e done: words fade in on the island (friday/word_fade.py, IslandModel.markup, StyledText in island.qml).
Stage 29 done: the island icon has three looks (dot, eyes, equalizer), chosen in the settings (friday/island_looks.py, island_look in data/settings.json).
Stage 30 done: the island icon has a fourth look "blobs" (soft spots, drawn with a radial gradient: SOFT_LOOKS / is_soft_look in friday/island_looks.py, iconSoft in friday/island_quick.py).
Stage 14 done: My Wave by mood ("включи мою спокойную волну": active / fun / calm / sad). Files:
friday/wave_mood.py (logic), wave_mood_ui.py (UI Automation), wave_mood_handler.py (spoken answers);
the handler "wave_mood" stands before "wave" in friday/command_chain.py. Checked by voice.
Stage 31 done: in the win11 theme the island icon (idle and loading) follows the Windows accent (color_for with accent in friday/island_logic.py, command "accent" on the island stdin channel).
Stage 32 done: start a My Wave card by its title ("включи волну <name>"): friday/wave_cards.py,
wave_card_launcher.py, wave_card_ui.py, wave_card_handler.py; handler "wave_card" stands between
"wave_mood" and "wave". Checked by voice. 32d (search fallback) is postponed. Details and open
points are in PROGRESS.md.
Stage 33 done (checked live): the window is cloaked until it is ready and fades in; it fades out on X
and fades in from the tray (window_reveal.py, win_cloak.py, window_fade.py, win_fade.py).
Stage 34 done (checked live): own minimize animation (fade and slide down) from the button and the
taskbar icon (window_fade.py, win_minimize.py).
Stage 36 done (checked live): music-reactive bottom edge of the island (`island_edge` in settings:
wave / smooth / contour / bars / pulse, default `wave`, shown as Выкл / Спектр / Контур / Столбики / Под бит),
driven only by Yandex Music process audio via `proctap` (`music_spectrum.py`, `ym_audio.py`,
`island_edges.py`, `island_shape.py`, `island_model.py`); returns to the calm state wave on pause
and during listening / thinking / speaking / error / expanded text.
Stage 37 done (checked live): soft fade and hidden scrollbar in the chat and the settings panel, own smooth scroll of the chat after a new message (CHAT_SCROLL_MS in app.js), settings panel height limited (--settings-max-h in styles.css).
Stage 38 done (checked live): when the island icon is "eyes", the eyes follow the cursor across the whole monitor in `idle` while collapsed (no answer text), add subtle perspective and narrower gap, return to centre after 5 s without cursor movement, and blend smoothly over 0.25 s on state changes (`eye_gaze.py`, `island_looks.py`, `island_model.py`, `island_quick.py`).
Stage 39 done (checked live): music-reactive dancing eyes on the island (`eye_music` in settings: off / groove / nod / sway / bounce, default off; `eye_bass`: off / pulse / wink / spring / drop, default off, shown only when `eye_music` != off). Combines the smooth `groove` dance with the three discrete beat styles ported from `try-a` (`nod`, `sway`, `bounce`) and optional bass effects (`pulse`, `wink`, `spring`, `drop`), layers cleanly with Stage 38 cursor gaze in `idle` while collapsed, calms down over ~0.5 s on pause, and automatically enables `YandexAudioWatcher` whenever `eye_music` != `off` with `eyes`, even if `island_edge` is `wave` (`eye_groove.py`, `island_looks.py`, `island_model.py`, `island_quick.py`, `island.qml`, `ym_audio.py`, `voice.py`).
Stage 40 done (checked live): separate amplitude sensitivity sliders (0-100 %, default 50 % = 1.0x, 0 % = 0.0x, 100 % = 2.0x) for the eye dance (`eye_sensitivity`, "Чувствительность танца", shown when `eye_music` != off) and the music-reactive bottom edge (`edge_sensitivity`, "Чувствительность кромки", shown when `island_edge` != wave), with live preview on drag and persistence in `data/settings.json` (`eye_groove.py`, `island_edges.py`, `island_shape.py`, `island_model.py`, `island_quick.py`, `island_process.py`, `island_bridge.py`, `ui_events.py`, `ui_bridge.py`, `settings_store.py`, `settings_service.py`, `window_api.py`, `friday/ui/`).
Stage 41 done (checked live, drowsy/sleep ported from try-a): expressive multi-emotion island eyes rendered as smooth 4x-MSAA polygons (`eye_geometry.py`, `eye_catalog.py`, `eye_presets_idle.py`, `eye_presets_attention.py`, `eye_presets_response.py`, `eye_emotions.py`, `eye_blink.py`, `eye_compose.py`, `eye_sleep.py`, `eye_gaze.py`, `island_looks.py`, `island_model.py`, `island_quick.py`, `island_process.py`, `island_bridge.py`, `friday/ui/island.qml`). Supports per-eye tilt, upper/lower eyelids, brow slants, happy smile crescents, 25 emotions across all 6 states + 6 transition/event reactions (`wake_greet`, `listen_perk`, `think_eureka`, `error_wince`, `wake_alert`, `speak_done_smile`), organic random & double blinking, drowsy & sleep cycle after 2 min of quiet (ported from `try-a`, with breathing nod and closed `◡ ◡` arcs), live mic loudness reaction (`LevelChanged`) during `listening`, speech chunk emphasis & end-of-answer smile, instant smooth cursor-interrupt in `idle`, and optimized 165 Hz rendering (cached frame pose + `iconCount = 0` for `eyes`).
Stage 42a-42c done on branch `try-a` (checked live, 1996 tests): island transparency. An own slider per theme
(default 0 %, saved in `data/settings.json` as `island_transparency`), live preview on drag, view "tint" (the
body colour gets an alpha, eyes, text and edge line stay opaque, words fade in by text alpha). Commits 2dc1b12,
c79bc16, 388ac2d. Next: 42d "matte", 42e "glass" probe, 42f look choice. `try-b` is not started yet.
Stage 42d done on `try-a` (checked live, 2017 tests): island view "matte" (soft gradient to a lighter bottom edge and a soft light rim, each switchable: `FRIDAY_ISLAND_VIEW=matte`, `FRIDAY_ISLAND_EDGE=gradient|rim|both`, default view `tint`; restart needed). Files: friday/island_matte.py, island_model.py, island_quick.py, ui/island.qml. Noise for matte is done (42d-3/4): `FRIDAY_ISLAND_NOISE=strong|light` (`1` = strong), texture in physical pixels via `fillItem`. Next: 42e glass probe, 42f look choice in the settings.
Stage 42e done (probe only, glass NOT adopted: real blur works through acrylic + SetWindowRgn, but the wavy region edge is a staircase and each update costs avg 1.24 ms, max 14.4 ms). Next: 42f look choice in the settings (tint / matte, edge look, noise level), now chosen by env variables.
Stage 42f done on `try-a` (checked live, 2031 tests): "Вид острова" in the settings (Прозрачный / Матовый; for Матовый: edge Градиент / Кайма / Оба and noise Выкл / Лёгкий / Сильный), saved in data/settings.json, event IslandViewChanged, env variables are only starting values. Open idea: make the matte rim a soft inner light so the edge line never gets thicker (the user may ask for it). Next: ask the user (try-b comparison or merge).
Stage 42g done (`merge-ab`, checked live, 2053 tests): combined `try-a` and `try-b` by adding a third island view `"glass"` (real Windows 11 desktop/wallpaper blur via companion `Windows.UI.Composition` window in `win_composition.py` + `island_backdrop.py`) alongside `"tint"` and `"matte"`. Conditional `"Режим стекла"` (`acrylic` / `mica` / `gloss`, default `acrylic`, `FRIDAY_ISLAND_GLASS` env fallback, `island_glass.py`, `IslandGlassChanged`), `inset_outline` (0.8 px inward clip in `island_shape.py`) eliminating the 1-px outer fringe, dedicated top `Shape` for `lightLine`, `WallpaperChanging` veil active only for transparent `"glass"`, `WS_EX_LAYERED` + `SetLayeredWindowAttributes` click-through, and `#0e0e0e` `black` body tint.
Stage 42h done (checked live, 2054 tests): moved island body, glass gloss sheen, and wallpaper veil fills into a single QML `Canvas` (`id: bodyCanvas`) in `friday/ui/island.qml` (`tests/test_ui_island_glass.py`), fixing triangulation seams under high transparency / `WallpaperChanging` veil + music `contour` while keeping 165 fps; `noise` and `rim`/`lightLine` remain separate `Shape` layers on top.
Stage 43 done (checked live, 2194 tests): song lyrics on the island, setting "Текст песни" (off by default). Details in PROGRESS.md. try-a was fast-forward merged intomain(ed9a7e9) with the user's consent; the localtry-a is deleted.

Stage 44 in progress on branch `stage-44` (island panel that opens by hover / hotkey): 44a-1 done (settings, checked live), 44a-2 and 44a-2b done (panel size and animation, Mica backdrop lag fix; checked live). 44a-3 done (hover; checked live). 44a-4a done (hotkey toggles the panel, fixed to Ctrl+`; checked live; 4b click outside done and checked live; 4c settings warning is optional now). Known issue, not fixed: a hotkey that fails to register is not reported in the console (only successful ones are); Second known issue (music edge cut off under the open panel) is fixed in 44a-5 (checked live). 44b done (checked live): the open panel catches clicks (click-through everywhere else); a click in it only logs `island: click in panel` for now. 44c (player, layout A: eyes on top, cover left, text and progress right) in progress: 44c-1 done (checked live, with a fix: the window ignores `TrackChanged`, events are logged by type only); 44c-2 and 44c-3 done and checked live (cover, title, artist, progress). 44d (lyrics in the panel) cancelled by the user. 44e-1 done and checked live (player buttons). 44e-2 done and checked live (the buttons work). Fix 1 of 3 (the panel keeps the last track, also across launches) done and checked live; fix 2 (cover and title change together, plus 2b / 2c for fast switching and slow covers) done and checked live; fix 3 (soft press, morphing play / pause icon) done and checked live; the answer-text cut-off bug is fixed; 44e-3 seek probe written (`python -m friday.ym_seek_probe`), waiting for the user to run it; 44e-4 only if it works. Three problems to fix later are listed in PROGRESS.md ("TO FIX LATER": keep the last track instead of an empty panel, cover and title change together, smooth button animation); also still ahead: seeking (44e-3 probe, 44e-4). The plan and the decisions are in PROGRESS.md "Stage 44". Do not merge into main without the user's consent.


Stage 45 done (merged into `main`, `pytest`: 2552 passed in 7.27 s; checked live): keyboard layout (`RU`/`EN`/etc., 1.5 s) and Caps Lock (`CAPS ВКЛ`/`CAPS ВЫКЛ`, 1.4 s) transient flash indicators on the island (`friday/island_indicator.py`, `friday/input_state.py`), Windows 11 toast notifications (`friday/island_notif.py`, `friday/notif_icon.py`, `friday/app_opener.py`, `friday/notif_publisher.py`) with selectable `card` (76 px) and `compact` (58 px) variants, queue with smooth vertical slide swap, 2 s busy cooldown after speech/listening/panel, hover-to-pause, click-to-open/focus source app, and Settings toggles (`island_notifications`, conditional `island_notif_style`, `island_language`, `island_caps`; all toggles default `off`, style defaults `card`) persisted in `data/settings.json` and wired live without restart.

Stage 44 done (merged into `main`, 2500 tests pass; checked live): the expandable island panel. Opens by hover and / or a hotkey (settings `island_expand`, `island_hotkey`), 460 x 220 px, click-through everywhere except the open panel, a player inside: cover, title, artist, progress bar with times, buttons previous / play-pause / next (`friday/player_control.py`), the last track is remembered between launches (`friday/track_memory.py`), and a click on the progress bar seeks through the Windows media session (`friday/island_seek.py`, `MusicController.seek`; the bar thickens on hover). Lyrics stay off in the open panel (44d cancelled). Details and open points are in PROGRESS.md. `pytest` on `stage-44`: 2497 passed before 44e-4d.

Stage 46 done (merged into `main` from `try-b`, checked live with green `pytest`; `try-a` discarded): centered frosted glass settings overlay (`656 x 464 px` max) with `#settings-backdrop`, 4 sidebar category tabs (`Внешний вид`, `Остров`, `Музыка и текст`, `Уведомления`), frosted `.setting-card` sections, pill toggle switches, custom progress-filled sliders with `%` badges, segmented controls, and theme swatches (`friday/ui/index.html`, `friday/ui/styles.css`, `friday/ui/app.js`, `friday/ui/themes/`).

Stage 46c (merged into `main` by fast-forward at the user's request, af8259e; branch deleted): the window / mouse jerk was caused by notification polling decoding every toast on each poll; fixed with a parsed cache (checked live). `FRIDAY_OFF` debug switches stay for now. Page-not-ready at start: safety net added (ready only when `window.fridayUi` exists, retries, one reload, error log); the cause was not found because it did not repeat in 5 live starts. See PROGRESS.md "Stage 46c".

Stage 19b done (merged into `main` by fast-forward from `stage-19b` at the user's request, checked live; minor stutter remains only at the very start): music orb click/Enter/Space playback toggle (`friday/ui/app.js`, `WindowApi.toggle_music`), `WindowFocus` first-hover fix (`friday/win_focus.py`), pure-GPU frosted track tooltip `#music-tooltip` without equalizer (`setOrbTrack`, `positionOrbTooltip`), zero-gray two-layer cover cross-fade (`#music-cover` + `#music-cover-next`), vinyl cover spin at 15 s/rev with pause-angle preservation (`CoverPublisher` hold gaps, `setMusicPlaying`), GPU-only classic circles & neutral glass orb hover/press curves, circles script load guard (`friday/ui/index.html`, `friday/ui/circles/core.js`, `friday/window.py`), startup monitor centering (`friday/win_center.py`), and 120 fps CSS tint live preview on transparency slider (`body::before` + `--tint-rgb`, `friday/backdrop_logic.py`). See PROGRESS.md "Stage 19b".

Stage 19c on branch `stage-19c` (merged into `main` by fast-forward at the user's request, a9adee3; the first-appearance, first-hover and first-click stalls are fixed and checked live in 19c-12): the cover is shrunk to at most 256 px on the Python side before it goes to the page (`MAX_COVER_SIDE` in `friday/cover_data.py`, `tests/test_cover_downscale.py`), to find out whether decoding the full system thumbnail caused the small stutter at the very start. The user's real complaint: the first show of the track tooltip and the first click stutter (circle appearance and circle hover are fine). 19c-4 primes the tooltip (invisible draw); the click is untouched. `FRIDAY_PERF=1` in `.env` logs page timings as `perf:` lines (19c-3); ask the user to hover, click once and paste them, then fix the click from the numbers (see PROGRESS.md, Stage 19c).

Stage 19e done on branch `stage-19e` (merged into `main` by fast-forward at the user's request, branch deleted; checked live, 2710 tests): the music circle code lives in `friday/ui/music_orb.js` (`window.fridayOrb`), `app.js` only forwards `setCover` / `setOrbTrack` / `setMusicPlaying` to it (19e-0). A long title or artist in the tooltip slides to its end and back (`friday/ui/tip_marquee.js`, 19e-1). The tooltip and the circle take their colour from the cover (`friday/cover_color.py`, glass tint, coloured border, ring and glow, 19e-2). A tooltip arrow was tried (19e-3..19e-6) and removed (19e-7): a seam at its base could not be hidden without an extra mask layer, so there is no arrow now; do not suggest it again. Postponed by the user: the last letter of a long artist line is cut at the start phase of the running line. `app.js` is still 1057 lines. The `FRIDAY_PERF` / `FRIDAY_OFF` debug switches were removed afterwards (branch `cleanup-debug`, merged by fast-forward, checked live, 2691 tests): the page probe and the app-part switches no longer exist. After that (stage 20, merged, 2694 tests): the classic circles morph their shape in place again like before 19b-1 (watch the first-hover stutter on the music circle), and the "assistant is ready" log line is written once. Left on the list: further split of `app.js` (optional, 1060 lines; a first try was dropped by the user, see PROGRESS.md "Stage 20"). See also PROGRESS.md "19e".

Stage 47 done (merged into `main` by fast-forward at the user's request, checked live, `pytest`: 2741 passed in 7.70 s; branches `stage-47-merge` and `stage-47` deleted): transient volume slider indicator on the collapsed island (`friday/island_volume.py`, `friday/ui/island.qml`, `friday/island_quick.py`, `friday/island_model.py`), Core Audio master volume reader/controller via pure `ctypes` COM (`friday/volume_control.py`, `friday/volume_publisher.py`), `pynput` `VK_VOLUME_UP/DOWN/MUTE` hook to suppress Windows 11 system OSD (`friday/volume_keys.py`), 2.0 s busy cooldown after speech/listening/answer/open panel before showing deferred volume changes, state-colour slider fill with muted slate fade, and Settings -> Уведомления toggles (`island_volume` default `off`, `island_volume_osd` default `on`). Review fixes 47-4 on branch `stage-47-merge` (the publisher sleeps while the indicator is off, the key hook leaves the keys to Windows while the volume cannot be read; 2724 tests in the sandbox, check live). See PROGRESS.md "Stage 47".

Stage 47-5..47-7 done on branch `stage-47-merge` (`stage-47` + `main`, checked live, `pytest`: 2741 passed in 7.70 s): language and Caps Lock indicators queue behind busy states (47-5a) and never overlap with volume or notifications (47-5b, `tests/test_island_overlap.py`); volume bar redesigned as a clean `146 x 6 px` pill with bare numeric label, no speaker icon or thumb knob, and squinting `#94a3b8` eyes when muted (47-6); music edge, eye groove dance, and lyrics smoothly hide while system audio is at `0%` or muted (`SystemAudioSilentChanged`, `should_watch_silence`, fail-open on read failure, 47-7, `tests/test_volume_silence.py`). Merged into `main` by fast-forward at the user's request; branches deleted.

Stage 48 done (merged into `main` at `31e901d` with user consent; `pytest`: 2770 passed on Windows / 2768 passed, 1 skipped without PySide6 on Linux): Open-Meteo weather & daily summary (`friday/weather_client.py`, `weather_request.py`, `weather_format.py`, `weather_cities.py`, `weather_handler.py`) wired into `command_chain.py` (`"weather"` after `"screen"`) and `voice.py` with `spoken=True`, plus the 5th **«Ассистент»** tab in Settings (up to 3 comma-separated cities saved in `data/settings.json` as `weather_cities`, with Save button, `Enter` submit, and >3 warning without saving). Also added `friday/tts_numbers.py` inside `SileroVoice.synthesize` so Silero `v5_ru` speaks numbers, `+`/`-`, `м/с`, `%`, dates, and times in Russian words while chat/island keep compact digits and `locate_chunk` sync. Separate detailed weather window was declined by the user (`"отдельное окно не делаем"`). See PROGRESS.md "Stage 48".

Stage 48b done (merged into `main` at `8e99824` with user consent after live check; `pytest`: 3351 passed on Windows / 3349 passed, 1 skipped without PySide6 on Linux): hardened weather intent parsing (`friday/weather_request.py`, `weather_request_rules.py`) with query-frame requirements and categorized veto contexts so unrelated phrases reach the LLM; added horizons (`today`, `tomorrow`, `day_after`, `in_days` up to 7 with honest >7 day limit message, `weekend`, `week`), noise/non-city filtering, and 2.5-min follow-up context (`"а в Уфе?"`, `"а завтра?"`, `"а там?"`) in `friday/weather_handler.py`; replaced naive city inflection/stemming with `pymorphy3` + `pymorphy3-dicts-ru` (`friday/weather_morph.py`, `weather_morph_data.py`), added `friday/weather_probe.py` + `tests/fixtures/open_meteo_geocoding.json`, moved custom city aliases to `data/settings.json` (`weather_aliases`), and removed personal city data from active code/tests/docs; upgraded `friday/weather_client.py` + `weather_types.py` with parallel `fetch_many` (8 s deadline), 10-min forecast cache, disk geo cache (`data/weather_geo_cache.json`), 1 retry on network/5xx/429, `RateLimitError`/`NetworkWeatherError`, `None`-safe parsing, half-away rounding without `-0`, and neutral unknown-WMO fallback; updated `friday/weather_format.py` to omit equal `feels_like` and keep wind/precipitation in multi-city replies.

Stage 48c done on branch `stage-48c` (`pytest`: 3583 passed, 1 skipped without PySide6 on Linux; awaiting live check and merge consent): upgraded Russian Silero speech normalization (`friday/tts_units_data.py`, `tts_numbers_ru.py`, `tts_numbers_patterns.py`, `tts_units_format.py`, `tts_numbers.py`, `translit.py`, `tts_silero.py`) using `num2words` (added to `requirements.txt`) + `pymorphy3` after benchmarking `ru-normalizr` (which mis-parsed `09:05` after `и`, dropped `(800)` in phones, skipped 40-digit numbers, and left `+=%°/` raw). Fixes `tts_silero.py` pipeline order via `safe_normalize_for_speech` (numbers/units/dates/symbols -> Latin transliteration -> cleanup, with exception fallback logging warning only without raw text) while keeping chat/island display text and `locate_chunk` reveal unchanged. Handles ordinals/years/ranges (`в 1990 году`, `2024-2025`), spaced thousands (`1 500`, `1 000 000`) & overlong numbers, noun/preposition agreement (`21 минута`, `до 20 июня`, `с 5 по 7 января`), numeric dates, IPs/versions (`Python 3.12`), phones, times (`14:00` -> `четырнадцать ноль-ноль`, `09:05` -> `девять часов пять минут`), models/acronyms (`RTX 5050`), music titles (`Blink-182`, `50 Cent`, `21 Savage`, `7 Seconds`), Roman numerals, fractions, math, currencies, units, and raw symbols (`+ = % № ° $ € / – — …`). Updated `friday/persona.py` to keep digits concise on screen rather than asking the LLM to spell numbers out. Also handles short dates (`12.12.26`), 2-digit year ranges (`24-25 годах`), and scale/count abbreviations (`тыс.`, `млн`, `млрд`, `трлн`, `шт.`, `сек.`, `мин.`, `коп.`, plus `500 млн ₽`). Covered by 224 reference cases (`tests/datasets/tts_numbers_table.py`), property/fuzz invariants (`tests/test_tts_numbers_properties.py`), and `SileroVoice`/`locate_chunk` tests (`tests/test_tts_silero.py`). Stage 48c merged into `main` (`4f6666c`).

Stage «мозг» done (`pytest`: 3635 passed on Windows; merged into `main` by fast-forward with user consent, branch `stage-brain` deleted):
- `stage-brain-1`: dynamic `COMMAND_ORDER` capabilities + fresh date/time/saved cities in `persona.py`, 8-exchange / 6000-char `ConversationHistory` (`chat.py`, `voice.py`).
- `stage-brain-2`: `MAX_TOKENS=450`, `finish_reason` truncation trimming, quota header logging, `openrouter/free` fallback, distinct `rate_limit`/`network`/`config` failure phrases, updated Groq model in `probe.py`.
- `stage-brain-3`: SSE sentence streaming (`llm_stream.py`, `tts_stream.py`) into Silero TTS with progressive chat & island reveal sync (`AssistantReplyChunk`, `update_reveal_text`, UTF-8 SSE byte decode, inline SSE error classification).
- `stage-brain-4`: hybrid tool-calling (`llm_tools.py`, `weather_tool.py`) wiring `get_weather` to the shared cached `WeatherClient` for conversational weather queries (with automatic HTTP 400/422 fallback without tools), while direct local commands stay instant without LLM.


Stage «мозг» — tool expansion & stress testing done (`pytest`: 3648 passed on Windows, `stress_live`: 8/8 passed; merged into `main` by fast-forward with user consent, branch `stage-brain-tools` deleted):
- `stage-brain-tools-1` (`6681bbc`): added conversational memory (`friday/memory_tool.py`: `remember_fact`, `forget_fact` backed by `MemoryStore` with generic-wipe protection and history clear on deletion) and music (`friday/music_tool.py`: `control_music` and `play_music` across track/artist/wave/mood/card backed by existing search/launchers/SMTC), expanded `friday/screen_request.py` conversational screen triggers (`глянь на экран`, `прочитай ошибку на экране`, etc. without breaking article queries), added explicit memory-tool discipline in `friday/persona.py`, and shared single handler/tool instances in `friday/voice.py`.
- `stage-brain-tools-2` (`f558ce8`): added deterministic full-system stress suite (`tests/test_stress_system.py`: 100-turn Brain/Tools/SSE/UI/Island/TTS gauntlet with injected 429/timeout/400/mid-stream-break failures and multi-tool batches, TTS number/stream adversarial stress, 2000-frame `IslandModel`+`IslandBridge` storm, and 8-thread `WeatherClient` stress) plus isolated live CLI stress runner (`python -m friday.stress_live`, `tests/test_stress_live.py`).
- `stage-brain-tools-3` (`1389960`): refined `memory_tool.py` / `persona.py` so the LLM always speaks a brief confirmation after tool calls (instead of skipping to "Чем могу быть полезна?") and updated `command_chain.py` / `music_tool.py` / `persona.py` so it knows `play_music` can launch Yandex Music when closed.

Stage 49 done (Windows voice commands, `49a`-`49i`, `pytest`: 3827 passed on Windows; merged into `main` by fast-forward with user consent, branch `fix-stage-49` deleted):
- `friday/windows_commands.py`, `windows_actions.py`, `windows_handler.py`, `windows_tool.py`: local voice control + `windows_control` LLM tool for master volume (up/down/relative step/set 0-100%/max/half/min/mute/unmute via `Win32VolumeController`), minimize all windows (`Win+D`), lock workstation (`LockWorkStation()`), and Windows Settings (`ms-settings:`), wired into `COMMAND_ORDER` between `"artist"` and `"music"` and registered in `friday/voice.py` and `friday/stress_live.py`.
- `fix-stage-49` (`49d`-`49i`) adds `stress_live` `"windows"` handler registration; parser hardening + Whisper 1st-person slips (`выключу звук`, `заблокирую компьютер`, `подними/опусти громкость на N`, `сделай чуть потише`, `громкость на максимум/минимум`); silent island volume UX (`island=False` on `CommandReply`/`MessageAdded` + `on_volume_changed` -> `VolumeIndicatorTriggered` so volume commands show only the slider without island text); `windows_control` LLM tool + `persona.py` tool-use prompt; and Russian TTS fixes (`translit.py` dictionary + consonant-`y` + acronym doubles, `tts_numbers.py` markdown `*` before math fix + symbol cleanup).

Stage 51 done (merged into `main` by fast-forward at the user's request, `a5c4464`, checked live; voice launcher for apps, websites & custom scenes, `51a`-`51f`; `pytest`: 3863 passed, 1 skipped without PySide6 on Linux; branch `stage-51` deleted):
- Built-in catalog (`yandex_browser`, `telegram`/Unigram, `steam`, `youtube`, `github`, `explorer`, `calculator`, `notepad`) and 3 starter scenes (`game_mode`, `work_mode`, `chill_mode`) in `friday/launcher_defaults.py` + `friday/launcher_catalog.py` + `friday/launcher_actions.py`.
- Fast local whitelist command parser (`friday/launcher_commands.py`, `friday/launcher_handler.py` in `COMMAND_ORDER`) plus `open_app_or_scene` LLM tool (`friday/launcher_tool.py`, including Mistral text-JSON tool call parsing in `friday/llm_stream.py` and alias-aware `kind='list'`).
- Settings -> **«Ассистент»** custom targets & scenes editor (`friday/ui/launcher_settings.js`, `index.html`, `styles.css`, `app.js`) with in-place Edit (`✎`)/Cancel, hover tooltips, bare-domain URL `https://` normalization, `browse_launcher_exe` native file picker (`friday/window.py`), live `LauncherConfigChanged` catalog reload without restart (`friday/settings_service.py`, `friday/voice.py`), verb-less exact custom scene triggers (`"за работу"`), `"вруби/прогу"` + multi-word `-у/-ю` accusative endings, pause-only scene reply fix, and live per-turn custom launcher hints in `friday/persona.py`.

Stage 51f: `launcher_catalog.py` and `launcher_actions.py` were split to stay under 300 lines: validation and parsing moved to `friday/launcher_parse.py`, Windows discovery (registry, Store AUMID, executables) to `friday/launcher_lookup.py`; old names are re-exported.

Stage 51g done (merged into `main` at `43e308f`, checked live, `pytest`: 3887 passed on Windows): fixed TTS cases after math words (`_NON_NOUN_AFTER`), from-to spans and bare years (`friday/tts_numbers_spans.py`), spelled Cyrillic acronyms and `Спутник-1` hyphenated names (`friday/tts_acronyms_ru.py`), local slang `вруби/выруби музыку` (`friday/music_commands.py`), and `get_weather`/`play_music` prompt/tool boundaries.

Stage 51h done (checked live, merged into `main`, `pytest`: 3899 passed on Windows): inflects both `-N` and spoken `минус/плюс N` after oblique prepositions & `ниже/выше` (`от -5 до -15 градусов`, `ниже минус 15 градусов`, `До -15 °C`), uses genitive on contextual event dates (`запущенный четвёртого октября`, `сгорел в атмосфере четвёртого января`), keeps `Спутника-1` invariant before nouns/verbs, and adds `SpaceX`/`Boeing` to `friday/translit.py`.

Stage 53 done (checked live, merged into `main`, `pytest`: 3940 passed on Windows): desktop launch without VS Code — headless `pythonw.exe` runtime & rotating logging (`friday/app_runtime.py`), Win32 single-instance mutex + bring-to-front signal (`friday/single_instance.py`), `cwd`-safe launcher (`friday/launch.py`), tray loading status (`friday/tray.py`), `.ico` + Desktop/Start Menu `.lnk` installer (`friday/desktop_shortcut.py`), Windows `HKCU\...\Run` autostart (`friday/autostart.py`), and Settings -> «Ассистент» controls (`friday/ui/system_settings.js`, `friday/window_api.py`).

## Planned next (ask the user for preferences/edits before starting each)

- **Stage 50**: Smart island behaviour in fullscreen games and videos (suppress hover/overlays when a fullscreen app is active; previously skipped by user before Stage 51).
- **Stage 52**: Recent notifications feed ("what arrived while I was away?", stored in memory / island panel).

## Decisions made
- Name: Friday 2.0, folder `Friday2`, public GitHub repo, MIT license.
- Interface: desktop window (PyWebView). Brain: cloud LLM, with a chain of
  free providers and fallback (no single provider, no VPN if possible).
- Ears: local faster-whisper large-v3-turbo on the GPU (RTX 5050, 8 GB).
  Cloudflare Whisper is a possible fallback, not needed so far.
- Activation: push-to-talk on mouse side button X2 (swallowed so the browser
  ignores it); wake word "Пятница" later.
- Free speech, not only short commands: the user wants to talk freely.
- Features to port from the old assistant: Yandex Music control, screen
  vision (describe a selected area), long-term memory.
- Not wanted: voice cloning (XTTS).
- Dependencies: requirements.txt is light (CI); requirements-local.txt has
  faster-whisper, sounddevice and CUDA packages for the user's machine.
- Dialogue memory: last 5 exchanges. First version: a new phrase is ignored while
  the assistant is answering (no interruption, no queue).
- Window v1: only the dialogue transcript and a state indicator (idle / listening /
  thinking / speaking, plus loading and error), dark theme. No buttons, text input
  or settings yet.
- Yandex Music is controlled through its own Windows media session (SMTC, winsdk),
  never through global media keys: those also hit browsers and other players.
  Local commands skip the LLM and are not stored in dialogue memory. Success
  confirmations of pause / play / next / previous are not spoken (window only);
  errors and "what's playing" are spoken.
- Yandex Music by name: search needs `YM_TOKEN` in `.env` (variant A). The core (stage 6
  commands) works without a token. Without a token Friday says a token is needed.
  A track is started through the link plus UI Automation invoke() on the track panel's
  button (found by structure, never by name or size alone), and success is confirmed via
  SMTC before Friday says "Включаю".
- Track choice: first search result that is available; versions like Instrumental / Karaoke /
  Acapella are skipped unless the phrase itself asks for them. If only such versions exist, the
  first available one is used.
- Voice feedback: commands with a search are spoken ("Включаю <artist>, <title>") once Music
  confirms playback, so a wrong match is heard at once.
- Play by name: only phrases with a play verb plus песня / трек / композиция (variant A,
  chosen by Claude on the user's "делай как лучше"); "включи свет" and similar are not hijacked.
- Play an artist: stage 7e, chosen by Claude on the user's "выбери сам"; a marker word is
  required (исполнитель / артист / певец / группа), bare "включи Киркорова" is not a command.
- Stage 8 (long-term memory) chosen by Claude on the user's "выбери сам": testable without
  extra providers, unlike the wake word (Whisper mishears the name) and screen vision.
- Long-term memory: facts only on an explicit phrase ("запомни ..."), stored in
  data/memory/facts.json (git-ignored), memory commands are local (no LLM, not stored in
  dialogue memory), all facts go to the system prompt (8d).
  ”забудь" that really removed facts also clears the dialogue history (8e, chosen by Claude on the user’s "как хочешь")
- My Wave: "включи мою волну" starts the wave through the wave player block (found by structure,
  pressed only if the middle button is named "Воспроизведение", confirmed via SMTC). If the wave
  page is not open, Friday says so; opening it via the menu is a later stage (variant A, chosen
  by Claude on the user's "выбери сам"). Only the plain command; "by mood" and similar are not
  hijacked. NOT_CONFIRMED has its own spoken answer, ERROR a generic one (chosen by Claude on
  the user's "делай как лучше").
- Screen description by voice
- Wake word "Пятница": energy segmenter cuts the microphone stream into phrases, local Whisper
  recognizes each, the phrase must START with the name (fuzzy match). Name + command in one phrase
  is sent at once; the name alone waits up to 6 s for the next phrase. The listener is deaf while the
  assistant answers or X2 is held, and 1 s after. Phrase texts are not logged unless WAKE_DEBUG=1.
  X2 push-to-talk stays. Not hijacking: phrases without the name are dropped.
- TTS: Edge TTS (Svetlana) first, one try; if it fails, that chunk goes to the local Windows voice
  "Microsoft Irina Desktop" (PowerShell System.Speech, text in a base64 env variable). Edge failures
  are on the service side (not parallelism, rate, punctuation or library version).
- My Wave with closed Music (13e): the wave link is opened only when no Music process exists (it does
  not switch the page of a running app). A failed cold start keeps the generic NO_PLAYER answer; a
  separate "Music did not start" status is postponed until it happens live (chosen by Claude on the
  user's "решай сам").
- TTS engine (13f): Silero v5_ru (local, CPU, voice kseniya, chosen by the user after listening)
  is the main voice; Edge stays as an option via TTS_ENGINE=edge (with the Windows fallback voice
  as before). No Edge-first/Silero-fallback chain (chosen by Claude on the user's "решай сам").
  Probe: model loads in ~9 s, synthesis 55-106 ms per ~5 s of audio. The model is never committed
  to the repo; the licence note goes to README.
- 13f, last open point: the startup window (a phrase before Silero has loaded) was checked by a test, not
  live; the voice waits for the model, nothing is lost (chosen by Claude on the user's "выбери сам").
- 13g: Silero does not read Latin letters, so text is converted to Cyrillic right before synthesis
  (small dictionary + letter-by-letter fallback); one voice, no English model (variant A, chosen by
  the user: "сделаем так, а дальше посмотрим"). Screen-description answers are left long on purpose:
  the user is fine with the speed, shorten only if it starts to bother.
- Window design (15a): taken from the user's old project (look only, no old code); the page API
  window.fridayUi.setState / addMessage must stay the same. Sidebar sections and the text input are
  postponed until there are features behind them (chosen by the user).
- Circles and sound (15b): only the user's voice for now (variant A, chosen by the user); loudness goes
  to the window only in the LISTENING state; her own voice moving the circles is a later step (variant B).
- Text input (16): typed text is handed to TurnRunner.submit like a phrase after the wake word, so all
  voice commands work from the keyboard. While she is busy or still loading the text is refused and
  stays in the field (the field flashes red). Maximum 500 characters; the text is never logged. The look
  of the field is temporary until the window design is decided (the user explored a black glass design
  in Figma and went back; nothing from it is in the code).
- Window frame (17): no system frame; only minimize and close (the user does not want maximize).
  Resizing works only from the right edge, the bottom edge and the corner (variant A, chosen by the user);
  left and top edges are not supported. The page can call only the methods listed in WindowApi.
- Window layout (18): the chat column is on the left, the input is a floating glass "island" under it with a
  round music circle beside it; no title in the island, no dots, no hint, no microphone button (the user's
  decisions). The circles are not blurred for now (blur caused banding); their final look is still to be
  decided (the user: "maybe replace them with something else"). A black Windows-like theme is a possible
  later step.
- Input island (18b): no state hint in the placeholder and no state glow, only the nudge on refusal (the user's decision). Compact by default and opens on hover or focus; stays open while there is text. The island animates its height, the text area does not. Shift+Enter jitter on fast typing is postponed by the user.
- Input island (18c): closed 220 px, open 400 px, slow opening, raised; the user is happy (take 7 in styles.css).
- Music circle (19a): cover first, control later as 19b (chosen by the user). On pause the circle stays; it is hidden only when there is no cover or Music is closed. Animations are postponed by the user.
- Circles looks (20a): four looks, chosen through .env for now (variant A, chosen by the user), a choice inside the app settings later. The user liked the blobs, the equalizer and the dots from the preview page and wants to tune each one separately. The window jitter at start is postponed by the user (smooth appearance later).
- Themes (21): three themes, chosen through .env for now, in-app settings later (the user's wish, like the circles). Only colours change, not shapes or fonts (the user's decision). The grey theme has no blue anywhere. State colours are per theme: calm for windows, brighter for black; the user left them as they are for now.
- Settings screen (22a): opens from a gear in the header, a panel slides in on the right (variant A, chosen by the user). A choice applies at once, no save button, and is saved in data/settings.json (git-ignored); a saved choice wins over THEME / CIRCLES in .env, which stay as the starting values. The page only asks; Python checks the value and writes the file. First version holds only the theme and the circles look.
- Windows 11 theme (23): shapes as in the other themes; colours and accent follow the wallpaper like in Windows (the user's wish); blur and transparency are real, not drawn in CSS. Mica / Acrylic were rejected because they go flat when the window is inactive; the old acrylic with a "kick" is used instead. Tint 60 %, set by the user (variant C): a slider in the settings later.
- Accent (23d): index 1 of AccentPalette is the accent, index 0 the light shade. It paints only the user's bubble, the idle circles and the chosen option in the settings; everything else stays neutral (variant chosen by Claude, the user accepted it after seeing it). It applies only in the win11 theme. Colours fade smoothly (1.2 s); polling 0.5 s.
- Wallpaper change (23e): the blur snap of Windows cannot be removed, so it is hidden under a veil that fades in on the wallpaper file change and out after the new accent arrives (the user's idea, chosen by the user over redrawing the blur in CSS). Opacity 0.99 (checked live). A short dark pause on every wallpaper change is accepted by the user.
- Transparency (24e): one slider, 0-100 %, each theme keeps its own value (user's wish); defaults 0 % except win11 40 % (= the old 60 % tint). The slider changes only the density of the theme's own tint colour under the transparent page, so at 100 % only the blurred wallpaper is left (the user's wish after seeing the grey glass in the colour themes). Win11 is unchanged. A fully transparent window without blur is not needed, and the bright white spot of the blobs look is dropped (both by the user). The slider previews at once and saves on release.
- Wallpaper veil (24f): works in every theme (the user's wish), its colour follows the theme tint.
- Tray (25a): X hides the window to the tray, exit only through the tray menu (variant A, chosen by the user). Closing is cancelled by the window's closing event; if the window cannot be hidden, closing is allowed so the user is never trapped. pystray and pillow live in requirements-local.txt only (CI stays light). The tray icon is a drawn blue circle for now. The minimize button is unchanged until the island is designed (25b).
- Island (25b): built and checked on its own first, wired in later (the user's decision after a long failed attempt in an earlier chat). tkinter was tried first and dropped (no smooth edges, no glow); the island is now Qt (PySide6) in a separate process, chosen by the user after comparing Qt with an HTML window (the user: "I want the best, many ideas later"). The main window stays on PyWebView. Always visible for now (variant A, chosen by the user).
- Island look and text (25b-5/6, user): no glow, minimal, like the window; colours follow the window theme (all four themes); the answer text is shown (up to two lines) and disappears 1.5 s after she stops speaking; the minimize button stays as it is; "always visible" for now; the text mode and the attachment style go to the settings later; the dot will be replaced later.
- Island wave (25b-7, user): the bottom edge of the island is wavy and always moves (also in idle); the
  idea comes from the Island app (closed source, only ideas, no code or art copied). First without
  sound; the microphone loudness channel ("level") is a separate later stage. The characters in
  place of the dot (eyes etc.) and event cards were offered and are postponed.
- Text reveal (26c, user): replies without speech and chunks not found in the text are shown whole /
  ignored; the hide timer (1.5 s after SPEAKING ends) stays as it is.
- Island on Qt Quick (28, user): moved from QWidget paintEvent to Qt Quick (QML Shape, D3D11, frame-synced) after a probe showed
  working transparency and frames matching the monitor rate; logic stays in Python and is tested, QML only draws.
- Island icon (29, user): a choice of looks like the circles; eyes and equalizer first, a third look of the
  user's own comes later (he will describe it). The dot stays the default.
- Island icon blobs (30, Claude on the user's "решай сам"): soft circles with a radial gradient, not a real
  blur (a blur effect could bring the jitter of stage 28 back); one colour like the other looks, a
  two-colour variant is possible later. The user checked it live and is happy.
- My Wave by mood (14): a separate handler "wave_mood" before "wave" in the chain (variant A, chosen by
  Claude on the user's "делай как лучше"); a phrase without a mood returns None and goes on to the
  plain wave handler. Chain by state: other mood selected -> reset, open the panel, press the mood,
  check the button state and playback, close the panel. The same mood while playing -> "already
  playing"; the same mood on pause -> reset and choose again.
- Island accent (31): only the icon in idle and loading takes the Windows accent, other states keep their colours, like in the window (variant A, chosen by the user); loading was added by Claude so the start does not jump. Only the win11 theme.
- Wave cards (32): always start the best matching card, no questions (user). Tie: shorter title,
  then the card listed first.
- Wave cards overlap with the plain wave (variant A, chosen by the user): try the card first; if
  nothing was pressed and the phrase is a plain wave request, start the plain wave. Accepted cost:
  a missing card in "включи мою волну <name>" silently starts the plain wave.
- 32d (search fallback) postponed by the user; the voice command (32e) was built first.
- Window appearance (33, user): variant "A3": the whole window dissolves in at start and from the tray
  and dissolves out on X. The early taskbar icon stays (variant A).
- Minimize (34, user): the native Windows animation was rejected (opaque window while animating);
  own animation chosen (variant B), 40 px and 0.35 s. The empty thumbnail is left for later.
- Island music edge (36, user): keep all 4 equalizer looks (`smooth`, `contour`, `bars`, `pulse`) plus default `wave` ("Выкл") in the settings panel ("Музыка на острове"), no `.env` variable; capture only the Yandex Music process tree (`proctap`, root PID) and stop capture when `wave` ("Выкл") is active; yield back to the calm state wave on pause/silence, in `LISTENING` / `THINKING` / `SPEAKING` / `ERROR`, and while answer text is shown on the island.
- Scrolling (37, user): the chat and the settings panel have no visible scrollbar and fade softly at the edges; the new message scrolls the chat in 400 ms (own animation, so the speed can be set); the settings panel is at most 333 px high. All of these are single numbers in styles.css / app.js. the chat is narrower (--chat-width) and centered on the input field through --column-width
- Black tint (user): #0E0E0E on purpose, a fully black tint would hide the transparency.
- Island cursor-following eyes (38, user): active only in `idle` while collapsed (expanded answer text will get its own animation later); tracks across the whole single monitor, moves the eye shapes themselves with subtle perspective and narrower gap (chosen by Claude on the user's "смотри сам"), and gently returns to centre after 5 s without cursor movement.
- Island music-reactive eyes (39, user): active only in `idle` while collapsed, combine cleanly with Stage 38 cursor gaze, and calm down smoothly in ~0.5 s on pause; `eye_music` ("Глаза под музыку": Выкл / Грув / Кивок / Качание / Пританцовка, default `off`) turns on `YandexAudioWatcher` for `eyes` even when `island_edge` is `wave`; when `eye_music` != `off`, a conditional `eye_bass` setting ("Эффект баса": Выкл / Пульс / Подмиг / Пружинка / Вайб, default `off`) appears in Settings and layers cleanly on top of any of the four dance styles.
- Island music sensitivity sliders (40, user): two separate sliders (`eye_sensitivity` "Чувствительность танца" and `edge_sensitivity` "Чувствительность кромки") scaling motion amplitude across 0-100 % (0 % = 0x freeze, 50 % = 1.0x default, 100 % = 2.0x with a 0.25 minimum eye height clamp and safe bottom padding in `island_quick.py`); each slider is shown only when its feature is active (`eye_music` != off / `island_edge` != wave), previews live on drag via 1-in-flight queue, and saves to `data/settings.json` on release.
- Expressive island eyes (41): data-driven declarative emotion catalog (`eye_catalog.py` + `eye_presets_*.py` with `register_emotion`) + pure polygon geometry (`eye_geometry.py`) + smooth cross-fading choreography engine (`eye_emotions.py`, `eye_blink.py`, `eye_compose.py`, `eye_sleep.py` with `try-a` sleep cycle ported in), keeping `dot` / `equalizer` / `blobs` untouched and layering cleanly with Stage 38 cursor gaze and Stage 39/40 music groove.
- Island transparency (42, user): variant A, done as an A/B comparison across chats (`try-a` first, `try-b` later from a clean `main` with the same requirements: an own slider per theme like the window one, live preview on drag, save on release, several looks to compare). Looks: "tint" (alpha of the body colour, no blur), "matte" (semi-transparent body with a soft light edge and light noise, no real blur), "glass" (real Windows blur clipped to the wavy notch shape; risky, a standalone probe first, wired in only if it works). Every theme starts at 0 % so the island looks as before until the slider is touched (Claude's choice, accepted by the user). Alpha words (42c, forced by the see-through body): a word fades in by the alpha of the text colour. 
42d (user): the matte edge has three switchable variants (gradient, rim, both) and the noise will be a separate switchable option; until 42f the look is chosen by env variables. 42f (user): one section with conditional rows (variant A); env variables stay as starting values, a saved choice wins. The user accepts the thicker line in "Кайма" / "Оба" for now.
- Stage 42 merge (`merge-ab`, user): three views under "Вид острова" (Прозрачный / Матовый / Стекло); "Стекло" adds conditional "Режим стекла" (Акрил / Мика / Глянец); `black` island body uses `#0e0e0e` (matching main window tint); `WallpaperChanging` veil runs only when `"glass"` blur is visible (`transparency > 0`); composition clip is inset by 0.8 px to prevent edge fringing.
- Island body/gloss/veil rendering (42h): moved from stacked `Shape.GeometryRenderer` layers to a single QML `Canvas` (`bodyCanvas`) in `friday/ui/island.qml` to eliminate triangulation seams under transparency/veil + music `contour` while keeping 165 fps; `noise` and `lightLine` stay in separate `Shape` layers above it.
- Lyrics (43, user): compared between Claude and Gemini (not try-a / try-b by Claude). Two views in the settings: "Одна строка" and "Две строки" (current line bright, next dim), plus off. Lines slide up smoothly. Eyes keep dancing and move to the left of the text (variant A: smaller, text on the right, the island widens); no cursor gaze while lyrics are shown. Track without synced lyrics: the island stays quiet, only "Artist — Title" for 4 s at the start of the track (variant A); no third-party lyrics source (privacy). On pause the line stays 3 s and fades, then returns on the right line.
- Island panel (44, user): the panel opens by hover and / or a hotkey chosen in the settings; hover 0.6 s open, 1.2 s close; size 460 x 220; the player has cover, title, artist, progress and buttons; the last track is shown dimmed (buttons off) when Music shows nothing. Seeking: only by a click on the bar (no drag for now, maybe later), the bar thickens from 3 to 5 px on hover, a remembered track cannot be sought. Yandex Music accepts seeking through SMTC (probe, 4 of 4 runs), its position report lags 0.3-1 s; `SeekHold` (keeps the chosen place) is written but unused because no jump-back was seen.
- Stage 45 (user):
  - Language indicator: short layout code (`RU`, `EN`, etc.), ~1.5 s, shown even over lyrics, never interrupting speech/listening/open panel.
  - Caps Lock indicator: flash-only (`CAPS ВКЛ` / `CAPS ВЫКЛ`, no persistent idle dot).
  - Windows notifications on the island: selectable look in settings (`card` 76 px vs `compact` 58 px), queued with smooth vertical slide transition to the next item, wait in queue while Friday is busy (speaking/listening/panel open) and appear 2 s after returning to calm state, clicking opens the source app, and all 3 features get on/off toggles in Settings.

Stage 46b done (merged into `main` by fast-forward at the user's request, `pytest`: 2564 passed): review fixes for stages 45 and 46. Notifications: seen ids are capped but never replayed, an empty app logo read is retried up to 5 times (`LogoCache`), missing Windows access is re-checked quietly every 60 s while the setting is on. Settings dialog: `dialog` / `tablist` / `tab` / `tabpanel` roles, arrow / Home / End keys on tabs, focus trap and focus return. Details and leftovers (`winsdk` is unmaintained, AUMIDs with braces) are in PROGRESS.md.

Fix `fix-circles-sync` (merged into `main` by fast-forward at the user's request, 5867c1c, checked live, 2594 tests): the page applies the chosen circles look itself (at start and after each click). The rare circles failure was later caught on `stage-19b` via temporary `debug-circles` logs (PyWebView's HTTP server dropped `circles/blobs.js` and `circles/equalizer.js` on startup): `index.html` now retries failed assets once, `circles/core.js` exposes `hasAll`/`registered` and applies late-registered pending styles, and `page_ready_script` in `friday/window.py` waits for all `CIRCLE_STYLES` and zero load errors (`tests/test_circles_load_guard.py`; checked live, temporary tracing reverted in `6ab4d0d`).

Stage 19b details (the work is merged into `main`; `stage-19b` and `main` point to the same commit, all of it checked live):
- Music circle (`19b-1`..`19b-1f`, checked live): click / Enter / Space pauses and resumes Music; `WindowFocus` (`friday/win_focus.py`) gives the window focus on appear/show so the first hover never jerks (no taskbar flash); orb reveal uses GPU-only `#composer` slide, neutral glass `--orb-stroke`, and post-uncloak `::after` warm-up without cyan-green outline or flicker.
- Window centering (`friday/win_center.py`): centers on the monitor work area once on first `before_show` (keeps in-session drags).
- Window transparency live preview: `#transparency` slider previews via `save=False` while dragging (1-in-flight queue in `app.js` -> CSS `body::before` tint over static clear DWM blur) and saves on release (`tests/test_transparency_preview.py`, `tests/test_win_backdrop.py`).
- Vinyl spin & smooth cover (`19b-3`): `CoverPublisher` holds brief `key=None` gaps (`GONE_AFTER = 2.0`, `HOLD_SECONDS = 1.5`) so prev/next track switches never hide the circle; `UiBridge` forwards `playing` from `TrackChanged` (`setMusicPlaying`); `#music-spin` spins `#music-cover` continuously (`animation-play-state` pauses/resumes at the exact angle, preserved across track changes), pre-decodes new covers off-thread (`loader.decode()`), cross-fades opacity, and uses calmer orb easing. Frosted-glass tooltip (`19b-2`, `#music-tooltip` with viewport clamping) and two-layer `#music-cover-next` cross-fade (zero gray during track switches, warm-up hacks removed) are ready for the user's live check before merging `stage-19b` into `main`.
Stage 19d on branch `stage-19d` (merged into `main` by fast-forward at the user's request, 9b900de; checked live, the fade-in is smooth): the jerks of the window's fade-in came from the assistant loading Silero and Whisper in the same process (interpreter lock). The window now stays cloaked until the assistant is ready (`WindowReveal(wait_for_assistant=True)`, `run_window(..., wait_for_assistant=...)`, safety timeout 10 s). `FRIDAY_PERF=1` also logs `perf: fade-appear steps=.. max-gap=..` (`WindowFade(report=...)`). See PROGRESS.md "19d".


Stage 53 done (checked live, merged into `main`, `pytest`: 3940 passed on Windows): desktop launch without VS Code — headless `pythonw.exe` runtime & logging (`friday/app_runtime.py`), Win32 single-instance mutex + bring-to-front signal (`friday/single_instance.py`), `cwd`-safe launcher (`friday/launch.py`), tray loading status (`friday/tray.py`), `.ico` + Desktop/Start Menu `.lnk` installer (`friday/desktop_shortcut.py`), Windows `HKCU\...\Run` autostart (`friday/autostart.py`), and Settings -> «Ассистент» controls (`friday/ui/system_settings.js`, `friday/window_api.py`).
