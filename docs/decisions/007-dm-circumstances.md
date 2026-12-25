# 007 · Situational Advantage and Disadvantage

Accepted 2026-12-21. The [2024 rules for D20 Tests](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#AdvantageDisadvantage) allow the DM to weigh circumstances. Before the roll, the DM chooses a character and a test category. Everyone with access to the sheet sees the queued ruling. The DM can replace or clear it. One pending ruling per character keeps the next action clear without prompting for every die.

The next matching roll consumes it, even if other sources cancel it. A rejected action, voluntary failure or inevitable failure leaves it available. The saving throw category includes death and concentration saves. Initiative has its own control to avoid spending the ruling on an unrelated Dexterity check. The DM adjudicates surprise and spatial factors. A reaction that changes an existing roll keeps its original sources. An additional roll within the same action does not inherit the ruling.

Queued rulings live in the running session, like other prepared choices in decision 002. Reconnecting restores them. Restarting the server discards unused rulings. Applied rulings appear in campaign history. Initiative results are committed after the entire group has finished choosing. A manually entered initiative does not roll dice or spend a ruling.

Tests in tests/test_circumstance.py exercise replacement, consumption, interruption and rerolls. Revisit the single pending slot when the DM can assign a series of checks to the party.
