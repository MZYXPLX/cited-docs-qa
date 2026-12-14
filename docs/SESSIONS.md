# Sessions

One entry per working session, newest first. Workers add theirs on their branch at the end of each session.

## 14 Dec 2026: S1 step 4, worker

- **Did:** the Settings screen at `/settings`: Answering (model, "I don't know" threshold, passages retrieved, with unsaved and saved states), Access as a preview (groups and members, what each group can see, "view as" one person) and Connections (Slack, help-centre sitemap, service keys as set or not set). New data layer calls `getAnswerSettings`, `saveAnswerSettings`, `getAccess`, `getSearchableDocuments`, `getConnections` (mock in `lib/api/mocks/settings.ts`, stubs in `http.ts`). Added `app/not-found.tsx` and `app/error.tsx`, sharing `components/shell/page-message.tsx`; deleted the now unused `coming-later.tsx`. No new dependencies. `lint`, `typecheck` and `build` pass.
- **Fixed in the final pass:** every time is now seconds to two places (the trace stages were in ms, question times had one place); "Retrieved chunks" on a trace is now "Retrieved passages"; the sample data line sits under the introduction on every screen; the skip link works after moving between pages (hidden pages kept a second `#content`); scrolled or focused items no longer hide behind the sticky header.
- **Checked in the browser:** all five screens at 1280 px and 390 px, light and dark; no sideways scroll at 390 px; the nav fits; one `h1` per page and headings in order; Settings controls by keyboard, saving, "view as", a help-centre sync showing up in Access and Connections; the not-found and error pages (error page with a planted error, "Try again" pressed, then removed). No console errors from the app apart from that planted error and the expected 404. Screenshots: `s1-step4-*.jpg` in the shared notes folder.
- **Left:** PM review.
- **Stopped at:** branch `s1-settings`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - The threshold is shown as 0 to 1 (sample default 0.35). The real score scale is for M2 to decide. Sample default for passages retrieved is 5, matching the top 5 the Evaluation screen talks about.
  - Saving changes nothing else in the preview, and the screen says so.
  - Access is read only. A document no group has been given, such as a new upload, is visible to nobody ("No group yet"). M4 should confirm that default.
  - Groups, people and access rules are invented. The sample keys show Anthropic and Voyage as set and the two Slack tokens as not set, although no real keys exist yet.
  - No "Connect Slack" button, because nothing could happen; the card says connecting is not available yet.
  - "View as" asks the data layer which documents a person can search, so the real filter stays in the database query.

## 14 Dec 2026: S1 step 3, worker

- **Did:** the Evaluation screen at `/evaluation` (run history that doubles as the run picker, six score cards with the change since the previous run, per-question table or list with a failures filter, type filter and search, and a detail panel with expected and actual answer, retrieved passages and the judge's reason) and the Traces screen at `/traces` (period picker, p50, p95, average and total cost, question count, SVG latency chart with a table view, question list with channel and outcome filters, and a detail panel with a stage waterfall and retrieved chunk ids). New data layer calls `listEvalRuns`, `getEvalRun`, `getEvalQuestion`, `getTraceSummary`, `listTraces`, `getTrace` (mocks in `lib/api/mocks/evals.ts`, `traces.ts` and `models.ts`, stubs in `http.ts`). No new dependencies. `lint`, `typecheck` and `build` pass.
- **Checked in the browser:** 1280 px and 390 px, light and dark: both screens, both detail panels (Escape closes them and focus returns) and the filters; no sideways scroll at 390 px; no console errors while the server ran. Run picker, search, empty result, trace periods, "Show 25 more" and the chart's hover, arrow keys and table view work. Ask and the Documents search still work. Chart colours pass the contrast and ordering check in both themes. Screenshots: `s1-step3-*.jpg` in the shared notes folder.
- **Left:** PM review.
- **Stopped at:** branch `s1-evaluation`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - All sample costs now come from token counts and one price table (`mocks/models.ts`: `claude-haiku-5-5` $0.10 in and $0.50 out, `claude-sonnet-5-5` $2 and $10, `voyage-4` $0.06, per million tokens). Ask's sample costs fell about tenfold and show five decimals. Check these prices before they appear anywhere as fact.
  - The judge is assumed to cost $0.005 per answered question in a run's cost.
  - Added beyond the brief: the run history has a "what changed" note for each run, and both the chart and the history can be read as tables.
  - Answer accuracy counts answerable questions only; citation match counts answers that were given. "Refused correctly" shows "n/a" for an answerable question that was answered.
  - Sample "today" is fixed at 14 Dec 2026 and the default period is 7 days. 27 Nov is a slow day, so the 30-day chart has something to show.
  - When the panel is open or the space is narrow, the tables drop columns before they turn into lists.
  - New shared pieces: `components/shell/stats.tsx`, `segmented.tsx`, tokens `--chart-second` and `--container-board`. `plain` moved to `components/documents/format.ts`.

## 14 Dec 2026: S1 step 2, worker

- **Did:** the Documents screen at `/documents`: library (table, or a list when narrow) with search, kind filter and sort, empty and no-match states, drag-and-drop and button upload with per-file progress, retry and dismiss, help-centre source with "Sync now", and a detail panel with metadata and first passages. New data layer calls `listDocuments`, `getFirstChunks`, `uploadDocuments`, `getSource`, `syncSource` (mocks in `lib/api/mocks/library.ts`, stubs in `http.ts`). `devIndicators: false`. `lint`, `typecheck` and `build` pass.
- **Checked in the browser:** 1280 px and 390 px, light and dark: upload with progress and failures, retry, sync adding a page that goes from processing to ready, detail panel (Escape closes it and focus returns), sort, filter, search, the empty library (emptied by a temporary line, since removed), no sideways scroll, no console errors while the server ran. The Ask source panel still opens, highlights and returns focus. Files were sent with scripted drop and change events, not the system file chooser. Screenshots: `s1-step2-*.jpg` in the shared notes folder.
- **Left:** PM review.
- **Stopped at:** branch `s1-documents`, not committed. Next step: PM review.
- **For the PM, choices to review:**
  - The dialog shell of the source panel moved to `components/shell/side-panel.tsx`, so both panels share it.
  - The column the step calls "chunks" is labelled "Passages", the word the Ask screen already uses.
  - A fourth kind, `html`, for uploaded HTML files; "help page" stays for pages from the sitemap.
  - In the mock, a PDF with "scan" in its name fails as a scanned PDF, and retrying it fails again. The screen says so under the drop zone. A file of another type is refused with no retry.
  - A file that fails to upload is listed under Uploads only, not added to the library. The one failed row in the library is a help page that returned "page not found".
  - The library has 11 invented documents. Ask now lists the 10 that are ready, so both screens agree.
  - Default sort is newest sync first, so new uploads appear at the top.
  - When the panel is open or the space is narrow, the table drops Kind, Length and Passages before it turns into a list.
  - New tokens: `--danger` (failures only) and `--container-library`.
  - No "Open document" button in the detail panel; the one on the source panel still does nothing.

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
