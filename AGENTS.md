# Working on DnD Board

For ongoing gameplay work, start with [docs/HANDOFF.md](docs/HANDOFF.md) for the current batch and next task. Read DESIGN.md for rules contracts and docs/ROADMAP.md for scope. Check docs/decisions before changing behavior. Use the [source hierarchy](coverage/README.md#sources) to verify published rules. Base rule audits on official publications. Keep personal preferences local.

- Inspect the working tree first. Keep existing work and generated party data out of unrelated commits.
- For every new player-facing action, evaluate quick-bar discoverability, targeting, DM approval and shared resolution. Implement quick-bar support where appropriate. Document any intentional exclusions and why. See [decision 035](docs/decisions/035-action-declarations.md).
- Follow coverage/README.md for content batches. Freeze source scope before claiming coverage. Enumerate each rule and exception, implement gaps, and test success, denial and relevant persistence paths. Use the three separate roles in coverage/README.md. Give the source auditor a fresh context with only the scope and source references. Require independent review before sign-off.
- Run npm run audit -- --phase N before closing a gameplay phase. Resolve every incomplete or unverified requirement. Treat campaign scenarios as integration tests only. Keep later phases on hold while dependencies are open.
- Use Poetry for Python 3.11 and npm for the React client. Run targeted pytest files, npm run check for TypeScript and npm run test:e2e for browser flows. CI runs the backend suite and frontend build.
- For changes to saved gameplay state, follow the [failed checkpoint tests](coverage/README.md#failed-checkpoint-tests). Include these cases in independent review.
- Use temporary campaign data for tests. The development sandbox resets on launch.
- Record changes to shared assumptions in docs/decisions. Keep enduring rules in DESIGN.md and implementation details near their tests.
- Commit phase work to `dev`. Before pushing, inspect `git log --oneline origin/dev..HEAD` for earlier local work. Push the authorized batch to `origin/dev`, compare `git rev-parse HEAD` with `git ls-remote origin refs/heads/dev`, and check CI for that exact commit. Report the commit, remote status and CI result separately. If delivery is blocked, record what remains local and why in docs/HANDOFF.md.
- Review the dev-to-main diff and CI at each phase boundary before merging.
- Use a pull request for dev-to-main merges. The repository requires PRs even when the account can bypass the rule.
- Run npm run test:campaign at phase boundaries. Follow coverage/README.md for representative scenarios and alternate outcomes.

## When to involve the user

Resolve routine implementation choices using the pinned sources and accepted decisions. Tell the user promptly when an unresolved choice could change the game’s direction, such as adopting a house rule, shifting authority between the DM and players, enforcing map geometry, or breaking campaign compatibility. Explain the tradeoff briefly and recommend a path.

For a reversible choice, proceed with a documented assumption and flag it in the final update. If the choice is hard to undo or conflicts with an accepted design decision, ask before committing to that path and continue independent work. Carry unanswered questions and provisional assumptions into [docs/HANDOFF.md](docs/HANDOFF.md) so the next agent can distinguish them from accepted decisions.
