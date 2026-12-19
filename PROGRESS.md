# Progress

Stages 0-39 are described in PROGRESS_ARCHIVE.md.

## Notes
- RTX 5050 (Blackwell) works with CTranslate2 4.9 once cuBLAS/cuDNN come from pip
  (nvidia-cublas-cu12, nvidia-cudnn-cu12); cuda_dlls.py registers their DLL dirs.
- First Whisper run is slow (JIT warm-up, up to ~30 s on an empty cache): always warm up.
- Whisper spells "Yandex Music" in Cyrillic and inflects it (Музик / Музыку / Мьюзик).
  Match commands by word stems ("яндекс", "музык"), not exact phrases.
- Rare Whisper slips on long phrases (one wrong word in 8 tries): fine for chat,
  keep in mind for commands.
- The always-open microphone keeps the Windows "mic in use" indicator on while
  the assistant runs. Needed later for the wake word "Пятница" anyway.
- Windows ignores a global hook for windows that run as administrator, unless
  the assistant also runs as administrator.
- Edge TTS sometimes returns NoAudioReceived; retry fixed it in live runs. Synthesis
  speed varies from 1.3 s to 4 s per chunk (service side). If it bothers us, try
  MAX_PARALLEL = 1.
- On Windows `threading.Event().wait()` blocks Ctrl+C; wait in a loop with a timeout.
- chat.py still has its own history (trim_history); it is a manual tool, not migrated
  to ConversationHistory.
- Known quality issues: the free LLM sometimes invents facts and slips into masculine
  forms; Whisper hears "Пятница" as "Бэтни" and similar.
- PyWebView must run on the main thread. pywebview is in requirements-local.txt only (CI stays light).
- "Previous" in Yandex Music first rewinds the current track to the start; repeat the
  command to go to the previous one (app behaviour, left as is by the user's decision).
- Music command stems in music_commands.py are tuned for Whisper output. If a phrase
  misfires or is missed, the log has "music command X from '...'" and the "Вы:" line.
- Successful play / pause / next / previous answers are shown in the window but not
  spoken (so quick repeated commands are not lost while she talks). Errors and
  "what's playing" are spoken.
- Not done: playing a specific track and "My Wave". Needs a decision (yandex-music
  token vs window automation). The old project has both: D:\Project\Friday\music\yandex.py.
- Yandex Music tracks: the link `yandexmusic://album/<id>/track/<id>` (from a share link)
  only opens the track page, it does not play. UI Automation `invoke()` on the track
  panel's "Воспроизведение" button starts the track without mouse movement. The page has
  two big identical buttons (album vs track panel; all have name "Воспроизведение" and
  empty id), so never pick one by name or size alone.
- Reliable anchor for the track panel button: the container (Custom) that holds a
  "Закрыть" button, a "Трек" text and the track title text; the right button is the
  "Воспроизведение" inside it. Compare the title with the requested track before clicking.
- Window visibility: opening the link brings the window to the front by itself, also when
  it was fully covered or minimized. A half-covered window still exposes its elements.
  A window that stays fully covered gives 0 candidates, so always open the link first.
- The panel button toggles: check SMTC first, do not click if the track already plays.
- Console noise (ERR_FAILED, "Unable to move the cache") comes from the second app launch
  done by `os.startfile`; it is harmless, hide it in the module.
- Yandex Music search (yandex-music 3.2.2, YM_TOKEN in .env) works from Belarus without a VPN.
  `client.search(text, type_="track")` returns up to 20 tracks. The first result was the
  right track for "Полетели Киркоров", "Till I Collapse Eminem" and the Whisper-style
  "тил ай коллапс эминем" (Yandex handles transliteration). Second hit can be an
  "Instrumental" version, so skip those. `artist.name` can be None. The same track id can
  come with different album ids; link: `yandexmusic://album/<album_id>/track/<track_id>`.
- Track panel in the UI tree: the play button lives in a Custom container with "Закрыть"
  and the title; the container also holds a List of similar tracks, each row with its own
  "Воспроизведение" button. ym_ui.py counts only the buttons outside nested Lists.
  While a track plays, the panel button is named "Пауза", so find_panel() finds nothing:
  always ask SMTC first.
- Cold start of Yandex Music takes ~10 s before the panel appears; panel_timeout is 15 s
  (set in ym_ui.build_launcher, not in the TrackLauncher default of 6 s).
- Strict title match: "Название (версия)" on the panel will give WRONG_TRACK; relax only
  if it happens live.
- Known weak spot: SMTC only reports the title, so another track with the same title
  counts as ALREADY_PLAYING.
- Console output of ym_* probes with `> file` is cp866 (mojibake in the file only).
- Track launch runs in the TurnRunner worker thread; UI Automation and SMTC work there.
- Whisper adds commas and stray words ("полетели и Киркоров"); Yandex search tolerates it.
- A bare "Дальше." (no music word) is not a command and goes to the LLM, by design.
- Artist page in the UI tree: the page title in the Document and the big name heading
  are NOT reliable (the title can stay "Яндекс Музыка — ..."). The artist is identified
  by the most frequent "Артист <name>" link in the container; a tie means unknown.
- The container with the "Исполнитель" mark holds two play buttons once the new release
  is out (yellow "Слушать" first in tree order, release cover button after it); before the
  release the cover button is named "Для воспроизведения нужно дождаться предстоящего
  релиза". ym_artist_ui takes the first own button and checks its position.
- While an artist plays, the button is named "Пауза": ask SMTC first (artist name is
  matched as a substring of the track's artists).
- Whisper mistakes lead to a similar-sounding artist ("дурак дураком" -> "дурак"); the
  spoken "Включаю <name>" lets the user notice. A track panel opened on top of the
  artist page used to be a worry, it is not.
- A play phrase for an artist needs a marker word (исполнитель / артист / группа);
  bare "включи Киркорова" is not a command, by design.
- ArtistLauncher.launch(link, title) keeps the parameter name "title" to match the
  Launcher protocol; there "title" is the artist name.
- Whisper can spell a place or name differently from the user ("Мозыр" -> "Мозер"). A fact is
  stored as heard, so "забудь про Мозыр" will not find it; recall first, then forget by a
  word that was heard correctly.
- Facts are sent to the cloud LLM providers inside the system prompt on every turn. They stay
  in data/memory/facts.json locally (git-ignored); do not dictate secrets to Friday.
- My Wave player block: a Group whose direct children hold exactly two Sliders and at least
  three Buttons, middle of the last three = Play. Structure alone is NOT enough: on "Моя
  коллекция" the bottom bar matches too (queue / sound settings / mute), and one live run
  pressed "Настройки звука". So wave_ui presses only a middle button named "Воспроизведение".
  While music plays the button is named "Пауза": ask SMTC first, never press.
- Wave not confirmed through the menu path: "Моя волна" menu item (Hyperlink, 240x60 in the
  "Главное меню" group) would need a name lookup, which conflicts with the structure-first rule.
- UI Automation (`windows(visible_only=True)`) does not see a minimized window, so
  ym_ui._find_window() returns None for it. Minimized windows are found through Win32 by
  process id (window_restore.py). The line "expected one wave player, found 0" in the log
  can be a normal first poll before the page has drawn; it is not an error by itself.
- After My Wave starts, only a window that Friday itself restored is minimized back again.
- The wave link opens the wave page and brings the window to the front, but does not start playback
  (Play is still pressed by wave_ui). It does NOT switch the page of an already running app, so the link
  is used only when no Music process exists. Music goes to the tray only when closed while playing, and
  then the wave is already playing (ALREADY_PLAYING).
- Yandex Music gives its cover through SMTC as a 150x150 PNG (about 52 KB), also while paused. The cover is read only when the track (title + artist) changes. Animations of the circle are postponed by the user.
- Circles: the equalizer and dots are drawn at the right edge of the window (cx = width - 30). Loudness reaches them only in the LISTENING state; her own voice does not move them yet. The blobs look uses blur(48px) on big shapes: watch for lag on weaker machines.
- The window jitter at start (postponed earlier) is solved in stage 33.
- Themes: the idle colours of the circles come from --idle-1/2/3 of the theme; the other states set --c1/--c2/--c3 per state (per theme in themes/*.css). The same THEME / CIRCLES pair will move into an in-app settings screen later.
- Settings: only theme and circles look for now; new options go into CHOICES in settings_store.py, the service and the panel. The blobs look is very bright in the black theme (screen blending of a light grey): to be softened when the looks are tuned.
- Backdrop: Mica and Acrylic (DwmSetWindowAttribute) turn flat when the window is inactive and
  after a wallpaper or accent change; this is Windows behaviour, same as the Settings app. The old
  SetWindowCompositionAttribute acrylic (AccentState 4, tint 0x99202020) stays blurred when inactive,
  but only if the frame is "kicked": apply with the glass extended, then without, then with again
  (0.6 s between). Applying the same value twice does nothing. Extending the glass is NOT the problem.
- PyWebView paints the form with background_color; with transparent=True the form is painted black
  (win_backdrop._paint_form_black), because glass shows through pure black.
- The accent colour in the win11 theme is fixed (#4cc2ff). The registry AccentColor / AccentPalette
  follows the wallpaper slideshow; reading it every few seconds is the next step (23d).
- AccentPalette in the registry holds 8 shades from the lightest to the darkest (4 bytes each: R, G, B,
  unused). Index 1 is the accent, index 0 the light one (matches the Settings app in dark mode, checked
  on the user's wallpaper). The last shade is always #881798 and is not used.
- The accent publisher starts in voice.main(), not in the assistant thread, so the colour does not wait
  for the models to load. It works only under `python -m friday.voice` (not `python -m friday.window`).
- On a very light accent the idle circle is almost white. Fine for now; tune the shades if it bothers.
- Wallpaper change (23e): the wallpaper file is rewritten about 1.1 s BEFORE the accent changes in the
  registry and before the blur snaps (measured, same for manual and slideshow changes); the file
  event comes as a burst of 2-4 writes. Windows cannot be stopped from snapping the blur, so the page
  hides it under a veil. The veil must be nearly opaque (0.99): at 0.9 the snap was still visible.
- Transparency: the page is transparent in every theme; the slider changes the opacity of the
  theme's own tint colour (tint_for / opacity_for). A tint colour must never be pure black:
  with opacity 0 the whole GradientColor becomes 0 and Windows draws its own black.
  in the other themes it stays 60 % and the slider only thins the page background over it.
- Tray: the app now lives without a window; the only exit is the tray menu "Выйти". If the
  tray icon is not visible, it is under the hidden icons arrow of the taskbar.
- Island: Qt in a separate process (stdin protocol: "state <name>", "quit"). The window has no
  link to the app except the pipe. Blur under the island (like the win11 theme) is not done: Qt
  does not give it, it would need the same Windows calls as win_backdrop.py.
- Island fps counter: FRIDAY_ISLAND_FPS=1 writes to data/island_fps.txt (the island process has no
  visible console in the app: it starts with CREATE_NO_WINDOW). Standalone, `python -m friday.island_qt`
  also works. The file grows on every run: delete it when it is not needed.


## Stage 42: island transparency (a-d, f done on try-a, checked live, 2031 tests)
Plan: an own transparency slider for the island, kept per theme like the window one. Three looks to
compare: "tint" (42c, done), "matte" (42d), "glass" (42e, a probe first). 42f: a choice of the look in
the settings if more than one stays. Branch `try-a` is the first attempt of an A/B comparison; `try-b`
is built later from a clean `main` with the same requirements (see HANDOFF.md).
- 42a (logic and storage): `friday/island_transparency.py` (`DEFAULT_PERCENT` = 0 for every theme, so the
  island looks as before until the slider is touched; `default_percent`, `opacity_for(percent)` = (100 - percent) / 100,
  reuses `clean_percents` / `parse_percent` of `friday/transparency.py`), key `island_transparency`
  (per theme) in `data/settings.json` via `settings_store.py`.
- 42b-1 (commit 2dc1b12): event `IslandTransparencyChanged` in `ui_events.py` (replayed to late subscribers),
  `settings_service.py` and `window_api.py` (live preview with `save=False`, saved on release).
  The initial publish now sends 10 events; a theme change also sends the island value of the new theme.
- 42b-2 (commit c79bc16): the value goes through `island_bridge.py` -> `island_process.py` -> `IslandModel`
  (`transparency`, `set_transparency`, `body_opacity`; an invalid value falls back to the default); a slider
  "Прозрачность острова" in the settings panel (it is the 10th `<section>`).
- 42c (commit 388ac2d, view "tint"): the island body keeps its theme colour (`BODY_COLORS`) and only its
  opacity changes. `with_alpha(color, opacity)` -> Qt `#aarrggbb` in `island_logic.py`; `IslandModel.body_fill`;
  `bodyFill` in `island_quick.py`; the body `ShapePath` in `island.qml` uses `backend.bodyFill`. Eyes, text and
  the edge line stay opaque. Words now fade in by the alpha of the text colour (`IslandModel._fade_color` =
  `with_alpha(text_color, alpha)`), not by mixing with the body colour, so the fade works over a see-through body.
  `tests/test_island_fade.py` was updated to the new colours.
- Probe (checked, not guessed): Qt Quick StyledText `<font color="#aarrggbb">` honours the alpha channel.
- Open: "matte" (42d), the "glass" probe (42e: Windows acrylic would have to be clipped to the wavy
  notch shape, the island window has a fixed size and the shape changes 165 times a second), look choice (42f).
- 42e (glass probe, done, NOT adopted): standalone probe `data/probes/glass_probe.py` (not committed). `DwmEnableBlurBehindWindow`
  with a region gave no real blur on the user's Windows 11 (Qt Quick, D3D11 window). Acrylic through `SetWindowCompositionAttribute`
  + `SetWindowRgn` blurs for real, keeps the blur in an inactive window, no flicker, but the region edge has no anti-aliasing:
  the wavy edge shows a visible staircase (the user checked). Cost of a region update at 6 ms ticks: avg 1.24 ms, max 14.4 ms
  (n=2440 in 15 s), too heavy next to the 165 Hz frame budget. Decision: "glass" is dropped for now; possible later ideas:
  blur by a plain rectangle under a Qt-drawn smooth wave, or blur only while the island is expanded.
- 42f (look choice in the settings, checked live, 2031 tests): section "Вид острова" in the settings panel: view
  (Прозрачный / Матовый), and only for "Матовый" the rows "Край матового" (Градиент / Кайма / Оба) and "Шум"
  (Выкл / Лёгкий / Сильный). Keys `island_view`, `island_edge_look`, `island_noise` in `data/settings.json`
  (`settings_store.CHOICES`, `NOISE_CHOICES` in `island_noise.py`); one event `IslandViewChanged(view, edge_look, noise)`
  (remembered by the bus, ignored by `ui_bridge.py`), forwarded by `island_bridge.py` -> `IslandProcess.set_island_view`
  -> stdin line `view <view> <edge> <noise>` -> `IslandBackend.set_island_view`. The env variables FRIDAY_ISLAND_VIEW /
  FRIDAY_ISLAND_EDGE / FRIDAY_ISLAND_NOISE are now only starting values read by `SettingsService` (a saved choice wins);
  `island_quick.py` no longer reads them. The noise tile is rebuilt on the fly under a new file name
  (`data/island_noise_<n>.png`, old ones are deleted) so Qt never serves a cached picture; `set_noise_canvas` remembers
  the window size and the screen's devicePixelRatio.
- QML lessons (42f): `ShapePath` without `fillColor` is filled WHITE when `fillItem` is null, so the noise lives in its own
  `Shape` with `visible: backend.noiseOn` (never nest a Shape inside a Shape; three layers at root level: body with
  gradient, noise, rim + thin line). `fillColor: "transparent"` next to `fillItem` kills the noise.
- IDEA, not done (user's wish to keep): in "Кайма" and "Оба" the wide rim (3.5 px, under the thin line) makes the edge
  line look thicker than in "Прозрачный". If the user wants the line to never get thicker, make the rim a soft inner
  light inside the body instead of a wide stroke under the line (e.g. a gradient along the lower edge). The user left it
  as it is for now.

- 42d-1 (commit 1e2dfff, logic): `friday/island_matte.py` (pure: `VIEWS` = tint / matte, `EDGE_LOOKS` = gradient / rim / both,
  `lighten`, `body_stops`, `rim_color`, constants `LIGHTEN_BOTTOM` 0.10 and `RIM_ALPHA` 0.22, env names
  `FRIDAY_ISLAND_VIEW` / `FRIDAY_ISLAND_EDGE`); `IslandModel.set_view`, `body_top`, `body_bottom`, `rim_color`
  (`body_fill` is unchanged). Tests: `tests/test_island_matte.py`, `tests/test_island_matte_model.py` (2008 tests).
- 42d-2 (view "matte", checked live): `island_quick.py` reads the two env variables at start and exposes
  `bodyTop`, `bodyBottom`, `rimColor`; `island.qml` fills the body with a vertical `LinearGradient` (equal stops in "tint",
  so nothing changes there) and draws a wide soft rim (3.5 px) under the thin light line. The view is switched only by
  env variables for now (restart needed); the choice in the settings is 42f. The user: all three edge looks are fine,
  constants may be tuned later.
- Open: the "glass" probe (42e), look choice in the settings (42f; now views, edge looks and noise levels are chosen only by
  env variables FRIDAY_ISLAND_VIEW / FRIDAY_ISLAND_EDGE / FRIDAY_ISLAND_NOISE, restart needed).

- 42d-3 / 42d-4 (matte noise, checked live, 2017 tests): `friday/island_noise.py` (`make_noise_png`, `tile_size`,
  `noise_level_from_env`; levels "strong" (grain alpha 14, light and dark pixels) and "light" (alpha 18, only
  30 % of pixels, light only); env `FRIDAY_ISLAND_NOISE` = `1` / `strong` / `light`, anything else is off).
  `IslandBackend.prepare_noise` writes `data/island_noise.png` at start (only in the "matte" view), properties
  `noiseSource` / `noiseOn`; `island.qml` has a hidden `Image` and a `ShapePath` with `fillItem` over the body.
  Probe findings (kept here on purpose): `fillItem` under `GeometryRenderer` ignores `Image.Tile` (the last column
  is stretched into stripes) and ignores the QML size of the Image; it maps the texture 1:1 in PHYSICAL pixels from
  the origin of the Shape, so the PNG must be `window size * devicePixelRatio` (125 % on the user's screen).
  The first strength (alpha 40) looked like sandpaper, the user chose alpha 14 and added the sparse "light" level.
  Known limit: moving the island to a monitor with another scale leaves the grain short (not handled).
  Ideas if needed: take the ratio from `app.primaryScreen()` when `view.devicePixelRatio()` is 1.0 before show.

- [x] Stage 42g (`merge-ab`, checked live, 2053 tests): merge A/B branches (`try-a` + `try-b`)
  - Kept `try-a` base (`tint` / `matte`, gradient/rim/noise, alpha `word_fade`) and added third view `"glass"` with real Windows 11 blur (`island_glass.py`, `win_composition.py`, `island_backdrop.py`, modes `acrylic` / `mica` / `gloss`), `inset_outline(..., 0.8)` in `island_shape.py` fixing the 1-px outer fringe, dedicated top `Shape` for `lightLine`, `WallpaperVeil` active only for transparent `"glass"`, click-through `WS_EX_LAYERED | WS_EX_TRANSPARENT`, and `#0e0e0e` `black` body tint.

- [x] Stage 42h: island body, gloss and veil rendered in a single QML Canvas (checked live, 2054 tests)
  - `friday/ui/island.qml`: replaced the `body`, `gloss`, and `veil` `Shape` layers with one `Canvas` (`id: bodyCanvas`), removing `QTriangulator` seams under high transparency + `WallpaperChanging` veil + music `contour` (`edge_sensitivity: 100`) while holding 165 fps; `noise` and `rim`/`lightLine` remain separate `Shape` layers on top.
  - `bodyCanvas` binds `backend.bodyTop` / `bodyBottom` / `veilColor` via QML `color` properties and formats `rgba(...)` strings so Qt `#aarrggbb` colours never clash with CSS `#rrggbbaa`.
  - `tests/test_ui_island_glass.py`: added `test_island_qml_renders_body_gloss_and_veil_in_single_canvas`.
  - Checked live with `python -m friday.voice`: `black` + `glass`/`gloss` at 50–100 % with wallpaper change veil and `contour` music edge, `matte` with noise, `tint`, and voice dialogue.

## Stage 43: lyrics on the island (done, merged into main as ed9a7e9, checked live, 2194 tests)
Compared with Gemini: the user gives the same request to Claude and to Gemini and picks the result. `try-a` is the Claude branch, built from a clean `main` (c8eeabe); no `try-b` is needed from Claude.
- 43a `friday/lyrics_lrc.py`: LRC parser (`LyricLine`, `parse_lrc`).
- 43b `friday/track_position.py` (`TimelineSnapshot`, `current_position`) and `SmtcSession.timeline()` in `smtc.py`. Probe: SMTC reports the position only on events (start, pause, seek, track change), so while playing it is `position + (now - last_updated_time)`; checked live, error under 0.5 s.
- 43c `friday/lyrics_source.py`: `LyricsSource.find(title, artist)`, LRC only, YM_TOKEN needed; the track is matched by title and artist; the library raises `NotFoundError` for a track without lyrics (matched by class name); plain text without time codes counts as "no lyrics". Lyrics live in memory only, never on disk or in the log.
- 43d `friday/lyrics_timeline.py`: `LyricsTimeline.frame(position)` -> `LyricFrame` (index, current, next, elapsed); `LYRICS_LEAD_S` = 0.0 (tune live), `MAX_LINE_HOLD_S` = 10.
- 43e-1 `friday/lyrics_publisher.py` (`LyricsPublisher`, `MusicSample`), `friday/lyrics_music_source.py` (`SmtcMusicSource`), event `LyricsFrameChanged(index, current, next)` (not remembered by the bus). Session read every 1 s, frame every 0.1 s, lyrics loaded in a background thread. Pause: the line stays `PAUSE_HOLD_S` = 3 s, then clears. Track without lyrics (or lookup error / no token): "Artist — Title" for `INTRO_SECONDS` = 4 s, only if the track is within the first `INTRO_MAX_POSITION_S` = 20 s. Checked live with a probe (lines, pause, seek, no-lyrics track all fine).
- 43e-2 wire: `ui_bridge.py` ignores the event, `island_bridge.py` forwards it (`set_lyrics`), `island_process.py` sends the stdin line `lyric <index> <base64|-> <base64|->` ("-" = empty, texts clipped to `MAX_LYRIC_CHARS` = 300). The island process does NOT parse `lyric` yet (see Next).
- 43e-3a `friday/lyrics_view.py`: `LyricsView` slide animation, modes `off` / `one` / `two` (default `off`), `SLIDE_SECONDS` 0.35, `NEXT_ALPHA` 0.45, `SHIFT_ONE` 0.5; rows with y (in line heights) and alpha; `has_text`. Pure logic, tested.
- 43e-3b: `friday/island_lyrics_wire.py` (parses the `lyric` stdin line), `friday/island_lyrics.py` (`IslandLyrics`: size, visibility, rows), wired into `island_model.py`, `island_quick.py`, `ui/island.qml`. The island fits the line width up to `LYRIC_MAX_W` = 640 px, a longer line wraps to two rows; eyes move left at `LYRIC_EYE_SCALE` = 0.75, keep dancing, no cursor gaze; hidden while not idle or while an answer is shown.
- 43e-4: setting "Текст песни" (Выкл / Одна строка / Две строки), key `lyrics`, event `LyricsModeChanged`, stdin line `lyricmode <mode>`; `friday/lyrics_switch.py` runs the publisher only while lyrics are on and only if the island started. `FRIDAY_ISLAND_LYRICS` is only the starting value.
- Checked live: timing, pause, seek, track change, track without lyrics, X2 during a song, dancing eyes, music edge, switching the setting, saved choice. The ~1 s lag seen once was caused by a slow connection (Psyphon): `LYRICS_LEAD_S` stays 0.0.
- Tests: 2194 passed.
- Merged: try-awas fast-forwarded intomain(ed9a7e9), pytest 2194 passed onmain.


## Stage 44: expandable island panel (done on branch `stage-44`, waiting for the merge into main)
User decisions: the panel opens by hover and / or a hotkey, chosen in the settings; the hotkey is set in the settings by a "press the combination" field (no default); hover opens after 0.6 s and closes 1.2 s after the cursor leaves; a hotkey-opened panel closes on a second press or a click outside the island; size 460 x 220 px, hanging from the top edge; the eyes slide down to the middle of the panel; the panel is clickable and on top of other windows only while open (the collapsed island stays as it is now); if an answer arrives while the panel is open, the answer is shown the old way and then the panel comes back; the content is a player with the lyrics (later steps). Design of each step is approved by the user before the code.
- 44a-1 done: setting `island_expand` (off / hover / keys / both, default off) and `island_hotkey` (text like `ctrl+alt+f`, empty = none): `friday/island_expand.py`, `friday/hotkey_spec.py` (`normalize_hotkey`: modifiers in the fixed order ctrl, alt, shift, win plus ONE main key; a modifier is required; main keys: letters, digits, F1-F24, named keys and the punctuation keys ` - = [ ] \ ; ' , . /, matched by the physical key), event `IslandExpandChanged(mode, hotkey)` (remembered by the bus; the page ignores it, the island does not use it yet), `SettingsService.set_island_expand / set_island_hotkey`, `WindowApi` methods, settings section "Раскрытие острова" with the hotkey field (click, press the combination; Esc cancels, Backspace / Delete clears). Nothing opens yet.
- 44a-1 checked live by the user (2240 passed on Windows; a combination that "did not work" was already taken by another
  program: RegisterHotKey error 1409; 44a-4 must handle a failed registration).
- 44a-2 done (checked live; Mica fix in 44a-2b): `friday/island_panel.py` (`IslandPanel`, 460 x 220, 0.4 s) wired into
  `island_model.py` (`set_panel`) and `island_quick.py`. User choices: eyes keep their size, behave as in the collapsed
  island (gaze, dance, blink), lyrics are hidden while the panel is open. The panel gives way to an answer and comes back.
  The island window is now always tall enough for the panel. Temporary demo: `FRIDAY_ISLAND_PANEL=1` opens and closes
  it every 5 s (removed in 44a-3).
- 44a-2b done (checked live, 2258 passed): in Mica the blurred wallpaper ran ahead of the island body while the panel opened. The Windows composition clip lands a frame earlier than the Qt drawing, so the backdrop now gets the outline from 2 frames ago, for the wallpaper (Mica) brush only; Acrylic and Gloss are untouched. `friday/backdrop_lag.py` (`OutlineLag`, `lag_from_env`), env `FRIDAY_ISLAND_BACKDROP_LAG` (0-6, default 2), wired in `IslandBackend._publish`.
- 44a-3 done (checked live): hover opens the panel when `island_expand` is `hover` or `both`. `friday/island_hover.py` (`pointer_in_zone`, `HoverTracker`: open after 0.6 s on the island, close 1.2 s after the cursor leaves), `IslandModel.set_expand_mode / set_pointer`, stdin command `expand <mode>` (`island_process.py`, `island_bridge.py`, `island_quick.py`). The zone is the collapsed island (the current body), and while the panel is open it is the panel's 460 x 220 (variant A, user). The cursor is read every frame also for looks other than eyes. The `FRIDAY_ISLAND_PANEL` demo is removed. A hotkey-opened panel is still to come (44a-4). A leftover_demo_startline inIslandBackend.init(anapply script missed it because the line was on one row) crashed the island at start; fixed in eacee97.
- 44a-4a done (checked live, 2333 passed; with the fixed Ctrl+` everything works): the hotkey opens and closes the panel in modes `keys` / `both`. `hotkey_spec.hotkey_to_win` (text -> RegisterHotKey modifier bits + virtual-key code, OEM codes for punctuation), `friday/island_hotkey.py` (`HotkeyListener`: one thread owns RegisterHotKey and its message loop; MOD_NOREPEAT; changing the hotkey restarts the thread; no-op off Windows), `IslandModel.toggle_panel` (a key-opened panel ignores the cursor leaving; the hotkey also closes a hover-opened panel, and hover stays blocked until the cursor leaves the island, so it does not reopen at once; switching to a mode without keys closes a key-opened panel; the panel is driven only when the hotkey / hover decision changes, so `set_panel` set directly is left alone). The `expand` stdin line is now `expand <mode> <hotkey or ->` (`island_expand.format_expand_arg / parse_expand_arg`, `IslandProcess.set_island_expand(mode, hotkey)`); the island prints `hotkey ok <hk>` or `hotkey fail <code> <hk>` and `IslandProcess` logs it (error 1409 = already used by another program). User decision: only a second press or a click outside closes a key-opened panel (no Esc). `tests/test_no_undefined_names.py` guards the island modules against leftover names (the `DEMO_ENV` crash of 44a-3 would have been caught).
- 44a-4a-fix (user decision): the hotkey is FIXED to `Ctrl+`` for now (`island_expand.ISLAND_HOTKEY`, `ISLAND_HOTKEY` in app.js, a test keeps them equal). `IslandBridge` sends it whatever `IslandExpandChanged.hotkey` says; the settings field only shows it (disabled). `island_hotkey` in the settings, `set_island_hotkey` and the capture code in app.js stay, unused, to bring back a configurable hotkey later. Note: Ctrl+` is also the VS Code terminal shortcut; while Friday runs with keys enabled it is taken from VS Code.
- KNOWN ISSUE (found in the 44a-4a live check, not fixed on purpose, the user asked only to note it): when a combination could not be registered nothing about it appeared in the console of `python -m friday.voice`; only the successful ones were written (`island: hotkey ... registered`). The warning `island: hotkey ... was not registered: ...` (error 1409 = taken by another program) was expected for the failed ones. Not diagnosed yet. Ideas to check later, none verified: the island prints `hotkey fail <code> <hk>` but the line is dropped before `IslandProcess._log_hotkey_result`; a combination that `normalize_hotkey` refuses never reaches the island, so nothing is registered or reported; the island's stdout is read only after `ready`. Matters again if the hotkey becomes configurable (or for the optional 44a-4c warning). A test with a fake process printing a `hotkey fail` line passes, so the parsing itself is fine.
- 44a-4b done (checked live, 2344 passed): a click outside the island closes a hotkey-opened panel. `friday/island_mouse.py` (`buttons_down`: left or right button via `GetAsyncKeyState`, False off Windows; `ClickWatcher`: one click per press, not while held), `IslandModel.click_at / key_panel_open / keys_enabled` (the zone is the panel's 460 x 220 while it is shown, else the body; a click inside, or any click while the panel was opened by hover, does nothing), polled once per frame in `IslandBackend.frame` only when the mode allows keys. The island window lets the mouse through, so no hook; the panel is not clickable yet (44b), a click inside it still reaches the window below.
- KNOWN ISSUE, FIXED in 44a-5 (checked live; found in the 44a-4b live check): while the island is expanded (panel open) and music is playing, the music edge (the line along the bottom of the island) looks as if it hides under an invisible wall: it is cut off instead of moving freely. Not diagnosed. Ideas to check later, none verified: the clip or the window area the edge is drawn in does not follow the panel's height (the edge is drawn for the collapsed island, or its pad `WAVE_PAD` / the clip path in `IslandBackdrop._sync_clip` is for the old size); the outline and the edge are published from different sizes during the 0.4 s animation and the final size differs. Look at it before 44b, since 44b adds the panel's own content.
- 44a-5 done (checked live, 2345 passed): the music edge is no longer cut off under the open panel. Cause (by calculation, not seen live): the island window was `PANEL_H + WAVE_PAD` = 228 px high, so only 8 px were left under the open panel, while the music edge goes down up to 21 px at 100 % sensitivity (bars: 10.5 px x 2.0); the collapsed island never hit this because the window is much taller than its body. Fix: `island_edges.max_edge_reach()` (deepest style x `MAX_EDGE_SCALE`) and `island_panel.EDGE_ROOM`; `panel_window_height` now uses `PANEL_H + EDGE_ROOM`. Test in tests/test_island_panel.py. If the edge is still cut off, look at the clip in `IslandBackdrop._sync_clip` next (second idea above).
- 44b done (checked live, 2354 passed): the island window catches the mouse only over the shown panel; everywhere else, and always when the panel is closed, it stays click-through. User choice: variant B (exact zone, chosen by Claude on the user's \"выбери сам\"). `friday/island_input.py` (`set_click_through`: toggles `WS_EX_TRANSPARENT` on the island HWND with Get/SetWindowLongPtrW, no-op off Windows; `InputGate`: remembers the state, calls apply only on changes, starts click-through), `IslandModel.panel_shown / solid_at` (the zone is the body as drawn right now, so it follows the open / close animation; not solid while an answer replaces the panel), `IslandBackend._update_panel_input` once per frame (`set_input_window(hwnd)` from `run`). The window stays `NOACTIVATE`, so the program below keeps the keyboard focus. Temporary check: a click in the open panel prints the line `panel click` (`island_expand.PANEL_CLICK_LINE`) and the main program logs `island: click in panel`. The panel has no content yet (44c). Tests: tests/test_island_input.py. Not checked: the glass companion window (`WS_EX_TRANSPARENT` too) should not take clicks; if a click in the panel still reaches the window below, look at it first.
- 44c plan (user chose layout A): the eyes stay at the top centre like in the collapsed island, the player is under them: a rounded cover (~110 px) on the left, title, artist and a progress bar with the times `1:23 / 3:45` on the right; no music = the panel as now (eyes in the middle, no player). Steps: 44c-1 the track data reaches the island, 44c-2 the cover (the main program writes a small temp file and sends its path), 44c-3 text and progress. Buttons are 44e.
- 44c-1 done (checked live, 2370 passed, after the fix below): `TrackChanged` event (title, artist, playing, position, duration; empty title = no track; not remembered by the bus), `friday/track_publisher.py` (`TrackPublisher`: polls the existing `SmtcMusicSource` every 1 s, publishes only on a new track / pause / resume / seek of more than 1.5 s / every 5 s as a resend / music gone), the stdin line `track <1|0> <pos> <dur> <title b64> <artist b64>` or `track -` (`friday/island_track.py`: `TrackInfo`, `format_track_arg`, `parse_track_arg`, `position_after`; texts cut to 200 chars, never logged), `IslandProcess.set_track`, `IslandBridge`, `IslandModel.set_track / track / track_position(now)`, `IslandBackend.set_track` (island clock = time.monotonic), wired in voice.py (started and closed with the lyrics switch). Tests: tests/test_island_track.py, tests/test_track_publisher.py.
- 44c-1-fix (checked live, 2373 passed; found in the live check of 44c-1): the window bridge did not know `TrackChanged` and wrote `unknown UI event TrackChanged(title=..., artist=...)` every 5 s, i.e. the title and the artist got into the console, against the rule that texts are never logged. Fixed: `ui_bridge` ignores `TrackChanged` (island-only event); the \"unknown UI event\" warning and the \"UI listener failed\" error in `ui_events.py` now print only the event type, never its fields. Lesson: a new event must be added to the island-only list in `ui_bridge.py` (and 44c-1 had no live check for the window side).
- 44c-2 done (not yet checked live): the cover in the open panel, layout A, a rounded square 110 px (14 px radius), chosen by the user (variant A; B was a circle). The main program makes the file: `friday/panel_cover.py` (`render_cover`: centred square crop, 220 px, rounded corners with a smooth mask, PNG via Pillow; `data_url_bytes`; `PanelCoverWriter` listens to `CoverChanged`, writes `data/cache/panel_cover_<n>.png` under a new name each time so Qt cannot serve an old picture, removes the old file, sends the path; an empty path = no cover; `safe_cover_path`: the island opens only such files of the cache folder; `cache_folder`). stdin line `cover <path b64>` or `cover -` (`IslandProcess.set_cover`, `IslandBackend.set_cover`). Layout numbers in `friday/island_player.py` (COVER_SIZE 110, COVER_PAD 24, COVER_TOP 72, TEXT_LEFT for 44c-3, `content_alpha`: shows in the second half of the opening). `IslandPanel.player_blend` (0.25 s; no animation while the panel is closed, so it opens with the eyes already on top), `IslandModel.eye_y` (middle of the body, or the top strip with a player) and `cover_alpha`; QML uses `backend.eyeY` for the eyes and has a cover item (`island.qml`): a dim rounded plate in the text colour when a track plays but there is no cover. Gaze origin follows `eye_y`. Wired in voice.py (writer subscribed to the bus, cleaned on exit). Tests: tests/test_panel_cover.py, tests/test_island_player.py. Not checked: how the QML looks (placement, fade, the plate), the cover file in `data/cache` appearing and being replaced.
- 44c-2-fix (live check of 44c-2, 2394 passed before the fix): (1) the eyes dipped from the top strip to the middle of the still tall body and jumped back when the panel closed (`IslandPanel.tick` slid `player_blend` to 0 in 0.25 s, faster than the 0.4 s close); now the eyes stay in the top strip while the panel closes and `player_blend` resets only when it is closed (a track going away while the panel is open still slides them to the middle). (2) The cover switched at once; now the new cover loads in the background and fades in over the old one in 300 ms (`coverShown` / `coverIncoming` / `coverFade` in `island.qml`, own signal `IslandBackend.coverChanged` because `changed` fires every frame). User decision: the cover stays on pause and while Yandex Music sits in the tray (the player must stay usable for play / seek, 44e); it goes away only when no track session exists. Tests: tests/test_island_panel_model.py, tests/test_ui_island_cover_fade.py; the QML block was also run offscreen with real PNGs (fade 0 -> 1, old replaced, empty source clears).
- 44c-2-fix2 (live check of the fix, 2398 passed): the crossfade drew two rounded covers over each other, so their soft edges added up and flashed light outlines in the corners (measured offscreen: edge pixels up to +63/255 brighter mid-transition). Now it is a fade-through: the old cover fades out (250 ms), the new one fades in (350 ms), only one is visible at a time (edge excess 0). The two numbers are `duration` in `coverSwap` in `island.qml`.
- OPEN (postponed by the user, unconfirmed): a loading cursor (the user saw both the ring and the arrow with a ring) appears over the open panel and then goes away, at the first launch only, and the user is not sure. Not reproducible off Windows. Done so far (cfe4556, 2400 passed): an explicit arrow cursor on the island window (`view.setCursor`) and on the backdrop window class (`hCursor`); it is not known whether this helps. Likely cause if it stays: the Windows \"app starting\" feedback of a freshly started process (first launch only fits this better than a missing cursor); then look at how soon the island process shows its first frame and whether the window turns solid during that time. Check again at the next fresh start; if it does not come back, delete this note.
- 44c-3 done (not yet checked live): the text column of the player, right of the cover. Title (16 px, semi-bold) and artist (13 px, dimmer) cut with an ellipsis, a thin bar (3 px) with the elapsed time on the left and the total on the right (11 px); with an unknown length only the elapsed time is shown, no bar. The bar and times follow `IslandModel.track_position`, i.e. run smoothly between the 1 s track updates and stand on pause. A new track: the old title fades out (250 ms), then the new one fades in (350 ms), as the cover does; the very first title and a closed panel set the text at once. Display only: no click on the bar, seeking and buttons come with 44e (user decision). Files: `friday/island_player.py` (layout numbers, `format_clock`, `progress_view`), `friday/island_quick.py` (`trackTitle`, `trackArtist` with their own signal `trackChanged`, `trackProgress`, `trackElapsed`, `trackTotal`, `playerLayout`), `friday/ui/island.qml` (`playerText`). The QML was rendered offscreen with a stub backend and looked at (normal, long title, no length, mid-fade). Tests: tests/test_island_player_text.py, tests/test_ui_island_player_text.py. Not checked: how it looks in the real island (themes, glass view), the fade on a real track change.
- 44c-3 checked live by the user (2410 passed): everything works.
- 44a-4c (a warning in the settings when the hotkey cannot be registered) is postponed by the user; come back to it later.
- 44d CANCELLED by the user (\"no point\"): no lyrics in the open panel; they stay hidden while the panel is open (as since 44a-2) and come back on the collapsed island when it closes. Nothing to build.
- 44e plan (approved): 44e-1 the buttons (look and place), 44e-2 pressing them (the island tells the main program, which uses `MusicController`; no global media keys, nothing spoken), 44e-3 a probe of seeking through the Windows media session (unknown whether Yandex Music accepts it), 44e-4 seeking by a click on the bar if the probe works. User choices for 44e-1: buttons under the progress bar (variant A), bare icons in the text colour with a soft circle on hover (variant A).
- 44e-1 done (checked live, 2421 passed): `friday/island_buttons.py` (row centred in the text column, 32 px buttons 52 px apart, SVG paths, the middle one shows pause while playing; `button_at`, `ButtonHover` 0.15 s fade), `IslandModel.point_buttons / button_hover / button_icons` (hover only on a fully open panel with a track), `IslandBackend` properties `buttonLayout / buttonIcons / buttonHover`, the row in `island.qml`. The artist, bar and times moved up a little (`island_player.py`); the panel size is unchanged. Pressing does nothing yet (a click still logs `island: click in panel`). Rendered offscreen with a software renderer and looked at. Tests: tests/test_island_buttons.py.
- 44e-2 done (checked live by the user): the buttons work. User choices: a pressed look (brighter circle, smaller icon; variant A) and the play / pause icon changes only after Music answers (variant A). A click counts on release, if the cursor is still on the button it started on (`ButtonState` in `island_buttons.py`, left button only, `island_mouse.left_down`, polled every frame). The island prints `panel button <previous|toggle|next>`; `IslandProcess.set_button_handler` passes it to `friday/player_control.py` (`PlayerControl`: own thread, at most 5 waiting presses, nothing spoken or shown, failures only logged), which uses `MusicController` (new `toggle`) and then calls `TrackPublisher.refresh` (polls every 0.15 s for 2 s). The temporary `panel click` line of 44b is removed. Pressed look rendered offscreen. Tests: tests/test_island_press.py.
- TO FIX LATER (found by the user in the live check of 44e-2; not diagnosed, nothing changed yet):
  1. When there is no music or the track is not visible, the panel should keep showing the last track, so it is never empty and the eyes do not go to the middle. Seen when pressing "previous": the player vanished, the eyes slid to the centre and back once the previous track appeared. (This changes the 44c rules "no music = eyes in the middle, no player" and "the cover goes away only when no track session exists". Still to ask: what to show before any track was seen, and what the buttons do while the shown track is only remembered.)
  2. The cover and the title do not change together; they should switch at the same time.
  3. The buttons need smooth animation: the play / pause icon should change smoothly, and a click should not twitch (the press looks too sharp).
- The user chose to do the fixes first, before 44e-3. Choices: remember the last track between launches (title and cover in `data/`), buttons of a remembered track dimmed and not clickable, the play / pause icon morphs smoothly.
- Fix 1 done (checked live): `TrackPublisher` waits `GONE_AFTER` = 2 s before a missing track counts as gone, then publishes the last one as `live=False`, stopped; `friday/track_memory.py` keeps it in `data/last_track.json`; `PanelCoverWriter` ignores `CoverChanged(idle=True)`, keeps a copy in `data/last_cover.png` and shows it at start (`restore`); the `track` stdin flag 2 = not live; the buttons dim to 0.35 and catch nothing (`ButtonState.opacity`). Before any track was ever seen the panel is as before (eyes in the middle). Tests: tests/test_last_track.py.
- Fix 2 done (not yet checked live): `friday/track_swap.py` (`TrackSwap`, used by `IslandBackend`) holds a new track back until a cover tagged for it arrives, at most 1.5 s, then shows both in one step (without a cover it shows the plate). The tag is a short hash of title and artist: `cover <path b64|-> [tag]`. `CoverPublisher` listens to `TrackChanged` and for 2 s after a new track polls every 0.2 s, re-reading the cover (Music may report the new title with the old or no picture; a known cover of the same track is never replaced by nothing). Not verified live: whether SMTC really lags like that. Tests: tests/test_track_swap.py.
- Seen by the user after fix 2 (session ended before a verdict on fix 2 itself): spamming "previous" sometimes logs `Yandex Music session not found, app ids: []` and `player: previous failed`. Likely cause (inferred from the empty list, not verified): Music drops its media session for a moment while switching, so that press is lost. Harmless: nothing is spoken, the panel keeps the track. Possible follow-up (ask the user): retry the press once after a short pause.
- BUG FIXED (found by the user, not yet checked live): the island's answer text was cut off at the right edge, both in the calm and the open mode. Cause (found by reproducing it offscreen): since 44c-3 `island_quick.py` imported `TEXT_LEFT` / `TEXT_RIGHT` twice (answer margins from `island_model`, player column from `island_player`); the second import hid the first, so `textLeft` was about 154 px instead of 40. Now the player ones are imported as `COLUMN_LEFT` / `COLUMN_RIGHT`. tests/test_island_quick_names.py fails on any name imported twice there.
- User, fix 2 live check: fine at a normal pace; when switching tracks fast an empty square or a wrong cover sometimes showed. Fix 2b (not yet checked live; the user chose a 1 s hold): `CoverPublisher` holds a new track's missing or unchanged cover back for `HOLD_SECONDS` = 1 s (re-reading every 0.2 s), then shows it anyway (same album = same cover, so the title then changes about 1 s late). Fast switching restarts the hold for the last track. Tests in tests/test_track_swap.py.
- User (2461 passed, fix 2b live): works; a grey square (the plate, no cover yet) still shows sometimes with a slow or a fast-switching network. Claude's choice (user: "do what is best"): keep the plate (an old cover would be wrong) but search longer: while the current track has no cover the publisher polls every 0.5 s for 10 s after a track change (`SEARCH_SECONDS`, `SEARCH_FOR`); the cover then fades in over the plate. Not yet checked live.
- Fix 2c checked by the user (2462 passed, "fine").
- Fix 3 done (not yet checked live): the press is softer (0.16 s, icon shrinks to 94 %, circle 22 %) and the middle icon morphs between play and pause in 0.25 s (`toggle_path`: two quadrilaterals each, so the bars turn into the triangle point by point; snaps when the panel is closed). `button_icons` takes the morph value instead of a flag. This closes the three "TO FIX LATER" items.
- Fix 3 checked by the user (2463 passed, "works").
- 44e-3 written (not yet run): `python -m friday.ym_seek_probe` (play a track over about 1.5 min first). `SmtcSession.can_seek` / `seek(seconds)` (`try_change_playback_position_async`), pure judging in `friday/seek_check.py` (tests/test_seek_check.py). The probe jumps 30 s, waits 1.5 s, compares the position and prints ACCEPTED / REFUSED / IGNORED; the user also says whether the music really jumped. 44e-4 (click on the bar) only if ACCEPTED.
- 44e-3 probe run by the user (2468 passed): the player says it accepts seeking (`True`), the request went through (`True`), but the position only moved on by itself (57.9 s -> 59.4 s, asked for 87.9 s): RESULT IGNORED. So Yandex Music takes the SMTC seek request and does nothing; 44e-4 as planned (seek through SMTC) is not possible. Still to ask: did the music itself jump (the user did not say). Options: A) drop seeking, the bar stays display-only; B) click on Music's own progress bar through UI Automation (like the wave buttons; fragile, needs a probe first).
- 44e-3 re-run by the user: the verdict is NOT stable. Three runs: accepted (10.5 -> 40.5 s), accepted (48.2 -> 78.2 s), ignored (123.4 -> 153.4 s); the user says the music jumped. So the jump itself probably works and the SMTC position is reported late or not at all after a seek (the earlier IGNORED may be the same). Probe changed: it now reads the position every 0.25 s for 5 s, prints one line per second and, if the jump shows up, how late (`seek_check.judge_samples`, `POLL_SECONDS`, `POLL_STEP`). Still to ask: in the IGNORED runs, did the music jump by ear?
- 44e-3 DONE (2471 passed; 4 runs with the new probe, all ACCEPTED, the music jumped each time by ear): SMTC seeking works. The new position shows in the timeline 0.26-1.0 s after the request, so after a seek the bar must hold the chosen position for about 1.5 s and not trust the old reading (else it jumps back and forth).
- 44e-4 user choices: click only (drag later, maybe); on hover the bar thickens from 3 to 5 px (variant A); a remembered (not live) track cannot be sought, no hover.
- 44e-4a done (pure logic, tests pass, not wired yet): `friday/island_seek.py` (`in_zone`: bar zone with 8 px above / below; `seek_position(x, duration)`; `seekable(track)`: live and known length; `format_seek_line` / `parse_seek_line`: `panel seek <seconds>`; `SeekHold`: keeps the chosen position up to `HOLD_SECONDS` = 1.5 s until Music's reading is within `CONFIRM_TOLERANCE` = 1.5 s of it), tests/test_island_seek.py.
- 44e-4b-1 done (island side, not wired to the music yet): `SeekClick` in `friday/island_seek.py` (hover and a click counted on release, like the buttons); `IslandModel.point_buttons` also points the bar (only for a seekable track), `press_seek(down)` gives the clicked place in seconds, `seek_hover` is ready for 44e-4d; `island_quick.py` prints `panel seek <seconds>`; `IslandProcess.set_seek_handler` / reader parse the line. Tests in tests/test_island_seek.py.
- 44e-4b-2 done (not yet checked live): a click on the bar now seeks. `MusicController.seek(seconds)` (`SOUGHT`, session `seek` is `SmtcSession.seek`), `PlayerControl.seek(seconds)` (same queue and thread as the buttons, nothing spoken, then `TrackPublisher.refresh`), `island.set_seek_handler(player.seek)` in voice.py. Tests: tests/test_player_seek.py.
- 44e-4b checked live by the user (2497 passed): a click on the bar seeks, everything works.
- 44e-4d done (not yet checked live): on hover the bar thickens from 3 to 5 px around its centre line in 0.15 s (`bar_geometry`, `SeekClick.blend / tick`, `IslandModel.seek_bar`, `IslandBackend.seekBar`, the two bar rectangles in `island.qml`). Only for a seekable track. Tests in tests/test_island_seek.py.
- 44e-4c SKIPPED by the user's live check: after a click the bar does not jump back (he did not see it). `SeekHold` in `friday/island_seek.py` is written and tested but NOT used anywhere; keep it in case the jump shows on a slower connection, or delete it (ask the user).
- 44e-4d checked live by the user ("ок"). `SeekHold` stays in the code, unused (the user did not object). Stage 44e is DONE: buttons, pressing, seeking by a click on the bar, hover look.
- Stage 44 is in `main` (`stage-44` and `main` point at the same commit d8d8d5f); `pytest` on main: 2500 passed (user's run). Next: the "Next" section below.

## Stage 45: island notifications, language and Caps Lock (done, merged into `main`)

- 45a-45c done and checked live by the user (2515+ tests): keyboard layout (`RU`, `EN`, `UK`, etc.) and Caps Lock (`CAPS ВКЛ` / `CAPS ВЫКЛ`) transient indicators on the island (`friday/island_indicator.py`, `friday/input_state.py`, `friday/ui_events.py`, `friday/island_process.py`, `friday/island_bridge.py`, `friday/ui_bridge.py`, `friday/island_model.py`, `friday/island_quick.py`, `friday/ui/island.qml`, `friday/voice.py`). Layout is polled via Win32 `GetGUIThreadInfo` + `GetKeyboardLayout` and `GetKeyState(VK_CAPITAL)`; indicator shows in `idle` and over `lyrics` (yielding lyrics smoothly without collapsing back to 150 px idle and cross-fading smoothly on rapid Caps Lock / language swaps), and stays silent while Friday is speaking, listening, thinking, showing an answer, or with the panel open.
- 45d probe verified live by the user (2521 tests): `UserNotificationListener` returns `Access status: 1` (`ALLOWED`), exposes AUMIDs (`Unigram`, `Claude`, `ScreenSketch`, Win32 `com.nvidia.nvapp`), toast text, and app logos (with 0 B for some Win32/system toasts).
- 45e-45f done and checked live (fixed Qt 6 integer `font.pixelSize` in `friday/ui/island.qml`, commit `3b983d1`): Windows 11 toast notifications on the island (`friday/island_notif.py`, `friday/notif_icon.py`, `friday/app_opener.py`, `friday/notif_publisher.py`, `friday/island_model.py`, `friday/island_quick.py`, `friday/ui/island.qml`, `friday/island_process.py`, `friday/island_bridge.py`, `friday/ui_bridge.py`, `friday/ui_events.py`, `friday/voice.py`). Supports `card` (424 x 76 px) and `compact` (396 x 58 px) layouts, rounded app icon cache with monogram fallback, FIFO queueing with smooth vertical slide-up/slide-in transitions, hover-to-pause + hover `×` dismiss, click-to-open/focus source app (`SHParseDisplayName` + `ShellExecuteW` `shell:AppsFolder\\<AUMID>` with `EnumWindows` fallback + Action Center removal), and 2.0 s cooldown after speech/listening/answer/open panel.
- 45g (Step 4) done and checked live by the user (`pytest`: 2552 passed in 7.27 s): Settings UI and persistence in `data/settings.json` for `island_notifications` (`off`/`on`, default `off`), conditional `island_notif_style` (`card`/`compact`, default `card`, hidden when notifications are `off`), `island_language` (`off`/`on`, default `off`), and `island_caps` (`off`/`on`, default `off`). Added `IslandNotificationsChanged`, `IslandNotifStyleChanged`, `IslandLanguageChanged`, and `IslandCapsChanged` in `friday/ui_events.py`, wired through `friday/settings_store.py`, `friday/settings_service.py`, `friday/window_api.py`, `friday/ui_bridge.py`, `friday/island_bridge.py`, `friday/input_state.py`, `friday/notif_publisher.py`, `friday/voice.py`, and `friday/ui/` (`index.html`, `app.js`, `styles.css`). Tests in `tests/test_stage45_settings.py` and updated settings/bridge/UI/API test modules.
- Stage 45 is in `main` (`stage-45` and `main` point at the same commit); `pytest`: 2552 passed in 7.27 s (user's run).

## Stage 46: settings panel redesign (done, merged into `main`)

- A/B comparison (`try-a` right drawer + accordion vs `try-b` centered overlay + category tabs): user verified `pytest` green and chose `try-b`; `try-a` discarded.
- Centered frosted glass modal (`656 x 464 px` max) with `#settings-backdrop` (click outside / Esc / close button), a left `.settings-nav` sidebar with 4 category tabs (`Внешний вид`, `Остров`, `Музыка и текст`, `Уведомления`), frosted `.setting-card` sections, pill toggle switches (`renderSwitch`), custom progress-filled range sliders with `%` pills (`--p`), segmented controls, and theme color swatches (`tests/test_ui_settings_redesign.py`).

## Stage 46b: review fixes for stages 45 and 46 (done, merged into `main`)

- 46b-1 done (checked live by the user, 2557 passed): `NotifPublisher` forgets old seen ids only when Windows no longer lists them (cap `MAX_SEEN_IDS` = 1024, no replays); `LogoCache` retries an empty app logo read up to 5 times instead of caching "no logo" forever (`friday/notif_publisher.py`, tests in `tests/test_notif_publisher.py`).
- 46b-2 done (checked live by the user, 2560 passed): when Windows access to notifications is not granted at start, the publisher quietly re-checks every 60 s (`ACCESS_RETRY_SECONDS`, `retry_access()` reads `get_access_status()`, no prompt), only while the setting is on, logs once; `close()` stops the wait at once.
- 46b-3 done (`pytest` 2564 passed, user's run; merged at the user's request): settings dialog accessibility. `#settings` is `role="dialog"` + `aria-modal` + `aria-labelledby`; the sidebar is a `tablist` (vertical) with `role="tab"`, `aria-controls`, roving `tabindex`; panes are `role="tabpanel"` with `aria-labelledby`. Keys on tabs: Arrow Up/Down/Left/Right, Home, End. Focus moves to the active tab on open, Tab / Shift+Tab stay inside the dialog, focus returns to the gear button on close, Escape on a closed panel does nothing (`friday/ui/index.html`, `friday/ui/app.js`, `tests/test_ui_settings_a11y.py`). The behaviour was also checked once in jsdom (not part of the repo tests).
- Known leftovers, not changed: `winsdk` is no longer developed (`winrt` replaces it); AUMIDs with braces (`{GUID}\\app.exe`) fail the `AppsFolder` launch and use the window-focus fallback.

## Stage 46c: UI glitches (done, merged into `main` by fast-forward at the user's request, af8259e; branch `fix-ui-glitches` deleted)

Three live glitches reported by the user.
- Window jerks while dragged, and the mouse cursor too (FIXED, checked live): the cause was `NotifPublisher` with the setting "Уведомления" ON. It decoded every toast of the Action Center through Windows calls on each 0.5 s poll. Now each toast is decoded once (`ParsedCache` in `friday/notif_publisher.py`, kept only when it cannot change: no text, or the logo is read or given up, so the empty-logo retries of 46b-1 still work). Polling interval is unchanged (0.5 s). One slow first read (about 230 ms for 13 items) logs `notifications: a read took ...` once. Found by bisecting with `FRIDAY_OFF` (island, music, then lyrics / track / notif / audio): only `notif` removed the jerk. Commits 273d92b (no reads while the setting is off, still useful), d5a47c3.
- Settings do not animate on the first open (6147df0: the settings are drawn at 1 % opacity for 0.5 s after the start so the blur is warm) and the loading cursor on the island at the first expand (a30f33f: arrow cursor set explicitly, `refresh_cursor` in `friday/island_input.py`): the user has not reported either since; not confirmed as fixed separately.
- Debug aid kept: `FRIDAY_OFF` (`friday/debug_off.py`), names `island`, `music`, `lyrics`, `track`, `notif`, `audio`, `assistant`, `pollers`. The window-drag probe (`window_drag_probe`, `win_native_drag`) was tried and removed (30dce3f); dragging through pywebview is smooth in the probe.
- Page not ready at start (safety net added, cause NOT found): at start the window sometimes got events before its page was usable, so `friday.ui_bridge` logged `could not update the window` with `Cannot read properties of undefined (reading 'setTheme')` (also setTransparency, setAccent, setState, setCirclesStyle, setCover), and once the window stayed empty. The log of one failing start showed `readyState` = complete, the right URL (`http://127.0.0.1:<port>/index.html`), but no `window.fridayUi` for 15 s, so `app.js` did not run (a failed script load is the main suspect). Now: `UiBridge` counts the page as ready only when `window.fridayUi` exists (`page_ready` in `friday/window.py`), retries every 0.25 s for 15 s, reloads the page once after about 3 s (`location.reload()`), and logs `window: page is not ready yet (readyState | url | level= | scripts= | errors=)`; `index.html` collects load and script errors in `window.__fridayErrors`. Commits 4ead2a5, e965a96. Checked live: 5 starts in a row, no errors, no retry lines (the failure did not repeat, so the cause stays unknown). If it shows again, the `errors=` part of that log line says why.

## Stage 19b: music circle control (done, merged into `main`, checked live; minor stutter remains only at the very start)

Decisions of the user: no click when Music is closed (the circle is hidden then); name and artist go in a tooltip under the circle (19b-2); hover look chosen by Claude ("делай как лучше и красивее").
- 19b-1 done (`pytest` 2598 tests, 0 failed on Claude's run, waiting for the user's live check): a click, Enter or Space on the music circle pauses / resumes Yandex Music. `WindowApi.toggle_music()` calls `PlayerControl.press("toggle")` (the same silent path as the island buttons), wired in `friday/voice.py`; the page side is `setupMusicOrb` in `friday/ui/app.js`. The circle is `role="button"` with a label, focusable only while shown (`setCover`). Look: pointer cursor, the cover brightens and grows a little on hover, a short press squeeze, focus ring, no motion with `prefers-reduced-motion` (`friday/ui/styles.css`). Tests: `tests/test_music_orb_click.py`.
- 19b-1b done (user's run: 2599 passed, click and look fine): the first hover jerked, the layers of the circle and the cover are now prepared up front (`will-change`, explicit start values in styles.css); waiting for the user's live check.
- 19b-1c (the jerk stayed after 19b-1b): the orb had `backdrop-filter: blur(24px)` (invisible under the opaque cover, re-blurred every hover frame) and an animated 20 px `box-shadow`; the blur is off and the shadow is switched, not animated. Waiting for the user's live check. If the jerk is still there, ask which theme and whether it also jerks with the window transparency at 0 %.
- 19b-1d (better after 19b-1c, a small first-hover difference stayed): no `filter` on the cover any more, the hover light is a white `::after` veil that only changes its opacity, and the shadow stays the same on hover (`body #music-orb:hover` in styles.css). Waiting for the user's live check; if it is still there, the next idea is a warm-up (the orb drawn once at 1 % opacity at start, like the settings in 46c).
- 19b-1e (the user chose to fix the first-hover jerk first): the circle is warmed up while it fades in: `warmUpOrb` in app.js switches a `warmup` class on for two frames (the hover state, no transitions) only when the circle goes from hidden to visible; styles in styles.css next to the hover rules; tests in `tests/test_music_orb_warmup.py`.
- 19b-1f (checked live, jerk gone, no taskbar icon flash): `WindowFocus` (`friday/win_focus.py`) takes focus when the window appears or is shown again (`friday/window_fade.py`, `tests/test_window_fade_focus.py`), eliminating the first-hover jerk on the music circle.
- 19b-2 frosted-glass tooltip (`#music-tooltip`, `setOrbTrack`, `tests/test_music_orb_tooltip.py`) & zero-gray cover cross-fade (checked live):
  - Rebuilt `#music-tooltip` as a pure-GPU floating glass card (no `backdrop-filter` blur passes over animated circles, theme tokens `--tooltip-bg`/`--tooltip-border`/`--tooltip-accent`, viewport edge clamping via `positionOrbTooltip()`, slower `0.46-0.50 s` glide curves, and smooth track text updates while hovered).
  - Replaced single-image `.swapping` opacity fade-out (which exposed `#music-orb`'s gray `--orb-bg` during track switches) with stacked `#music-cover` + `#music-cover-next` layers inside `#music-spin` so the previous cover stays opaque underneath while the new cover cross-fades on top.
  - Removed orb `warmUpOrbLayers` / `.warm-orb` hacks and eliminated per-frame `box-shadow`/`border-color` repaints on `#music-orb` hover by keeping `box-shadow: var(--orb-glow)` static and fading `--orb-stroke-hover` + specular sheen cleanly via `::after` GPU opacity (`0.52-0.54 s`).
- Circles script load guard (checked live): caught the rare circles switch bug via temporary `debug-circles` tracing (`circles/blobs.js` and `circles/equalizer.js` dropped by PyWebView's static HTTP server on startup). `index.html` now retries failed scripts/stylesheets once, `circles/core.js` exposes `hasAll`/`registered` and applies late-registered pending styles, and `friday/window.py` (`page_ready_script`) requires all `CIRCLE_STYLES` and zero load errors (`tests/test_circles_load_guard.py`). Temporary `debug-circles` tracing reverted (`6ab4d0d`).
- Startup window centering (checked live): `friday/win_center.py` centers the window on its monitor work area (`MonitorFromWindow` + `GetMonitorInfoW`) once on first `before_show` (`friday/window.py`, `tests/test_window_center.py`).
- Window transparency live preview (checked live): `SettingsService.set_transparency(percent, save=True)` and `WindowApi.set_transparency(percent, save=True)` now preview while dragging (`save=False` through a 1-in-flight queue in `app.js`, saving on release), so `BackdropTint` updates Windows blur/tint in real time (`tests/test_transparency_preview.py`).
- 19b-3 vinyl spin and smooth cover handling (checked live):
  - `CoverPublisher` keeps the circle visible across brief `key=None` SMTC gaps on prev/next track switches (`GONE_AFTER = 2.0`, `HOLD_SECONDS = 1.5`, `tests/test_cover_publisher.py`).
  - `UiEventBus` remembers `TrackChanged` and `UiBridge` forwards only `playing` state transitions to `window.fridayUi.setMusicPlaying` without logging or passing title/artist (`tests/test_ui_bridge.py`).
  - `#music-spin` rotates `#music-cover` at 15 s/rev (`animation-play-state: running / paused` keeps the exact angle on pause and across track changes); new covers pre-decode off-thread (`loader.decode()`) and cross-fade smoothly (`#music-cover.swapping`); orb transitions use calm GPU easing (`tests/test_music_orb_spin.py`).
- Transparency drag flicker & music circle animation overhaul (checked live):
  - Windows 11 DWM flickered whenever `SetWindowCompositionAttribute(ACCENT_ENABLE_ACRYLIC)` was updated dynamically during drag. `Backdrop` in `friday/window.py` now keeps DWM acrylic fixed at clear blur (`opacity=0.0` at startup, zero live DWM/WinForms updates), while `body::before` in `styles.css` + `--tint-rgb` per theme paints the tint opacity via `--transparency` at 120 fps (`tests/test_transparency_preview.py`, `tests/test_win_backdrop.py`).
  - Settings backdrop (`#settings-backdrop`) drops `backdrop-filter: blur(5px)` so opening Settings never shifts the blur of the window background (`tests/test_ui_settings_redesign.py`).
  - Music circle reveal keeps `#music-orb-wrap` at a fixed `44px` and centers `#composer` with GPU-only `translate: 28px 0` (zero flexbox reflow or `will-change` / `.orb-warm` transition stalls), awaits DOM `cover.decode()` + double `requestAnimationFrame` before removing `.hidden`, and triggers `.pressed` immediately on `pointerdown` (`tests/test_music_orb_warmup.py`).
- First-animation stutter fix & calmer orb curves (checked live):
  - Classic circle keyframes (`morph1..4`) animated CPU-rasterized `border-radius` on blurred shapes (`blur(60px/90px)`), causing `500-734 ms` main-thread stalls; replaced with static organic `border-radius` shapes and GPU-composited `rotate` animations with `will-change: transform`.
  - Moved orb GPU warm-up after `WindowReveal` + `WindowFade` completion (`ORB_WARM_UP_DELAY_MS = 2200` ms) as a one-time `0.005` opacity pass (`#music-orb.warm-orb::after`), removing `scheduleLateOrbWarmUp()` / `.warm-orb-prep` / `.warm-orb-reset` so orb reveal never flickers at completion.
  - Replaced cyan-green `rgba(6, 198, 212, ...)` orb strokes/focus-visible fallback with neutral glass `--orb-stroke` / `--stroke-open`, removed the extra inset hover rim and `#music-orb.hidden` `border-color: transparent` jump, and kept pure GPU transforms/opacity with synchronized `cubic-bezier(0.25, 0.1, 0.25, 1)` curves (`0.40 s` orb hover, `0.24 s` press / `pulseOrb(220)`). (`tests/test_music_orb_warmup.py`, `tests/test_music_orb_spin.py`).
## Stage 19c: lighter cover for the music circle (branch `stage-19c`, waiting for the live check)

Reason: `cover_source.py` takes the system thumbnail and `cover_data.py` sent it to the page as is (full size), while the circle is 44 px, so the page decoded a large image at the start. Suspected cause of the small stutter that remains at the very start of 19b.
- 19c-1 done (Claude's run: tests green): `to_data_url` shrinks the cover to at most `MAX_COVER_SIDE = 256` px (aspect ratio kept, never upscaled, JPEG stays JPEG, PNG keeps alpha; any Pillow error falls back to the original bytes). The result is deterministic, so the `CoverPublisher` comparison of urls still works. Tests: `tests/test_cover_downscale.py`.
- 19c-2 done: docs cleaned (HANDOFF said both "merged" and "not merged yet" for 19b).
- 19c-3 done (tests green): optional page probe. `FRIDAY_PERF=1` in `.env` makes `friday/perf_probe.py` inject `friday/ui/perf_probe.js` after each page load and write the collected timings (long tasks, long animation frames, frame gaps over 40 ms, orb hover / click, tooltip transitions, orb and tooltip class changes) to the log as lines starting with `perf:`. Python pulls the buffer every 2 s, the page never calls Python for it. No track text is collected. Off by default; remove after the stutter is found. Tests: `tests/test_perf_probe.py`.
- 19c-4 done (tests green, waiting for the live check): the user reported that the first appearance of the track tooltip and the first click stutter (the first appearance of the circle and the hover of the circle are fine). Tooltip: it is drawn once at 1 % opacity ~0.7 s after the circle and a track are there (`primeOrbTooltip`, class `tip-prime`, `tests/test_music_tooltip_prime.py`); skipped while the mouse is on the circle. The click stutter is NOT changed yet: its cause is unknown, the probe will show it.
- 19c-5 (the user's `perf:` log: priming did not help; at the first hover two heavy frames of 91 and 79 ms follow within 100 ms, at the first click one of 85 ms, later hovers and clicks are clean, `blocking=0` so it is not script time but drawing): `#music-orb` still had the old placeholder `backdrop-filter: blur(24px) saturate(160%)` (the 19b-1c fix was lost in the rollbacks), so every frame of the hover / press scale re-blurred the animated circles behind an opaque cover, and hover also switched `box-shadow` / `border-color` at once. Now the orb has no backdrop filter and a static `box-shadow: var(--orb-glow, ...)`; the two hover rules that changed shadow and border are gone (`tests/test_music_orb_cheap_layer.py`, `tests/test_music_orb_click.py` updated). The probe also prints what a long frame consists of (scripts, before-render, style+layout+paint). Waiting for the live check; if the first hover / click still stutter, read those numbers before changing anything.
- 19c-6 (the user's second log: with `backdrop-filter` gone the stalls stay, and every long frame has `scripts=0` and `style+layout+paint=0`, all the time is `before-render`, so the page is waiting for the compositor / GPU, not computing). `FRIDAY_OFF=island` does not remove the first-hover stall (91 ms). `FRIDAY_OFF=assistant` leaves the window on "Загружаюсь..." (the ready state comes from the assistant) and shows no circle, so it cannot be used for this. New page-level switches (only with `FRIDAY_PERF=1`): `FRIDAY_PERF_CSS=circles` hides the animated background circles, `FRIDAY_PERF_CSS=orb` removes the spin, the sheen, the scale transforms and the tooltip shadow (`PERF_CSS` in `friday/perf_probe.py`). Next: compare the first-hover stall in three runs (none, circles, orb).
- 19c-7 (bisect result of `FRIDAY_PERF_CSS`): `circles` (background hidden) leaves the first-hover stall (91 ms) and the first-click stall (79 ms); `orb` (spin + sheen + scale + tooltip shadow removed) makes both clean, and so does `circles,orb`. So the cause is inside the music circle or its tooltip, not the background. The `orb` switch is now split into `spin`, `sheen`, `scale`, `tipshadow` (one run each) to find which part. Backdrop-filter removal (19c-5) and tooltip priming (19c-4) did not fix it.
- 19c-8 (second bisect round, one run each): without `spin` the first hover still stalls (91 ms), without `scale` too (85 ms), without `tipshadow` hover and click both stall (91 / 79 ms); without `sheen` hover and click are both clean. A click can look clean only because the hover before it already paid the one-time cost. Cause: `#music-orb::after` (hover sheen) rested at `opacity: 0`, and an opacity 0 layer is not drawn, so its layer, gradient and rounded clip were created on the first hover / press. Fix: it rests at `opacity: 0.01` (invisible, but drawn ahead of time); `#music-orb:hover::after` still goes to 1. Tests: `tests/test_music_orb_cheap_layer.py`, `tests/test_music_orb_click.py`. Waiting for the live check; the cost may move to the moment the circle appears (a small gap at the start of its fade-in showed up in several logs anyway). The tooltip priming (19c-4) and the backdrop-filter removal (19c-5) were not the cause; keep or drop them after the check.
- 19c-8 result (checked live with the probe): the first hover is clean now (no `frame-gap` after `EVENT pointerenter`). The cost moved to the appearance of the circle (109 ms gap right after `orb-class playing`, was 73-79 ms): the layer is drawn there now. The first click still stalls once (73 ms); the stalled frame starts about 17 ms after `pointerdown`, before the `click` event, so it is not the Python call (`toggle_music`) but the start of the press animation or a window activation. 19c-9: the probe now also logs `window focus` / `window blur` and `hasFocus` on every orb event, to see whether the first click activates the window. Open question for the user: is the stall at the appearance of the circle visible to the eye?
- Check live: start the app with Music playing; is the stutter of the first reveal / first hover gone? If not, record a DevTools Performance trace of the first 3 s (WebView2 remote debugging) before changing anything else.
- Ideas if it stays (ask the user first): replace `filter: blur(48px)` + `mix-blend-mode: screen` (styles.css, circles) with a radial gradient; move the orb code from `app.js` (1299 lines) into `music_orb.js`; tooltip redesign (cover colour, arrow, marquee).

## Fix: circles look did not follow the settings (branch `fix-circles-sync`, from `main`)

Reported by the user (an old, rare bug): after a click on a circles look the option is highlighted but the picture behind the window stays the same; it can also start with the classic circles that cannot be changed. The Python side (`set_circles` publishes `CirclesStyleChanged` and saves) and the page side (`fridayCircles.use`) both work when checked alone, so the event was lost on the way: `UiBridge._run` only logs a failed `evaluate_js` and drops the event. Fix: `renderSettings()` in `friday/ui/app.js` applies `settingsData.current.circles` itself (at start through `prepareSettings`, and after every click); `use` is idempotent. Tests: `tests/test_ui_circles_sync.py`. Not found: why the event is lost. If it happens again, look in the terminal for `could not update the window`. Checked live by the user and merged into `main` by fast-forward at the user's request (5867c1c); the branch `fix-circles-sync` can be deleted. The bug is rare, so it may come back: the fix removes only the lost-event cause, not other possible ones.

## Next
- Check island-frame-refactor on Windows before further changes. See the latest entry below.

### Earlier ideas and checks
Ideas backlog (nothing chosen yet, ask the user): see IDEAS.md.
Candidates (ask the user): Stage 43 is merged into main; ask the user what is next. Ideas / follow-ups: the soft inner rim idea (see 42f). Postponed: the empty taskbar thumbnail (stage 34). Stage 32 follow-ups: speed up the wave cards, 32d (search fallback). Island: settings for the island (text on/off, attachment style), a second colour for the blobs look (now one colour, like the other looks), then 19b and the rest. Also decide what the minimize button does once the island exists. tune each circles look one by one (size, position, brightness, speed, reaction to the voice; the blobs in the black theme are too bright); Stage 19b: merged into `main` (click, hover jerk fix, pure-GPU tooltip without equalizer, zero-gray cross-fade, vinyl cover spin, circles load guard, startup centering, live CSS transparency preview); open point: minor stutter at the very start of window launch; next ideas discussed: more options in the settings panel (wake word on / off, voice, and others); optional animations of the island and settings panel; circles reacting to her own voice while she speaks; a window or area screenshot instead of the whole screen; shorter spoken answers (screen descriptions and "tell me about ..." take 17-45 s to speak; the user left it as is for now). X2 push-to-talk stays in any case.
- 19c-10 (the user: the stall at the appearance of the circle IS visible): an opacity 0 subtree is not drawn, so every layer of the hidden orb (spin, covers, sheen, rounded clip) was created at the moment it appeared. `#music-orb.hidden` now rests at `opacity: 0.01` (invisible, `pointer-events: none` stays), so the layers are drawn at start under the window fade-in. Test: `tests/test_music_orb_cheap_layer.py`. Waiting for the live check: the `frame-gap` after `orb-class playing` should be gone and hover must stay clean. The same run (with the 19c-9 focus logs) shows whether the first click activates the window. Not merged into `main`.
- 19c-10 result (checked live): hover is clean; the circle appearance gap is 73 ms (was 109 ms, same as in the old logs where the user saw no problem); the first click still has one 79 ms gap that starts ~13 ms after `pointerdown`, before `click`, `blocking=0`, `scripts=0`. Focus hypothesis rejected: `start hasFocus=true`, no `window focus` / `window blur` event anywhere near the click (only a blur at close). Probe bug found: `log()` took two arguments, so the `hasFocus=` part of the EVENT lines was dropped; fixed in 19c-11 (`tests/test_perf_probe.py`). Next: unmasked bisect of the click with `FRIDAY_PERF_CSS=spin` and `scale` (hover is clean now, so the click is no longer hidden behind it).
- 19c-11 result (two unmasked runs, hover clean in both): `scale` (transform and transitions off) is clean everywhere, including the appearance (but it also kills the opacity transition, so it does not separate the two); `spin` off leaves the 73 ms appearance gap and the first click is clean. So the first click stalls only with scale AND spin together; the appearance gap needs the orb's transform / opacity animation. The user sees the 73 ms at appearance. 19c-12: `#music-orb` loses `overflow: hidden` (its layers are round themselves), so no rounded clip on an animated subtree; no visual change expected. Check with a plain run (no `FRIDAY_PERF_CSS`).
- 19c-12 result (checked live, plain run with `FRIDAY_PERF=1`): no `frame-gap` at the appearance of the circle, none after `pointerenter`, none after the first `pointerdown` / `click`. All three stalls are gone; the cause was the rounded `overflow: hidden` clip on the scaling / fading orb. What is left in the log are the start-up gaps (450-1100 ms, before the window is shown, scripts=0) that are not the orb. Stage 19c is ready to merge into `main`, waiting for the user's explicit consent. The probe (`FRIDAY_PERF`) stays in the code, off by default.
- 19c merged into `main` by fast-forward at the user's request (a9adee3). Pending: revoke the GitHub token that was pasted into the chat.
- Stage 19d (branch `stage-19d`, start pauses): the log shows three long frames in the first ~1.7 s of the page (before-render 120-540 ms, scripts=0), probably while the window is still cloaked. The user says the fade-in of the window is sometimes jerky. The fade is driven by a Python worker thread (`WindowFade._fade`, 60 Hz steps, each step a synchronous `form.Invoke` in `FormOpacity`), so a busy Python process (model loading, notification reads) or a busy interface thread could skip steps (hypothesis). 19d-1: with `FRIDAY_PERF=1` the log gets one line per first appearance / tray show: `perf: fade-appear steps=N total=..ms max-gap=..ms max-apply=..ms` (max-gap: longest time between two steps, ideal ~17 ms; max-apply: slowest `Invoke`). Tests: `tests/test_window_fade.py`. Behaviour is not changed. Next: the user starts the app several times and sends the log of a jerky start and of a smooth one.
- 19d-1 result (5 plain starts + 2 bisect starts): `fade-appear` had 17-18 steps and `max-gap` 79-83 ms every time, `max-apply` 1-2 ms (the interface thread is fast). `FRIDAY_OFF=assistant`: 21 steps, max-gap 20 ms (smooth). `FRIDAY_OFF=island,pollers`: worse (6 steps, 226 ms), so the island, notifications and pollers are not the cause. Cause: the assistant loads Silero and Whisper in two threads of the same process from the very start; they hold the interpreter lock for long stretches and the Python fade thread skips steps. Variant A chosen by the user (recommended by Claude): the window is revealed only after the assistant has loaded its models.
- 19d-2: `WindowReveal(wait_for_assistant=True)` waits for both the page (`ready`) and the assistant (`assistant_ready`, called from `run_window` on the first `StateChanged` that is not LOADING, IDLE or ERROR; the bus replays the last state so none is missed). If the assistant became ready after the page, only the rest of the 0.6 s settle time is waited. `TIMEOUT` is now 10 s (the window is shown anyway if the models take longer); the tray "Открыть" still reveals at once; with `FRIDAY_OFF=assistant` the window does not wait. The user no longer sees the "Загружаюсь..." state at start (the window appears ready). Tests: `tests/test_window_reveal.py`. Waiting for the live check: `fade-appear` should show 21 steps and max-gap near 20 ms; the window appears at the same moment as "Пятница готова".
- 19d-2 result (checked live, 3 starts): `fade-appear steps=21`, `max-gap` 19-22 ms, `max-apply` 1-5 ms every time (was 17-18 steps and ~80 ms); the window is shown right after "the assistant is ready"; the user: looks fine. The start-up gaps of the page (450-1150 ms) stay, they happen while the window is cloaked and are not visible. Stage 19d is ready to merge into `main`, waiting for the user's explicit consent.
- 19d merged into `main` by fast-forward at the user's request (9b900de); branch `stage-19d` deleted at the user's word. Pending: revoke the GitHub token that was pasted into the chat.
- Stage 19e-0 (branch `stage-19e`, from `main` 50a5ed6, checked live, `pytest` 2683 passed on the user's machine): the music circle code moved from `friday/ui/app.js` into `friday/ui/music_orb.js` (287 lines; cover swap, track tooltip, tooltip prime, vinyl spin state, click / Enter / Space handler). `app.js` keeps `window.fridayUi.setCover / setOrbTrack / setMusicPlaying` as one-line forwards to `window.fridayOrb`, so the Python bridge is unchanged. `index.html` loads `music_orb.js` before `app.js`. Tests that read the circle code now read the new file; `tests/test_music_orb_split.py` checks the load order, the 300-line limit and that nothing is duplicated. `app.js` is still 1057 lines (rule 4 not met yet): settings, sensitivity sliders and hotkey field, and window buttons / resize are the next candidates, only if the user wants them. The design steps follow below.
- 19e design (the user's choice: colour from the cover for the tooltip and the circle, a running line for long names, an arrow; no progress ring). Style questions were asked first; the user did not know how the cover colour would look and chose after trying the variants.
- 19e-1 (running line, commit c35e23f, checked live): a title or artist that does not fit the tooltip stays still for a moment, slides to its end, holds and slides back (~35 px/s, cycle at least 4 s). Short lines do not move. With Windows "reduce motion" the ellipsis stays. Only CSS on the GPU, only while the circle is hovered. The measuring code is in `friday/ui/tip_marquee.js`, `music_orb.js` stays under 300 lines (288).
- 19e-2 (cover colour, commit 66025eb, checked live): `friday/cover_color.py` picks one cover colour (the most vivid shade with a noticeable area; dull colours are lifted so the glow shows on the dark window; grey covers stay grey). The tooltip gets a glass tint (~24 % of the colour) and a coloured border, the circle a thin coloured ring and a soft glow. The first colour appears at once, the next ones blend over 0.6 s with the cover change; the colour resets when the circle hides. Tests: `tests/test_cover_color.py`, `tests/test_cover_tint.py`.
- 19e-3..19e-6 (tooltip arrow, tried and removed): an arrow pointing down at the circle was built from two triangles (border colour below, fill on top) and it followed the circle when the tooltip was moved from the window edge. The user saw a seam / line across the base of the arrow ("the triangle looks glued on"). Attempts: `background-clip: padding-box` (19e-4), the fill triangle starting 1 px above the border (19e-5), the outline triangle starting below the border (19e-6). A faint line remained because the tooltip's own translucent border shows through the translucent fill; removing it fully needs a mask on the tooltip (one more GPU layer, and extra layers were once the cause of lag at the first hover). Not worth it.
- 19e-7 (commit 2d4db19, checked live, `pytest` 2710 passed on the user's machine): the arrow is removed at the user's word ("remove the arrow if nothing better can be done"), and the border of the tooltip is as before 19e-4. `tests/test_music_tooltip_arrow.py` now only checks that the arrow is not there and that the border and `--tip-shift` stay. Do not suggest the arrow again unless the user asks.
- Known and postponed by the user: when the artist line is long, in the "still at the start" phase the last letter is cut in the middle (a soft fade at the edges with `mask-image` would fix it, but adds a GPU layer). Left as is.
- Stage 19e merged into `main` by fast-forward at the user's request; branch `stage-19e` deleted at the user's word. Pending: revoke the GitHub token that was pasted into the chat; the cleanup of the debug switches follows (next bullet), then the optional further split of `app.js` (1057 lines, rule 4).
- Cleanup (branch `cleanup-debug`, checked live, `pytest` 2691 passed on the user's machine, merged into `main` by fast-forward at the user's request; branch deleted): the `FRIDAY_PERF` page probe (`friday/perf_probe.py`, `friday/ui/perf_probe.js`, fade timing report in `WindowFade`) and the `FRIDAY_OFF` switches (`friday/debug_off.py`, the `off` branches in `friday/voice.py`) are removed with their tests. Everything always starts, the window always waits for the assistant (`wait_for_assistant=True`). The old 19b-19d notes above that mention these switches are history: the tools no longer exist (they are in git history if a similar probe is needed again).
- Stage 20 (circles and log; branch `circles-and-log`, checked live, `pytest` 2694 passed on the user's machine, merged into `main` by fast-forward at the user's request; branch deleted): (1) the classic circles change their shape in place again (animation of `border-radius`, 22/17/13/9 s, each with its own phase), the way they were before commit 36dd342 (19b-1, 2026-12-07), which had replaced it with rigid blobs turning at different speeds and directions ("the circles fly apart"); the block in `styles.css` is byte-for-byte the old one. The reason for 19b-1 was a stutter at the first hover on the music circle; since then the warm-up after the reveal was added, so watch for the stutter coming back, and if it does, make the shape static and keep only the breathing. (2) The log line "window: the assistant is ready (...)" (added in 19d-2) is written once, not on every state change. `tests/test_circles_morph.py` guards the circles, `test_window_reveal.py` the log line.
- Tried and dropped by the user's decision (branches deleted, nothing in `main`): splitting `app.js` into `settings_*.js` (stage 20-1; worked and passed live, but the user stopped the stage) and turning all classic circles together with one rotation on `.circles-anchor` (not wanted: the user wanted the old look). If `app.js` (1060 lines, rule 4) is split later, the notes of 20-1 in this line are the plan: settings, then accent/veil, then window buttons; the settings code has no users before line 381, so it can load after `app.js`.


## Stage 47: island volume indicator and OSD suppression (done, merged into `main` by fast-forward, `pytest`: 2741 passed in 7.70 s)

- 47-1 (`7c90932`, checked live, `pytest`: 2703 passed): pure `IslandVolume` state machine (`friday/island_volume.py`, 201 lines) with smooth level animation, state-colour slider accent (dimming to `#94a3b8` on mute), `1.6 s` TTL, and `2.0 s` busy cooldown so changes made while speaking, listening, thinking, or with an open answer/panel appear once calm. Wired through `VolumeIndicatorTriggered` (`friday/ui_events.py`), `IslandBridge`, `IslandProcess`, `IslandModel`, `IslandQuick`, and `volumeBox` in `friday/ui/island.qml` (speaker/mute icon, slider track + fill + thumb knob, percentage text). Tests in `tests/test_island_volume.py`.
- 47-2 (`c0cf5bd`, checked live with `python -m friday.volume_probe`, `pytest`: 2711 passed): `Win32VolumeController` (`friday/volume_control.py`, pure `ctypes` COM `IMMDeviceEnumerator` + `IAudioEndpointVolume`, tracks default playback device switches), `VolumeKeyHook` (`friday/volume_keys.py`, `pynput` `VK_VOLUME_UP/DOWN/MUTE` filter that swallows hardware volume keys so Windows 11 never shows its system OSD), and single-thread `VolumePublisher` (`friday/volume_publisher.py`, 80 ms polling + instant queued key steps). Tests in `tests/test_volume_control.py`, `tests/test_volume_keys.py`, `tests/test_volume_publisher.py`.
- 47-3 (`ac879b2`, `acf69eb`, checked live in `python -m friday.voice`, `pytest`: 2718 passed in 7.41 s): Settings -> Уведомления toggles `island_volume` (default `off`) and conditional `island_volume_osd` (default `on`), persisted in `data/settings.json` (`friday/settings_store.py`, `friday/settings_service.py`, `friday/window_api.py`, `friday/ui/index.html`, `friday/ui/app.js`, `friday/ui/styles.css`), `VolumeOsdSync` live hook lifecycle in `friday/voice.py`, and `tests/test_stage47_settings.py`. Waiting for the user's explicit consent to merge `stage-47` into `main`.
- 47-4 (branch `stage-47-merge` = `stage-47` + `main`, review fixes, `pytest` 2724 passed in the sandbox, to be checked live by the user): (1) `VolumePublisher` no longer polls Core Audio while the indicator is off (it sleeps until a key press, a switch-on or close); after switching on, the first reading is only a baseline, so a volume changed meanwhile is not shown. (2) The key hook leaves the keys to Windows while the volume cannot be read or set (`VolumePublisher.healthy`, `VolumeKeyHook(can_handle=...)`); a key press that could not be applied logs one warning. Tests in `test_volume_publisher.py` and `test_volume_keys.py`.
- 47-5a (`cb9d0b2`, checked live by the user, `pytest` on Windows: 2731 passed): the language and Caps Lock indicators are remembered while the island is busy (answer, listening, open panel, answer text) and shown once after `BUSY_COOLDOWN_S` (2 s), like volume and notifications. Only the latest value of each kind is kept; if both kinds wait, they show one after another. `IslandIndicator` takes `busy` / `blocked` instead of `allowed`.
- 47-5b (`tests/test_island_overlap.py`, model level, `pytest` 2733 passed in the sandbox without the Windows-only `test_island_quick_view_command.py`): indicator, volume and notification never show at the same time. Covered: all three at once, all three while speaking (nothing shows until the 2 s pause, then one by one), volume waiting behind an indicator that is on screen, language then Caps Lock queued while listening. No code change was needed. Next: the user checks `pytest`; then ask whether to merge `stage-47-merge` into `main`.
- 47-6 (`3968903`, checked live by the user, `pytest`: 2736 passed in 7.71 s): redesigned the volume indicator in `friday/ui/island.qml`, `friday/island_volume.py`, and `friday/island_model.py` — removed the duplicate speaker icon and thumb knob (the island's own eyes/icon sit on the left), widened the pill bar (`146 x 6 px`, track opacity `0.22`, state-colour fill), changed the right label to a bare number without `%`, and made the eyes squint and dim to `#94a3b8` (`mute_blend`) while muted.
- 47-7 (`69ed754`, checked live by the user, `pytest`: 2741 passed in 7.70 s): when Windows master volume is `0%` or muted, `VolumePublisher` emits `SystemAudioSilentChanged` (`watch_silence` enabled whenever music edge, eye dance, or lyrics are active via `should_watch_silence` in `friday/ym_audio.py`, even if the volume slider setting is off; fail-open on read error), and `IslandModel.set_audio_silent` smoothly fades away the music edge, eye groove dance, and lyrics (retaining the lyric position until sound returns, while still allowing the volume slider to open). Tests in `tests/test_volume_silence.py`.

## Stage 48: weather and daily summary (done on branch `stage-48`, checked live, `pytest`: 2770 passed in 7.38 s)

- 48-1 (`290c8ae`, checked live, `pytest`: 2745 passed in 7.97 s): added `friday/weather_client.py` (Open-Meteo geocoding cache + current/today/tomorrow forecast, no API key required, Russian WMO descriptions, case-ending stripping, aliases like `Питер`/`СПб`/`Мск`, and stem-matching against saved cities) and `tests/test_weather_client.py`.
- 48-2 (`41a66b9`, checked live, `pytest`: 2750 passed in 7.70 s): added `friday/weather_request.py` (Russian intent parser for current/tomorrow weather, precipitation/umbrella queries, `доброе утро`, and `сводка дня` without hijacking music/memory/screen commands), `friday/weather_format.py` (detailed single-city, compact multi-city, and greeting+date/weekday/time+today/tomorrow summary formatting), and `tests/test_weather_request.py`.
- 48-3 (`dbf87dd`, checked live, `pytest`: 2756 passed in 7.60 s): added `friday/weather_cities.py` (comma-separated city parser/dedup up to 3 cities), `WeatherCitiesChanged` event, persistence in `data/settings.json` (`SettingsStore`/`SettingsService`/`WindowApi.set_weather_cities`), and the 5th **«Ассистент»** tab in Settings (`friday/ui/index.html`, `app.js`, `styles.css`) with a **«Сохранить»** button, `Enter` submit, hint text, clear-on-empty, and inline warning without saving when > 3 cities are entered. Tests in `tests/test_weather_cities_settings.py` + updated UI/API settings tests.
- 48-4 (`3134bbc`, checked live, `pytest`: 2764 passed in 14.30 s): added `friday/weather_handler.py` (`make_weather_handler`) and wired `"weather"` into `friday/command_chain.py` and `friday/voice.py` (`WeatherClient` + `settings.weather_cities`, `spoken=True`). Tests in `tests/test_weather_handler.py` and `tests/test_command_chain.py`.
- 48-5 (`081d578`, checked live, `pytest`: 2770 passed in 7.38 s): fixed Silero `v5_ru` skipping digits/symbols by adding `friday/tts_numbers.py` (`numbers_to_words` for temperatures, `м/с`, `%`, times, Russian dates, decimals, and integers) inside `SileroVoice.synthesize` (keeping displayed chat/island text and `locate_chunk` reveal intact); `-ы` -> `-ах` / `-городок` -> `-городке` prepositional forms, and standalone `"сводка"` trigger. User decided not to add a separate detailed weather window (`"отдельное окно не делаем"`).

## Stage 48b: weather hardening, horizons, morphology and caching (merged into `main` at `8e99824`, checked live, `pytest`: 3351 passed on Windows)

- **Parser hardening & horizons (`friday/weather_request.py`, `weather_request_rules.py`)**: shifted from raw keyword matching to query-frame + weather-marker rules with expandable veto categories (hardware/GPU/CPU, physics/body, language/translation, media/stories, finance/sports forecasts) and `COMMAND_ORDER` prefixes; added `today`, `day_after`, `in_days` (1-7 days, honest >7-day limit reply), `weekend`, `week`, `precip_*` horizons, noise-word stripping, and `parse_weather_followup`. Verified with >=60 positive and >=60 negative reference phrases (`tests/datasets/weather_phrases.py`) plus LLM fallthrough tests (`tests/test_weather_request.py`).
- **Russian city morphology & Open-Meteo probe (`friday/weather_morph.py`, `weather_morph_data.py`, `friday/weather_probe.py`)**: added `pymorphy3` + `pymorphy3-dicts-ru` to `requirements.txt` for case normalization, multi-word ADJF+NOUN agreement, hyphen/particle casing (`title_city`), prepositional phrasing (`в`/`во`), and nominative-first candidate ordering without truncated stems (`Сочь`/`Соча`). Captured real geocoding responses in `tests/fixtures/open_meteo_geocoding.json` and verified >=150 cities across both directions (`tests/datasets/weather_cities_table.py`, `tests/test_weather_morph.py`). Removed personal city alias from active code/tests/docs and added `weather_aliases` support in `data/settings.json` (`friday/weather_cities.py`, `settings_store.py`, `settings_service.py`).
- **Resilient parallel client, formatting & follow-up (`friday/weather_client.py`, `weather_types.py`, `weather_format.py`, `weather_handler.py`, `friday/voice.py`)**: added `fetch_many` (`ThreadPoolExecutor`, 8 s overall deadline, partial-city answers), 10-min forecast cache, disk geo cache (`data/weather_geo_cache.json`), 1 retry on transient network/5xx/429 errors, `RateLimitError`/`NetworkWeatherError`, `None`-resilient payload parsing, half-away-from-zero rounding without `-0`, neutral unknown-WMO description with warning log, omitted redundant `feels_like == temp_now`, kept wind/precip in multi-city output, and added 2.5-min follow-up context (`tests/test_weather_client.py`, `tests/test_weather_format.py`, `tests/test_weather_handler.py`). Updated `README.md` and `README.ru.md` with Open-Meteo non-commercial/rate-limit notes.


## Stage 48c: Russian TTS normalization (on branch `stage-48c`, `pytest`: 3583 passed, 1 skipped without PySide6)
- **Library evaluation & choice (`requirements.txt`)**: evaluated `ru-normalizr` (1.3.0, MIT) vs `num2words` (0.5.14, LGPL) + `pymorphy3`. Chose `num2words` + `pymorphy3` because `ru-normalizr` pulled 6 extra dependencies and failed live probe checks (mangled `В 21:01 и 09:05`, dropped `(800)` in `8 (800) 555-35-35`, skipped 40-digit numbers, left `+=%°/` raw, and mis-inflected `цена 1 500` / `по 7 января`).
- **Unified speech pipeline (`tts_units_data.py`, `tts_numbers_ru.py`, `tts_numbers_patterns.py`, `tts_units_format.py`, `tts_numbers.py`, `translit.py`, `tts_silero.py`)**: runs numbers/units/dates/times/phones/acronyms/fractions/Roman numerals before Latin-to-Cyrillic transliteration (`25 °C` -> `двадцать пять градусов Цельсия`, `Python 3.12` -> `Пайтон три точка двенадцать`), cleans all raw symbols (`+ = % № ° $ € / – — …`), keeps display text and `locate_chunk` reveal intact, and wraps normalization in `safe_normalize_for_speech` fallback.
- **Persona & tests (`friday/persona.py`, `tests/datasets/tts_numbers_table.py`, `test_tts_numbers_properties.py`, `test_tts_silero.py`)**: updated `persona.py` to prefer concise digits on screen instead of LLM word-spelling; added short `DD.MM.YY` dates (`12.12.26`), 2-digit year ranges (`24-25 годах`), and scale/count abbreviations (`тыс.`, `млн`, `млрд`, `трлн`, `шт.`, `чел.`, `сек.`, `мин.`, `коп.`); added 224-case reference table, property/fuzz tests (zero digits, zero banned symbols, word order preserved, fast on 60-digit inputs), fallback warning test without logging user phrases, and `speak_text`/`locate_chunk` reveal sync test.

## Stage «мозг»: prompt, reliability, SSE streaming and hybrid weather tool (merged into `main`, checked live, `pytest`: 3635 passed on Windows)
- **Stage-brain-1 (`b8b02bf`, `persona.py`, `command_chain.py`, `history.py`, `chat.py`, `voice.py`)**: replaced the outdated "talk only" persona line with dynamic capability descriptions derived from `COMMAND_ORDER` (`describe_capabilities`), added fresh per-turn local date/weekday/time/timezone context and saved weather cities, and expanded `ConversationHistory` from 5 to 8 exchanges with a 6000-char budget.
- **Stage-brain-2 (`2bbe939`, `llm.py`, `assistant.py`, `probe.py`)**: raised `MAX_TOKENS` to 450, added `finish_reason == "length"` incomplete-sentence trimming, safe quota-header logging and sanitized HTTP error details, added `openrouter/free` as the last no-VPN fallback, updated Groq's probe model to `openai/gpt-oss-120b`, and split `AllProvidersFailed` failure voice phrases by `rate_limit` / `network` / `config` / `error`.
- **Stage-brain-3 (`3a4ca89`, `6f9b0a3`, `llm_stream.py`, `tts_stream.py`, `island_bridge.py`, `island_model.py`, `island_quick.py`, `ui_bridge.py`, `ui_events.py`, `ui/app.js`, `voice.py`)**: added SSE sentence-by-sentence streaming (`SentenceAccumulator`, UTF-8 byte-line decoding, inline SSE error extraction) into `speak_stream` with bounded TTS lookahead, progressive chat chunk appending, and live island reveal text updates (`AssistantReplyChunk`, `update_reveal_text`) synced with `SpeechChunkStarted`.
- **Stage-brain-4 (`llm_tools.py`, `weather_tool.py`, `llm.py`, `llm_stream.py`, `assistant.py`, `voice.py`)**: added OpenAI-compatible `ToolSpec` / `ToolCallAccumulator` / `run_tool_rounds` (up to 2 rounds, automatic plain-chat retry if a fallback endpoint rejects `tools` with 400/422) and wired the `get_weather` prototype to the shared cached `WeatherClient` for conversational weather queries while keeping direct local voice commands instant without LLM.

## Stage «мозг» — tool expansion & stress suite (merged into `main`, checked live, `pytest`: 3648 passed on Windows, `stress_live`: 8/8 passed)
- **Memory & Music tools (`friday/memory_tool.py`, `friday/music_tool.py`, `friday/persona.py`, `friday/voice.py`, `6681bbc`)**: added `remember_fact` / `forget_fact` tools with explicit-request guidance in `persona.py`, generic-wipe rejection, and `history.clear` on deletion; added `control_music` (`pause`/`play`/`next`/`previous`/`now_playing`) and `play_music` (`track`/`artist`/`wave`/`wave_mood`/`wave_card`, passing `track.title` to `track_launcher.launch`); shared single search/launcher/controller/memory/weather instances across fast local handlers and LLM tools in `voice.py` (`tests/test_memory_music_tools.py`).
- **Conversational screen phrasing (`friday/screen_request.py`)**: added triggers (`глянь на экран`, `глянь, что на экране`, `прочитай ошибку на экране`, `прочитай с экрана`) while keeping non-screen requests (`прочитай статью про экран`) safe (`tests/test_screen_request.py`).
- **System & live stress suites (`tests/test_stress_system.py`, `friday/stress_live.py`, `tests/test_stress_live.py`)**: added deterministic 100-turn full-pipeline gauntlet (429/ConnectTimeout/400/mid-stream drop/multi-tool batches without `index`, bounded `ConversationHistory`, `UiBridge`, `IslandModel`), adversarial `tts_numbers` + `SentenceAccumulator` + `speak_stream` stress, 2000-frame `IslandBridge`/`IslandModel` storm, and multi-threaded `WeatherClient` stress; plus an isolated `tempfile.TemporaryDirectory` CLI runner (`python -m friday.stress_live --rounds N --delay S`) reporting TTFS and total turn latency across 8 end-to-end cases without touching user memory or geo caches.
- **Live log polish (`friday/memory_tool.py`, `friday/music_tool.py`, `friday/command_chain.py`, `friday/persona.py`)**: updated `remember_fact`/`forget_fact` return strings and `persona.py` instructions to ensure a spoken confirmation after tool execution, and documented in `CAPABILITIES` + `play_music` that Yandex Music auto-launches when closed (while other apps cannot be launched).

## Stage 49: Windows voice commands (done, merged into `main`)

- 49a-49c done (`a715c7b`, `5b6a497`, `9597171`, `92ddbd6`): safe whitelist parser (`friday/windows_commands.py`: `VOLUME_UP`, `VOLUME_DOWN`, `VOLUME_SET`, `VOLUME_MUTE`, `VOLUME_UNMUTE`, `MINIMIZE_ALL`, `LOCK`, `OPEN_SETTINGS`), Win32 action wrapper (`friday/windows_actions.py`, reusing `Win32VolumeController` for volume plus `Win+D`, `LockWorkStation()`, and `ms-settings:`), and command-chain handler (`friday/windows_handler.py`) wired into `COMMAND_ORDER` between `"artist"` and `"music"` and registered in `friday/voice.py`.
- 49d done (`13e4301`, `9ca35ab`, `283a6db`, branch `fix-stage-49`): registered missing `"windows"` handler in `friday/stress_live.py` (`tests/test_stress_live.py`), hardened `friday/windows_commands.py` against questions/past tense and unsafe short phrases (`"заблокируй рекламу"`, `"убери все ..."`, non-Windows settings), added full 0-100 Russian number words and relative `"на N"` volume steps, added `LockWorkStation()` return checks, `os.startfile("ms-settings:")`, reply clamping, and per-thread COM init + lock in `Win32VolumeController` (`friday/volume_control.py`, tests in `test_windows_commands.py`, `test_windows_actions.py`, `test_windows_handler.py`, `test_volume_control.py`).
- 49e-49f done (`76d718a`, `a2f816f`, checked live by the user): added `island: bool = True` to `CommandReply` (`friday/assistant.py`) and `MessageAdded` (`friday/ui_events.py`) so `IslandBridge` skips text on volume commands while `Win32WindowsActions(..., on_volume_changed=...)` publishes `VolumeIndicatorTriggered` for a slider-only island response; added Whisper 1st-person slips (`выключу звук`, `заблокирую компьютер`, etc.) to `friday/windows_commands.py`; added `windows_control` LLM tool (`friday/windows_tool.py`) wired in `friday/voice.py` and updated `friday/persona.py` to prefer available tools over refusal (`tests/test_island_bridge.py`, `test_assistant_commands.py`, `test_windows_tool.py`, `test_persona.py`).
- 49g-49i done (`695e21c`, `73d160f`, `3555c2c`): expanded `friday/translit.py` (common software/devices, `Friday`/`Jarvis`, `oy` digraph, consonant-preceded `y -> и`, uppercase acronym doubles, English contractions without raw apostrophes), fixed markdown `*` vs multiplication and `clean_for_speech` (`friday/tts.py`, `friday/tts_numbers.py`, `& -> и`, `snake_case` splitting), and expanded natural Russian volume phrases (`подними/опусти громкость на N`, `сделай чуть потише`, `сбавь/приглуши звук`, `громкость на максимум/половину/минимум`, `без звука`) while keeping `"включи фильм без звука"` ignored (`tests/test_translit.py`, `test_tts.py`, `test_tts_silero.py`, `test_windows_commands.py`).
- Stage 49 is in `main` (merged by fast-forward at the user's request, `3086649`; branch `fix-stage-49` deleted); `pytest`: 3827 passed in 9.54 s (user's run).

## Stage 51: voice launcher for apps, websites, and custom scenes (done, checked live, merged into `main` at `a5c4464`; `pytest`: 3865 passed on Windows)

- **51a (`a9cd704`)**: safe catalog and defaults (`friday/launcher_defaults.py`: `DEFAULT_TARGETS` for Yandex Browser, Telegram/Unigram, Steam, YouTube, GitHub, Explorer, Calculator, Notepad; `DEFAULT_SCENES`: `game_mode`, `work_mode`, `chill_mode`) plus validation & lookup (`friday/launcher_catalog.py`: `is_safe_http_url`, `is_safe_exe_path`, `parse_launcher_targets`, `parse_launcher_scenes`, `LauncherCatalog`) and Win32 executor (`friday/launcher_actions.py`: `Win32LauncherActions` supporting URL opening in Yandex Browser, Store AUMID lookup + launch, `.exe` App Paths/Registry/candidate resolution, and sequential scenes with `open`, `volume_set`, `music_pause`).
- **51b & 51b-fix (`829fd3b`, `c1e806f`)**: fast local voice command parser (`friday/launcher_commands.py`: whitelist verbs, polite/`-ка` suffixes, `в/на яндексе/браузере` suffixes, music/settings non-hijack guarantees, Telegram/Unigram Whisper slips + `38833FF26BA1D.UnigramPreview` AUMID without `tg:` prompt) and `friday/launcher_handler.py` wired into `COMMAND_ORDER` (`friday/command_chain.py`) and `friday/voice.py`.
- **51c & 51c-fix (`92a0346`, `c33a661`)**: `open_app_or_scene` LLM tool (`friday/launcher_tool.py`) wired in `friday/voice.py`, plus `friday/llm_stream.py` parser support for inline JSON tool-call arrays emitted as text by `cf-mistral` and updated `friday/persona.py` prompt discipline.
- **51d-1..51d-3 (`1754b72`, `9a4d3fb`, `b7f02a2`, `d67af41`, checked live)**: persisted `launcher_targets`, `launcher_scenes`, and `launcher_scene_aliases` in `friday/settings_store.py` / `friday/settings_service.py` with live `LauncherConfigChanged` reload in `friday/voice.py`; added `.exe` native `pywebview` picker (`WindowControls.browse_exe`, `WindowApi.browse_launcher_exe`, `"Executable (*.exe)"` filter in `friday/window.py`); built custom apps/sites/scenes manager inside Settings -> **«Ассистент»** (`friday/ui/index.html`, `friday/ui/styles.css`, `friday/ui/launcher_settings.js`, `friday/ui/app.js`); and added verb-less exact custom scene triggers (`"за работу"`), `"сцена/режим <name>"` prefixes, scene accusative endings, and live per-turn custom catalog hints in `friday/persona.py` (`format_custom_prompt` in `friday/launcher_catalog.py`). Tests in `tests/test_launcher_*.py` and `tests/test_ui_launcher_settings.py`.
- **51e polish (branch `stage-51`)**: added multi-word feminine `-у/-ю` accusative target/scene lookup and capped LLM custom prompt aliases at 5 per item (`friday/launcher_catalog.py`), added `"вруби/врубите/врубай"` + `"прогу/утилиту"` with music non-hijack guarantees (`friday/launcher_commands.py`), fixed pause-only scene feedback (`friday/launcher_actions.py`), included custom target/scene aliases in `open_app_or_scene` `kind='list'` (`friday/launcher_tool.py`), and added in-place Edit (`✎`) / Cancel flows, rename-safe saving, hover tooltips on truncated items, `:focus-visible` outlines, dark native selects, and bare-domain URL `https://` normalization in Settings -> **«Ассистент»** (`friday/ui/launcher_settings.js`, `index.html`, `styles.css`).
- **51f (refactor)**: split the two files over 300 lines without changing behaviour: `friday/launcher_parse.py` (validation and parsing of custom settings, taken from `launcher_catalog.py`) and `friday/launcher_lookup.py` (env, registry, package and executable discovery, taken from `launcher_actions.py`). Old names are re-exported, so imports and tests are unchanged (`pytest`: 3863 passed, 1 skipped on Linux). Checked live on Windows; merged into `main` by fast-forward (`a5c4464`).

## Stage 51g: voice polish after the live checklist (branch `fix-voice-polish`)
- TTS numbers: no more «на двадцати трёх» before «равно/будет» (`_NON_NOUN_AFTER`); `friday/tts_numbers_spans.py` reads «от 1 до 2», «с 8 до 10 утра», «с 1990 до 2026 года» and «в 1969» with the right cases.
- TTS acronyms: `friday/tts_acronyms_ru.py` spells МКС, ФСБ, США («сэ-шэ-а») and similar; «Спутник-1» is read as «Спутник один».
- Music: slang «вруби/выруби музыку» is parsed locally; `play_music` is described as explicit-request only.
- LLM prompts: `get_weather` and the persona say not to use tools for general-knowledge questions.
- Known, not fixed: Silero's own stress/«ё» («нёбе», «договора», «бОльшим»); the answer shown before a tool call is replaced by the tool answer.
- Merged into `main` (`43e308f`); checked live on Windows (`pytest`: 3887 passed).

## Stage 51h: follow-up TTS polish from the live log (done, checked live, merged into `main`)
- Signed spans & prepositions: `friday/tts_numbers_spans.py` and `friday/tts_numbers.py` (`_normalize_signed_ints`, `_CARDINAL_NOUN_RE` case-insensitive) handle both `-N` and spoken `минус N` / `плюс N` after `от/до/ниже/выше` (`«от -5 до -15 градусов»`, `«ниже минус 15 градусов»`, `«До -15 °C»` -> `«...минус пятнадцати...»`), keeping bare `«от -3 до +1»` and nominative `«минус 15 градусов»` unchanged; added `ниже`/`выше` to `PREP_CASE` (`tts_units_data.py`) and `OBLIQUE_SYMBOL_PREPS` (`tts_units_format.py`).
- Event dates: `_TEXT_DATE_RE` in `friday/tts_numbers.py` uses genitive (`«запущенный четвёртого октября»`, `«сгорел в атмосфере четвёртого января»`) when `<day> <month>` follows a non-nominative-cue word, while standalone/deictic dates (`«1 сентября 2025 года»`, `«Сегодня 9 декабря»`) stay nominative.
- Word-dash-number safety: `normalize_word_dash_numbers` in `friday/tts_acronyms_ru.py` runs after contextual cardinal agreement (`«У Спутника-1 орбита»`, `«Модель Спутника-1 была»` stay `«один»`).
- Translit dictionary: added `SpaceX` (`спейс-икс`) and `Boeing` (`боинг`) in `friday/translit.py`.
- Checked live on Windows (`pytest`: 3899 passed) and merged into `main`.


## Stage 53: desktop app launch without VS Code (done, checked live, merged into `main`)

- **Headless runtime & single instance**: `friday/app_runtime.py` normalizes `cwd`, replaces `None` `stdout`/`stderr` under `pythonw.exe`, installs `sys`/`threading` crash hooks, and configures rotating logging to `data/friday.log` (with `%TEMP%\Friday2\friday.log` fallback). `friday/single_instance.py` guards against duplicate processes via Win32 mutex/event (`Local\Friday2Instance`, `Local\Friday2ShowWindow`) and brings the existing window forward on repeat launch. `friday/launch.py` provides a `cwd`-independent entrypoint, and `friday/tray.py` displays `«Пятница — запускается...»` until the assistant reaches `idle`/`error` (`tests/test_app_runtime.py`, `tests/test_single_instance.py`, `tests/test_launch.py`).
- **Icon & Windows shortcuts**: `friday/desktop_shortcut.py` renders `data/friday.ico` from `tray_icon.make_tray_icon(size=256)` and creates Desktop + Start Menu `Пятница.lnk` shortcuts launching `.venv\Scripts\pythonw.exe` without a console (`tests/test_desktop_shortcut.py`).
- **Windows autostart & Settings UI**: `friday/autostart.py` manages `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` (`Friday2`), exposed through `WindowApi` (`friday/window_api.py`, wired in `friday/voice.py`) to Settings -> **«Ассистент»** (`friday/ui/index.html`, `friday/ui/system_settings.js`, `friday/ui/app.js`) with a «Запускать вместе с Windows» toggle and «Создать ярлык» button (`tests/test_autostart.py`, `tests/test_system_settings.py`).
- Checked live on Windows (`pytest`: 3940 passed) and merged into `main`.

## Desktop dialogue logging (merged into main at 1be5d92)

- Both voice and keyboard turns use friday/turn_log.py. The default log keeps
  outcome, provider and latency. Set LOG_DIALOGUE=1 in .env and restart only
  for troubleshooting. This writes input and replies to disk and console.
- Removed raw phrases from local command matches, music search details, weather
  failure targets and speech synthesis error excerpts. WAKE_DEBUG=1 still logs
  nearby speech independently. Existing logs, memory and chat are unchanged.
- Local check on Linux without PySide6: 3951 passed, 1 skipped.
- Windows: 3953 passed in 17.11 s, user confirmed live operation. Merged by
  fast-forward with permission and removed the branch.

## Island frame refactor (7261588, checked live)

- Extracted wave and EQ motion into friday/island_motion.py. Skip smoothing
  identical frames and reuse the eye activation decisions within one tick.
- Moved stdin command decoding to friday/island_stdin.py. Qt still owns the
  signals and reader thread. QML and the wire format are unchanged.
- Linux: 3958 passed, 1 skipped (PySide6). Compared 1200 deterministic frames
  against main across five edge modes, with mute, speech and recovery. Identical
  body dimensions, wave and EQ phases, spectra, eye outlines and edge geometry.
- Windows: 3960 passed in 9.25 s. User confirmed live operation.

## Island answer layout (480698e, checked live)

- Extracted answer reveal, word fades, dimensions and scrolling into island_answer.py.
  Measure the visible content instead of using its length as the cache key.
  Reuse markup after fades end and skip easing when layout has settled.
- Two regression tests cover equal-length replacements, hidden suffixes,
  markup escaping and collapse. Compared 650 text frames and 1200 motion
  frames against 7261588 with matching outputs on unchanged scenarios.
- Linux: 3961 passed, 1 skipped (PySide6).
- Windows: 3963 passed in 9.21 s. User confirmed live operation.

## Island eyes (10859dc, checked live)

- Extracted gaze, emotion and groove coordination into island_eyes.py. Use
  EyeGroove as the single source for the music style and bass mode. Skip
  scaling fresh eye polygons when the scale is 1.
- EyeGaze reuses its target while cursor and origin stay fixed. Motion,
  wake thresholds and the idle timer still advance. Tests cover a moving
  origin under a stationary cursor, reset and independent polygon lists.
- Linux: 3964 passed, 1 skipped (PySide6). Matched 3600 eye frames against
  480698e and repeated the 650 answer and 1200 music frame comparisons.
- Windows: 3966 passed in 9.27 s. User confirmed live operation.

## Island mouse handling (21620c7, checked live)

- island_pointer.py routes a single cursor sample to gaze, hover, panel
  buttons, seek, click-through and notifications. Read each mouse button
  at most once per frame. Cache the Win32 binding, never the button state.
- Closing the panel clears button and seek targets before release. Held
  presses cannot open newly displayed notifications or transfer to the next one.
- Nine pointer tests cover the three controls, seeking, outside right click,
  held presses, replacement notifications and Win32 binding reuse.
- Linux: 3974 passed, 1 skipped (PySide6). The previous 5450 model frames
  matched for eyes, text and music.
- Windows: 3976 passed in 9.74 s. User confirmed live operation.

## Island edge geometry (2f76ec9, checked live)

- Reuse immutable caps and normalized samples for up to eight sizes per cache.
  The outline and its delayed light line share the spectrum level at each x.
  Each result still owns its mutable point lists. No QML or frame rate changes.
- Ten regression cases cover scalar reference geometry, fractional sizes,
  phase lag, cap reuse and mutable output isolation. Linux: 3984 passed,
  1 skipped (PySide6). Exact match with 21620c7 for 5000 varied geometry
  inputs and 1200 model frames.
- Local Linux CPU microbenchmark of edge_geometry, 150 x 34 px, 10 bands,
  8 alternating runs of 450 frames per version per mode. Median microseconds
  per call before/after: wave 81.96/33.01, smooth 315.30/148.20,
  contour 217.57/101.28, pulse 80.94/33.69, bars 44.24/32.11.
  These measurements exclude Qt painting and GPU work.
- Windows: 3986 passed in 9.14 s. User confirmed live operation.

## Windows resource probe (a003d76, checked live)

- Start Friday via the desktop shortcut or python -m friday.voice. Run
  python -m friday.resource_probe in another terminal. No new dependencies.
  Press Enter for each stage: idle, music, expanded player and a voice turn.
- The standalone probe uses Windows CIM via PowerShell. It groups the main
  Python process, Qt island and descendant WebView2 processes. CPU is a
  fraction of machine capacity. Summed working sets may count shared pages
  more than once. GPU is the busiest observed engine, with missing counters
  reported as unavailable. Sampled peaks can miss short spikes.
- Only aggregate results go into data/probes/resources_*.txt (gitignored).
  No instrumentation runs during normal use.
- Linux: 3991 passed, 2 skipped (PySide6 and Windows CIM integration).
- Windows: 3994 tests passed in 18.03 s. The four scenarios confirmed that
  the island is the largest idle CPU and GPU contributor. WebView2 also
  becomes active during playback. The original report stays local.

## Island player bindings (14ff043, checked live)

- Split controls, progress and clocks out of the per-frame wave signal.
  Skip these updates while hidden, refresh before the first visible frame
  and keep updating through the closing fade. Title and cover signals,
  QML and frame rate are unchanged.
- Linux: 3996 passed, 2 skipped (PySide6 and Windows CIM). A 1200-frame
  hidden playback simulation produced no control, progress or clock signals.
  Visible values matched the model through opening and closing.
- Windows: 3999 passed in 28.38 s. The user confirmed live operation.
  With the window minimized throughout, WebView2 was nearly idle. Island
  CPU was slightly lower in all four cases, but idle GPU readings varied.

## Island body bindings (1d4552e, Windows tests and probe)

- Separate size and appearance signals from the wave clock. Coalesce style
  commands within a frame. Keep fades, animated contours, antialiasing and
  frame timing intact. Defer native backdrop import to the window entry point.
- Linux with Qt offscreen: 4003 passed, Windows CIM skipped. Over 165 idle
  frames with QML loaded, combined model reads of body_w, body_h, text_color,
  gloss_opacity, rim_color, body_top, body_bottom and veil_color dropped
  from 6435 to 825. This does not measure Windows CPU or GPU savings.
- Windows: 4004 passed in 23.43 s. With the main window minimized,
  island CPU fell in the player scenario. GPU results were mixed. A single
  pair of short runs cannot establish a consistent performance gain.

## Resource probe instructions

- Clarified that the main window stays minimized across all four stages.
  Only the island player panel expands for the third stage. Close that panel
  before the voice turn. No changes to sampling or the assistant runtime.

## Compact island rendering surfaces

- Use two fixed heights for the body Canvas and both multisampled Shape layers
  at integer display scales. Keep 64 logical pixels while the body, music edge
  and rim fit, otherwise use the full height. Keep the native window, frame
  clock, geometry and 4x sampling unchanged.
- Fractional scaling changed edge pixels in software rendering, so retain
  full surfaces there. Compared 247 paired frames per scale (100%, 125%,
  150%, 175%, 200%) including expansion and collapse with the animation clock
  stepped manually. All final pairs matched in Qt offscreen software rendering.
- Linux: 4006 passed, 1 Windows CIM test skipped. Windows visual check and
  resource probe pending. Reduced surface area does not measure GPU savings.

## Compact island width at 125% scaling

- Windows on c6b46b9: 4007 passed in 12.29 s, live check OK at 125%.
  Baseline average island CPU/GPU percentages in probe order were
  2.38/12.6, 2.56/12.8, 3.56/5.8 and 2.53/8.8.
- At 125% trim 224 logical pixels per side (280 physical) while the body
  fits with both flares and rim. Keep full height and preserve noise coordinates.
  Surface width switches between 212 and 660. Frame clock and MSAA unchanged.
- Linux: 4008 passed, one Windows CIM test skipped. Qt software rendering
  matched c6b46b9 for 247 frame pairs at each of 100/125/150/175/200% and
  300 more at 125% with matte noise and all five edge modes. Windows GPU
  performance and visual behavior still need a live check.

## Canvas gradient reuse

- Windows on f52e716: 4009 passed in 13.26 s, live check OK. Average
  island CPU/GPU percentages in probe order: 2.08/10.3, 2.44/9.3,
  3.69/5.3 and 2.51/7.5. Short samples are not a controlled benchmark.
- Bind body and gloss gradients to the Canvas context, height and appearance.
  Read each outline point once. Keep the animated path and veil on every paint.
- Linux: 4009 passed, one Windows CIM test skipped. Software rendering matched
  f52e716 for 1235 paired frames across five scales and 300 music frames.
  In a separate instrumented 125% run all 344 pairs matched. Over 165 steady
  paints each, gradient creations fell from 165 to zero for matte and 330
  to zero for glossy glass after warm-up. Windows performance pending.

## Silero WAV conversion

- Windows on 189e6cf: 4010 passed in 12.98 s and live check OK. Idle
  working sets: main 1612 MiB, WebView2 421 MiB, island 144 MiB.
- Voice startup shares one STT instance and one selected TTS engine.
  Keep both warm. Read the CPU tensor via a detached NumPy view and convert
  to PCM in blocks of 16384 samples without full Python float and int lists.
- Synthetic mono float32 at 48 kHz: byte-identical WAV at 1, 5 and 10 seconds.
  For 10 seconds, tracemalloc peak during conversion dropped from 40.54 to
  1.23 MiB excluding the input. This measures neither model memory nor idle RSS.
- Linux: 4012 passed, one Windows CIM test skipped. CPU tensor interface
  tested with a double, no local torch. Check real Silero playback on Windows.

## Shared Russian morphology

- User confirmed live playback on 16baa21. No local Windows test count reported.
- Weather and speech now use one lazily initialized Russian MorphAnalyzer
  per process. Keep the existing parse caches and inflection rules. A failed
  initialization can be retried. No changes to the voice model warm-up.
- Three fresh Linux processes per version, pymorphy3 2.0.6, weather parse
  followed by a speech noun parse. Final isolated RSS fell from 58.73-58.74
  to 38.76-38.92 MiB. This is not a full Windows app measurement. Both
  consumers must have used the analyzer for the duplicate savings to apply.
- Linux: 4015 passed, one Windows CIM test skipped. Check weather and spoken
  counts on Windows, then measure idle memory after those commands.

## WebView2 memory target

- Windows on 7d66105: 4016 passed in 13.79 s, live check OK. Minimized
  idle working sets: main 1501.67 MiB, island 147.58 MiB, WebView2 392.13 MiB.
- On the WinForms thread switch CoreWebView2.MemoryUsageTargetLevel to Low
  while minimized or hidden and Normal when visible again. Keep the page,
  JS bridge, island and voice running. Unsupported runtimes retain defaults.
  Check data/friday.log for WebView2 memory target transitions.
- Linux: 4018 passed, one Windows CIM test skipped. Form events tested with
  doubles. Real WebView2 support, memory effect and restore latency need a
  desktop check. This policy does not guarantee a smaller working set.

## Sequential startup memory diagnostic

- Windows on aaca7d7: 4019 passed in 12.13 s. Low/Normal confirmed and
  restore responsive. Minimized idle WebView2 working set 111.13 MiB vs
  392.13 MiB previously. Main process idle working set 1610.45 MiB.
- Close Friday before running python -m friday.startup_memory. The probe
  imports the main modules and loads voice components serially, keeping both
  models alive. No window, live microphone, playback or changes to normal startup.
  Reports in data/probes/startup_*.txt include process working set and private
  commit. Deltas depend on import order and shared dependencies. They are
  neither VRAM nor exact model sizes. No WebView2 child processes are included.
- Linux: 4022 passed, two Windows tests skipped. Windows counters covered
  by CI. Real model load and attribution require the user's desktop report.

## Repeat voice memory measurements

- Windows on 9d982c6: 4024 passed in 13.65 s. Serial diagnostic finished
  at 1501.43 MiB working set and 4990.62 MiB private commit after Whisper.
- With Friday closed run python -m friday.startup_memory --repeat 6.
  Reuse the loaded models. Repeat a fixed phrase, decode the last WAV once
  in memory and transcribe it repeatedly. Edge mode uses silence instead.
  Check after Python GC and a 10 s pause per series. Optional dedicated GPU
  counter covers only this process. Missing data stays unavailable. Snapshots
  are not peaks. Python GC does not force native model caches to unload.
- Linux: 4027 passed, two Windows tests skipped. Real GPU counter availability
  and model stability need a Windows report. Normal startup unchanged.

## Isolated CPU Silero comparison

- Windows on 820038a: 4029 passed in 12.62 s. Working set plateaued at
  1528.80 MiB after six syntheses and 1556.09 MiB after six transcriptions.
  Dedicated GPU usage stayed at 2231.54 MiB after Whisper warm-up.
- With Friday closed run python -m friday.silero_memory. Each child loads
  Silero alone. Compare default, inference mode, requested oneDNN cache
  limit 32, both, then repeat default. Compare nine WAV outputs by digest,
  median series time and working set after 10 s. No audio saved. The cache
  setting may be ignored by some builds. Do not infer equality from timing.
- Linux: 4032 passed, two Windows tests skipped. No real torch or Silero
  here. Await Windows data before changing any production setting.

## Whisper precision and warm-up comparison

- Windows on 4d403d2: 4034 passed in 12.33 s. All Silero variants matched
  9/9 test WAVs. Idle working sets within the control range (696.8 to
  700.07 MiB). Keep existing Silero defaults.
- With Friday closed run python -m friday.whisper_memory. Generate fixed
  synthetic clips once in a separate process, then reuse the temporary
  archive across six CUDA trials, including two float16 silence controls.
  Report first latency, short and long medians, normalized word errors and
  exact matches. Current VAD path used for all commands. Unsupported compute
  types are skipped. Compare memory snapshots, process peak working set and
  post-idle usage. GPU readings are point samples. No production changes.
- Linux: 4043 passed, two Windows tests skipped. Trial pipeline tested with
  model doubles. Real timings, memory and synthetic accuracy pending Windows.
  Confirm real microphone behavior separately before changing STT defaults.

## Whisper microphone comparison

- Windows on cac2fb6: 4045 passed in 13.16 s. All synthetic trials had
  21/24 exact and 1.75% WER, with misses on prompt 5. Dedicated GPU
  readings after warm-up were 2231.54 MiB for float16 and 1175.53 MiB
  for int8_float16. The latter used more host RAM. Defaults unchanged.
- Close Friday and run python -m friday.whisper_mic. Enter starts a timed
  take, Enter accepts, 1 then Enter repeats. Record one speech primer,
  one first command and eight test phrases. Feed identical accepted clips
  through stdin to separate CUDA workers. No recordings or transcripts saved.
  Compare float16/silence and int8_float16/speech. Three repeats of each
  clip are not independent utterances. Check paired misses and first command.
- Linux: 4052 passed, two Windows tests skipped. Simulated microphone and
  model with real child pipes. Await the Windows whisper_mic_*.txt report.

## Blind Silero listening test

- Windows on 039ed62: 4054 passed in 12.74 s. Microphone controls were
  7/8 vs 6/8 consistently exact. Leave recognition and its UI alone.
- Run python -m friday.silero_listen with Friday closed. Separate CPU
  processes use the same text normalization, kseniya and 48 kHz. Use a fresh
  catalog in the temporary audio folder. Eight pairs, balanced random order,
  1/2 for preference, 0 for ties and Enter to replay. Report in data/probes.
  Production remains v5_ru. Evaluate preferences before considering changes.
- Linux: 4059 passed, two Windows tests skipped. Actual Silero 0.5.5 and
  PyTorch 2.8 CPU rendered both versions twice in opposite order. Sums of
  per-phrase median times for v5_ru were 575 and 561 ms, vs 1766 and 664 ms
  for v5_6_ru. Timings varied. No Windows playback test here.

## Diagnose candidate Silero loading

- On Windows v5_ru rendered twice, v5_6_ru returned RuntimeError twice.
  The original reports lost the cause. Cache corruption is unconfirmed.
- Only the listening probe uses the verified candidate package. Reuse an
  exact SHA-256 match or fetch a separate official copy under data/probes.
  Leave the installed cache and application settings alone. Open the model
  through a binary stream, use UTF-8 workers and record versions, stage,
  underlying exception type and a short redacted diagnostic on failure.
- Linux: 4065 passed, two Windows tests skipped. Real PyTorch 2.15.0+cpu
  rendered all eight phrases using the existing package and again after
  simulating a truncated cache and downloading a separate verified copy.
  Native Windows reproduction and listening results pending.

## Local GigaAM v4 RNNT vs Whisper microphone probe

- Silero listening succeeded on Windows after c04f125. The user found the
  differences small. Keep v5_ru (4 wins vs 1, 3 ties). Edge had frequent
  NoAudioReceived failures at stage 12. Skip paid TTS.
- Close Friday. From the project root, with the usual venv active, run
  `python -m venv data/gigaam-env`, then
  `data\gigaam-env\Scripts\python.exe -m pip install -r requirements-gigaam.txt`.
  Run `python -m friday.gigaam_mic` from the usual venv. The separate
  interpreter keeps CUDA Torch out of the CPU Silero environment.
- Before recording, check GigaAM on silence in a disposable process.
  Use the same ten in-memory takes for both GPU workers, warm up on
  speech, score the first command separately and repeat eight recordings
  three times. Report WER, mismatches, latency and memory under data/probes.
  Whisper keeps its VAD. GigaAM decodes both heads and scores E2E without
  external VAD. No recordings or transcripts are written by the probe.
- Linux: 4074 passed, 2 Windows-only skips. Real v4_rnnt with Torch 2.8
  on CPU returned empty text for silence and matched all ten Silero clips
  after normalization. Windows CUDA and live voice results pending.

## Live GigaAM v4 recognition

- Windows microphone probe on fccd441, eight recordings repeated three times.
  GigaAM vs FP16 Whisper WER 1.75% vs 3.51%, short medians 49 vs 295 ms,
  long 97 vs 352 ms. GigaAM warm-up took 17.6 s, working set 2564 MiB.
- STT_ENGINE=auto uses the isolated interpreter and cached v4 RNNT files
  when present. Force whisper for the original FP16 path. Force gigaam to
  try first download (prefer the probe for slow downloads). Startup waits
  in the assistant thread, with a 90 s deadline. A worker error or 10 s
  request timeout switches to Whisper for the rest of the session and
  retries the current audio. No transcripts or audio saved by the worker.
- Linux 4085 passed, 2 Windows skips. Real CPU GigaAM through the pipe
  matched nine synthetic clips after normalization. Check live on Windows.

## Warm the live GigaAM decoder on speech

- Windows voice activation succeeded three times. Recognition took 3422,
  547 and 63 ms after silence-only startup. Cause unconfirmed.
- Before ready, feed GigaAM a local Silero phrase in memory when available.
  No microphone, playback or command dispatch. If synthesis is unavailable
  keep the silence warm-up. Log elapsed recognition time and nonempty flag.
- Linux 4089 passed, two Windows skips. Real CPU pipe matched nine generated
  clips after speech warm-up. Check startup and first three calls on CUDA.

## Live E2E-only recognition and timing

- Windows voice activation at a distance with background noise on d9a700a:
  three commands detected, 531/343/531 ms, speech warm-up 765 ms. No
  evidence isolating noise as a cause. Keep segmentation thresholds.
- The live worker now decodes only the E2E head on the pinned GigaAM,
  retaining the public dual decoder for compatibility and the original probe.
  model_ms includes GPU synchronization. overhead_ms covers the rest of
  the worker request. idle_ms is time since the previous recognition ended,
  including capture. queue_ms reports waits of at least 1 ms before STT.
- CPU A/B, identical text on ten Silero clips, median over nine post-warm
  clips 409 vs 226 ms in one run. No CUDA speed claim. Linux 4092 passed,
  two Windows skips. Next compare the same commands near and after idle.

## GigaAM latency probe

- Windows c0d6919: seven wake events, model 44.9–532.6 ms, overhead
  0.8–1.3 ms. First three short lengths were slow, two similar lengths
  then fast, two more slow. Longest idle preceded a fast call. Exact
  sample counts unknown. No conclusion about noise or GPU power states.
- Close Friday, run python -m friday.gigaam_latency from the main venv.
  Same local synthetic phrase, trailing silence only, native vs prewarmed
  three seconds, then 10 s, 30 s and immediate repeats. Synchronized
  wall times separate input, forward pass and decode in the probe only.
  Compare first vs repeated lengths. Agreement is not word accuracy.
- Linux 4096 passed, two Windows skips. Real CPU smoke with sleeps and
  CUDA synchronization stubbed matched 17/17. No live changes. Await
  data/probes/latency_*.txt from the laptop before choosing any padding.
