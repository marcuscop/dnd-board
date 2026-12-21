# Working on DnD Board

Read DESIGN.md for rules contracts and docs/ROADMAP.md for scope. Check docs/decisions before changing behavior. Keep personal preferences local.

- Inspect the working tree first. Keep existing work and generated party data out of unrelated commits.
- Follow coverage/README.md for content batches. Add focused tests for shared mechanics and representative interactions.
- Use Poetry for Python 3.11 and npm for the React client. Run targeted pytest files, npm run check for TypeScript and npm run test:e2e for browser flows. CI runs the backend suite and frontend build.
- Use temporary campaign data for tests. The development sandbox resets on launch.
- Record changes to shared assumptions in docs/decisions. Keep enduring rules in DESIGN.md and implementation details near their tests.
- Commit phase work to dev. Review the dev-to-main diff and CI at each phase boundary before merging.
- Use a pull request for dev-to-main merges. The repository requires PRs even when the account can bypass the rule.
- Run npm run test:campaign at phase boundaries. Follow coverage/README.md for representative scenarios and alternate outcomes.
