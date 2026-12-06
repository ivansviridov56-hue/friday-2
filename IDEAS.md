# Ideas backlog

Not planned, not chosen. The user looked at these on 2026-12-06 and picked none for now.
Ask before starting any of them (CLAUDE.md rule 1). Suggested first picks are marked with (*).

## Voice features
- Timers, alarms, reminders ("remind me in 20 minutes"), countdown shown on the island (*)
- Windows control by voice: volume, brightness, minimize all, open a program, lock, do-not-disturb (*)
- Voice notes with search ("what did I note about ...") stored locally, never committed
- Dictation: hold X2, speak, the text is pasted into the active window
- Barge-in: "stop" / "wait" while she speaks and she goes quiet

## Music
- "What is playing?", add to favourites, like the current track, "the previous album of this artist"
- Sleep timer: stop the music after N minutes with a fade-out
- Context picks: "something for work", "for rain", "like yesterday evening"
- Auto-duck the music during Discord / Telegram calls, restore afterwards
- Like the current track with one word ("огонь")

## Vision and context
- Window or area screenshot instead of the whole screen (already in PROGRESS Next)
- Ask about the clipboard: translate, explain an error
- Read the selected text aloud
- Drop a file on the island: "what is this file?" (short description of text, PDF, image)
- Screenshot by command: save to a folder and copy to the clipboard

## Island and UI
- Island notifications: timers, messages, finished downloads
- Mini widgets in the open panel: time, weather, nearest timer
- Mood by time of day and events (morning bright, night sleepy, "missed you" after long silence); the 25 eye emotions already exist, only the trigger logic is missing (*)
- Eyes react to music genre or track; short "singing along" mode on the chorus (lyrics exist)
- Quick note through the island: hotkey, one line, gone
- System load on the island (CPU / GPU / temperature as edge or eye colour)
- Pomodoro: focus and break on the island, eyes get tired near the end
- Profiles (work / evening / game): theme, volume, island behaviour
- "She is busy" indicator with a skip button for long answers
- Hotkeys for everything: pause, "do not listen", quiet mode (island hotkey exists)

## Personality
- Whisper mode: quiet answers when the user speaks quietly (night)
- Easter eggs for "goodnight", "are you there?", "are you asleep?"
- Several Silero voices by mood or profile, switchable by voice

## Conversation
- Companion mode: a long topic dialogue without the wake word, leaves itself after a few minutes of silence
- Clarifying questions when a command is ambiguous ("Queen": album, playlist, artist?)
- "Cancel", "repeat the last", "say it again shorter" (*)
- Long-term memory about the user (genres, name, habits), local, with "forget this"

## Knowledge
- Weather, currency rates, news by voice: short spoken answer, the rest as text on the island
- Calculator and converter ("18 % of 4300", "200 dollars in rubles")
- Search files on the computer by voice ("find my March contract")

## Workspace
- Scenes: "work mode" closes distractions, starts music, quiet theme; "cinema mode" dims, adjusts volume, hides the island (*)
- Window layout by voice ("browser left, editor right"); switch to a window by name
- Game mode: a fullscreen game hides the island and window, X2 and spoken answers keep working (*)

## Audio
- Switch the output device by voice ("sound to the headphones")
- Music equalizer by voice if the system allows it
- Stronger echo protection: she must not take her own voice or the music for a command
- Own wake word chosen in the settings

## Privacy and control
- "Do not listen" button: hotkey and tray icon, turns off the microphone and the wake word, clear indicator on the island (*)
- Local, switchable, auto-cleaned log of what she heard (for tuning; never in git)

## Settings
- Export / import settings as one file
- Microphone and voice test button in the settings
- Diagnostics screen: microphone, model, voice, music, green / red indicators

## Project
- Voice project status: "what about the tests?", "which branch?" (runs pytest / git status)
- Silent pytest after `git pull`, result shown by the island eyes
- Tests with real Whisper slips (file of typical distortions, the command must still work)
- Quality metrics: answer time, share of unrecognized commands, shown in diagnostics
- One-click launcher or installer for Windows, autostart with the system
- Auto-update through `git pull` with a tray button
- Screenshots and GIFs in README; a "how to add your own command" section (command_chain.py)
- Mobile remote: a small local web page for music and commands over Wi-Fi

## Small games
- Voice games: "guess the song" from the user's library, riddles, cities
- Quiet mode for N minutes: text only on the island, no spoken answers

## Speed
- Shorter spoken answers (screen descriptions take 17-45 s; the user left it as is for now)
