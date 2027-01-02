# Influence · 2027-01-01

Compared the [independent inventory](influence-source.md), [decision 149](../../docs/decisions/149-influence.md), [action rules](../core.json), [Charmed checklist](../conditions.json), [backend cases](../../tests/test_influence.py) and [browser flow](../../tests/e2e/influence.spec.ts).

- influence149_source found six matching ledger requirements plus distinctions between an action and conversation, NPC and player authority, suggested checks and exceptions. All six base rows have evidence. Keep spell, equipment and individual monster procedures separate. Charmed remains partial because checks outside Influence and sources without a known charmer still need adjudication.
- The implementer checked shared action payment, review, attitude cancellation, Expertise, conditional approaches, automatic outcomes, DC boundaries, rerolls, expiry and retries. TypeScript passed. Chromium covered NPC card selection, DM ruling, a failed check, sheet retry and a distinct appeal after reload. Hide also passed.
- influence149_checkpoint cleared 33 signed cases and 24 Influence cases, including independent probes of failed writes, notifications, retry, history, reload and NPC deletion. Renewed five fingerprints. Retained deletion rollback as a 25th regression case. All 25 and the 17 dashboard tests passed.
- influence149_review cleared all six rows against the pinned source and the implementation. All 75 cases passed plus seven independent checks for cancellation, DM actors, typed targets and ability-only checks. No blockers.
