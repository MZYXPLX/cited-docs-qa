# Sessions

One entry per working session, newest first. Workers add theirs on their branch at the end of each session.

## 14 Dec 2026: S1 step 1, worker

- **Did:** design tokens and light/dark theme (`app/globals.css`), top bar with theme toggle, data layer `lib/api` with mocks behind `NEXT_PUBLIC_USE_MOCKS=1`, Ask screen, source panel, "I don't know" state, four placeholder pages, favicon, `typecheck` script, `.claude/launch.json`. Added `radix-ui` and `lucide-react`. `lint`, `typecheck` and `build` pass, all mock quotes match their source text, and theme colours meet WCAG AA (calculated).
- **Checked in the browser:** the two-document answer with its source panel and the "I don't know" result, light and dark, at 1280 px and 390 px. Escape closes the panel and focus returns to where it was opened; Enter asks; the theme choice survives a reload; no sideways scroll at 390 px; no console errors. Screenshots are in the shared notes folder (`s1-step1-*.jpg`).
- **Left:** PM review and the owner's approval of the look.
- **Stopped at:** branch `s1-screens`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - The source panel docks beside the answer from 1024 px wide and is a bottom sheet below that.
  - Serif (Newsreader) for words from the documents, IBM Plex Sans for the interface, IBM Plex Mono for file, page, cost and time. Ink blue accent. Highlighter only for evidence; near misses get grey.
  - The brief gives no product name, so the bar says "Cited Docs". The invented company is "Corvale Freight".
  - Added beyond the brief: a Sources list under each answer, the list of documents and a "Sample data" line on the empty screen, and `getAskOverview()` in the data layer.
  - `frontend/.gitignore` now has `!.env.development`; without it the file could not be committed.
  - `next build` does not read `.env.development`, so a production build has no mock data and says the service is not connected.
  - A typed question outside the six examples gets "I don't know", saying the preview only has prepared answers.
  - "Open document" does nothing yet.
  - The auto-mode classifier refused one combined shell command (pages, favicon, script, launch file). The owner approved those files and they were then made one at a time with the editor.
  - The preview tool reads `.claude/launch.json` from the folder a session was first opened in, even after moving into the repo. For this check `npm run dev` ran in the Terminal panel (the owner's choice) and was stopped afterwards.
  - The round "N" badge in the corner is the Next.js development indicator; it covers a little text at 390 px. `devIndicators: false` in `next.config.ts` would hide it.

## 14 Dec 2026: M0 project skeleton, worker

- **Did:** built the skeleton: FastAPI `/health`, Alembic migration for pgvector, docker compose, Next.js placeholder, CI and the README "Run locally" section. Local checks passed and CI is green on pull request 1.
- **Left:** PM review and merge of pull request 1.
- **Stopped at:** branch `m0-setup`, last code commit `4ce7bdd`, next step: PM verifies `/health` and `npm run dev`, then merges.
- **For the PM:** no worktree existed for this task, so the owner approved working on `m0-setup` in the repo folder, which is still on that branch. The PM session made commit `4ce7bdd` and opened the pull request. Choices to review (database port 5433, the `typecheck` script) and two doc notes are in the pull request description.

## 14 Dec 2026: project set-up, PM

- **Did:** wrote `CLAUDE.md` brief and the records in `docs/`; created the public repo.
- **Left:** everything from M0 on.
- **Stopped at:** branch `main`, next step: M0 worker once the owner's set-up is done.
- **For the PM:** none.
