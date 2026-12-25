# Working on DnD Board

For ongoing gameplay work, start with [docs/HANDOFF.md](docs/HANDOFF.md) for the current batch and next task. Read DESIGN.md for rules contracts and docs/ROADMAP.md for scope. Check docs/decisions before changing behavior. Use the [source hierarchy](coverage/README.md#sources) to verify published rules. Base rule audits on official publications. Keep personal preferences local.

- Inspect the working tree first. Keep existing work and generated party data out of unrelated commits.
- For every new player-facing action, evaluate quick-bar discoverability, targeting, DM approval and shared resolution. Implement quick-bar support where appropriate. Document any intentional exclusions and why. See [decision 035](docs/decisions/035-action-declarations.md).
- Follow coverage/README.md for content batches. Freeze source scope before claiming coverage. Enumerate each rule and exception, implement gaps, and test success, denial and relevant persistence paths. Use the three separate roles in coverage/README.md. Give the source auditor a fresh context with only the scope and source references. Require independent review before sign-off.
- Run npm run audit -- --phase N before closing a gameplay phase. Resolve every incomplete or unverified requirement. Treat campaign scenarios as integration tests only. Keep later phases on hold while dependencies are open.
- Use Poetry for Python 3.11 and npm for the React client. Use targeted pytest files and `npm run check` during development. Run `npm run test:local` for each completed batch. It runs the same checks as .github/workflows/ci.yml, including the signed audit, The Hollow Keep, full pytest suite, frontend build and Chromium flows. Keep the local checks in sync with CI. Investigate failures before signing off.
- For changes to saved gameplay state, follow the [failed checkpoint tests](coverage/README.md#failed-checkpoint-tests). Include these cases in independent review.
- Use temporary campaign data for tests. The development sandbox resets on launch.
- Record changes to shared assumptions in docs/decisions. Add or update the link and status in [the decision index](docs/decisions/README.md) in the same commit whenever a decision is added, renamed, superseded or changes status. Keep enduring rules in DESIGN.md and implementation details near their tests.
- After each reviewed batch passes local checks, commit to `dev`. Inspect `git log --oneline origin/dev..HEAD` for earlier local work, push the authorized commits to `origin/dev` and compare `git rev-parse HEAD` with `git ls-remote origin refs/heads/dev`. Report local results, the commit, remote verification and CI status separately. If delivery is blocked, preserve the commits, record what remains local and why in docs/HANDOFF.md, and retry when connected.
- Continue development immediately after pushing. Do not wait for CI between batches. Check previous `dev` runs at session start, at batch boundaries and periodically during longer work. Match results to commit SHAs. Investigate failures promptly, fix regressions and verify the fixes. Carry unresolved failures or outstanding runs into the next session.
- At each phase boundary, complete the phase audit and review the full dev-to-main diff. Require passing CI for the exact `dev` commit being merged and passing PR checks before merging into `main`.
- Use a pull request for dev-to-main merges. The repository requires PRs even when the account can bypass the rule.
- At phase boundaries, review the campaign evidence from the local run against coverage/README.md for representative scenarios and alternate outcomes.

## When to involve the user

Resolve routine implementation choices using the pinned sources and accepted decisions. Tell the user promptly when an unresolved choice could change the game’s direction, such as adopting a house rule, shifting authority between the DM and players, enforcing map geometry, or breaking campaign compatibility. Explain the tradeoff briefly and recommend a path.

For a reversible choice, proceed with a documented assumption and flag it in the final update. If the choice is hard to undo or conflicts with an accepted design decision, ask before committing to that path and continue independent work. Carry unanswered questions and provisional assumptions into [docs/HANDOFF.md](docs/HANDOFF.md) so the next agent can distinguish them from accepted decisions.
