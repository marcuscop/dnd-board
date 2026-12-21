# 012 · Damage and healing in one action

Accepted 2026-12-21 for explicitly ordered effects. See [SRD 5.2.1, pp. 16–18 and 180](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=17) and decisions 003 and 011.

Resolve successive effects in their authored order. One attack can have several damage components. Calculate each component after its own defenses and use their combined damage for that hit's death saves and massive damage threshold. Each independent damage effect outside an attack is a separate event. A later event uses the HP, temporary HP and dying state left by the preceding event. Commit the resulting state when the whole action resolves.

Actual healing ends dying and clears only the unconsciousness caused by reaching zero. Ordinary healing cannot restore a dead creature. A DM may mark a creature Dead while it still has positive HP. Damage continues to consume its HP pools and does not start death saves. Temporary HP do not revive, stabilize or wake a creature. Our interpretation is that taking positive damage at zero still causes a failure if temporary HP absorb all of it. Damage reduced to zero by defenses causes no failure.

Simultaneous effects require an ordering decision by the controller of the current turn under page 187. That choice and timing for concentration checks remain separate work. See tests/test_ordered_hp.py and tests/test_critical_range.py.
