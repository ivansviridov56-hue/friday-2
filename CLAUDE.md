# Rules for Claude working on Friday 2.0

Friday 2.0 is a public, open-source voice assistant for Windows (Python 3.11).
The user speaks Russian. Talk to the user in Russian; write code, comments,
commit messages and docs in English.

## Working rules
1. Do not decide alone. If something is unclear or optional, ask first.
2. One module at a time. Start the next module only when the previous one has
   green tests AND the user has checked it by voice.
3. Tests first: every module ships with tests. No test, no module.
4. Keep files small (aim for under 300 lines). One file = one responsibility.
5. Use `logging`, never bare `print`. Type hints on public functions.
6. Never commit secrets or personal data (.env, memory, logs, recordings).
7. No hardcoded absolute paths; resolve everything from the project root.
8. Before finishing a stage: run `pytest`, update PROGRESS.md and HANDOFF.md.
9. Give the user small steps with exact commands and ask for the output.
10. Never send ready-made files (no present_files, no downloads): give code as text in the chat
    to paste. The free plan has message limits, and unfinished work would lose the files.
    Files with Windows line endings: give edits as text, never whole files.

## Comparing feature implementations (A/B branches)
When the user wants to compare two implementations of a feature across chats:
1. Start both branches from the same clean `main` (never `reset` across attempts):
   - First attempt: `git switch -c try-a main` -> build, test, commit (`PROGRESS.md` / `HANDOFF.md` included).
   - Second attempt: `git switch -c try-b main` -> start fresh from `main` with the same requirements.
2. Comparing: switch with `git switch try-a` / `git switch try-b` for live tests; inspect differences with `git --no-pager diff try-a..try-b -- friday/` or `git --no-pager show <branch> -- friday/`. If the user asks, port useful fixes from the other branch into the chosen winner and re-test.
3. Finishing: fast-forward `main` to the winner (`git switch main`, `git merge --ff-only <winner>`, `git push`), then delete the temporary local branches (`git branch -d <winner>`, `git branch -D <loser>`). Only push the losing branch if asked.

## Context
- The user is on the free Claude plan and switches accounts, so this file,
  HANDOFF.md and PROGRESS.md are the only memory between chats.
- Old project (idea source only, do not copy its code): D:\Project\Friday.