# Sessions

One entry per working session, newest first. Workers add theirs on their branch at the end of each session.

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
