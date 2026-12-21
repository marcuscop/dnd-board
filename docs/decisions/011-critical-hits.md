# 011 · Critical hits and distance

Accepted 2026-12-21. [SRD 5.2.1 pp. 7, 16, 49, 179](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=49) explicitly guarantees an automatic hit on a natural 20. Champion says qualifying rolls score a critical hit. We interpret that as a hit even if the total would fall short of AC. This is a table ruling for expanded ranges. The lowest applicable threshold wins. Check the retained die after reactions and rerolls.

By contrast, Paralyzed and Unconscious on pp. 186 and 191 convert an existing hit when the attacker is within 5 feet. The DM confirms this distance separately for each drop, including ranged and spell attacks. Apply the answer only to the selected source and target. When distance is omitted, do not assume proximity. Follow decision 001 for mapless play.

Critical damage at zero HP causes two death save failures under decision 003. Track which attack contributed damage so a nested attack can qualify independently of the card that triggered it. Combine damage components of the same attack and process independent hits in order. Separate non-attack damage sources and interleaved healing still require review.

See tests/test_critical_range.py, tests/test_inspiration_saves.py and tests/e2e/close-hit.spec.ts.
