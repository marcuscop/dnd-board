# Ordinary sleep and knockout recovery · 2027-01-01

Compared the [source inventory](sleep-knockout-source.md), [decision 142](../../docs/decisions/142-sleep-knockout.md), [condition ledger](../conditions.json), [clock and recovery tests](../../tests/test_sleep_knockout.py) and [browser flow](../../tests/e2e/knockout.spec.ts).

- recovery142_source identified the explicit end of the rest on p. 17, the shorter glossary recovery list on p. 184 and the interruption rules on pp. 185 and 187. The source gives no general wake trigger for ordinary sleep on an interruption. Keep the provisional interrupted knockout ruling from 043.
- The implementer replaced two Unverified requirements with thirteen scoped checks. Existing cases cover the attacker's choice, actual healing, Medicine, damage, Initiative, posture and independent causes. The initial overlap test needed the DM distance ruling for an already sleeping target. Starting sleep while already Unconscious is blocked. Verified both recovery orders by starting with sleep.
- Fixed a rest benefit without healing ending knockout, and added DM confirmation of elapsed knockout time. A six-second remainder exposed premature Oil expiration. Verified partial rounds of the remaining minute, a full hour already elapsed, denied stale and mixed selections and retries after failed writes. Ran 250 related tests and three Chromium flows including a 35-minute credit and 25-minute advance.
- recovery142_checkpoint approved five renewed signatures after 33 Phase 1 cases, five knockout regressions and three independent probes. Old saves preserved active and interrupted knockouts. Failed saves rolled back and retries applied once including deferred Hit Dice. All 17 dashboard tests passed.
- recovery142_review approved the implementation after 118 targeted tests and three independent probes covering unequal timers, deferred Hit Dice and spell interruption with failed writes, retry and reload. Reviewed the browser flow against the source and ledger.

Keep private NPC eligibility, magical wake effects and exceptional casting separate. The condition as a whole still has open work.
