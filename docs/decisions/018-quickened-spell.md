# 018 · Quickened Spell

Accepted 2026-12-21. [SRD 5.2.1 pp. 10, 66–67, 104–105 and 120](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=67).

For this casting only, spend two Sorcery Points and a Bonus Action in place of the Action. The spell can come from another class or a free grant. Ordinary cantrips remain legal on either side. A level 1+ cast earlier in the turn blocks Quickening even a cantrip. After Quickening, no level 1+ spell can be cast that turn, including a Reaction. Keep this history separately from [slot expenditure](009-spell-sources.md). A preserved slot and a free spell can still count as level 1+ casts.

Count a legal declaration before opening interruptions. An interrupted spell still counts as cast for these restrictions. It loses the activation and points, and keeps its slot. Apply the restriction within the same [response chain](017-spell-interruptions.md) even outside initiative. Across separate casts outside initiative the table tracks turns. A denied attempt changes no budget. Continuing a paid spell uses the original declaration.

## Campaign setup

A campaign author can set `metamagic=[MetamagicOption.QUICKENED_SPELL]` on a `PartyMemberSheet` with at least two Sorcerer levels. See the disposable `quicken` party in scripts/e2e_server.py. Open the character's sheet, check Quickened Spell beside an Action spell and use its normal cast control. The checkbox applies to one casting.

This grants the ordinary two-point option. [Decision 022](022-resource-exchanges.md) now supplies the point pool and conversion options from Sorcerer level 2 regardless of Metamagic selections. Authored resources take precedence. A single-class Sorcerer at that level without authored slots uses the full-caster slot table. Existing multiclass slot configuration stays intact. Full Sorcerer progression, other Metamagic options and combinations, Innate Sorcery exceptions and alternate recovery remain open.
