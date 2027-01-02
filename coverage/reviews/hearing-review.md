# Hearing and Deafened · 2027-01-01

Compared the [source inventory](hearing-source.md), [decision 145](../../docs/decisions/145-hearing.md), [condition ledger](../conditions.json), [backend cases](../../tests/test_hearing.py), [Help](../../tests/test_check_help.py), [Musician](../../tests/test_inspiration_rest.py) and [browser flow](../../tests/e2e/precipitation.spec.ts).

- hearing145_source identified the distinction between needing sound and using any available cue. The Mimicry examples require hearing for Insight. The declaration therefore applies across ability checks, including skill, tool and travel choices. The ledger tracks ten scoped checks. Source-specific hearing restrictions remain Partial.
- The implementer ran 165 related cases, TypeScript and six Chromium flows. The DM applied Deafened while the player had a hearing-dependent check open in heavy snow. The result showed Failure without a numeric badge. The ordinary passive score still reflected precipitation. Recovery restored hearing, and the next tool proposal carried both sight and hearing requirements. Tested that the one-use DM ruling survives the failed check within its session.
- hearing145_checkpoint verified 33 signed cases, 45 focused cases and six independent probes. Covered failed writes, same-room retry, review state, party and private history across reload and Musician grants with suppression or immunity. Renewed five signatures and checked the dashboard.
- hearing145_review cleared 15 linked cases, 17 dashboard tests and seven independent probes covering DC boundaries, Inspiration, stale approval, rollback and resumed Musician grants. The pinned SRD omits Musician, so this verifies integration with the existing grant only. No blockers.

The table determines whether hearing is necessary. No general penalty for Deafened applies to other senses or speech. Keep individual spell grants, areas of silence, telepathy and exceptions open.
