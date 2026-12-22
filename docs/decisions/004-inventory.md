# 004 · Who owns items and sets prices?

Accepted for the Phase 3 merchant chapter. See the [2024 equipment rules](https://www.dndbeyond.com/sources/dnd/br-2024/equipment) for coin values, weapon properties, adventuring gear and costs.

The party in the campaign save owns the purse and item instances. The catalog owns prices and use definitions. Editing quantities in a second inventory overlay could duplicate gear during character progression. Each grant or purchase creates an instance. Moving a whole item preserves its ID and remaining charges. Splitting a stack assigns a fresh ID to the separated portion. Attacks follow acquired weapons. Save both sides and the event together before publishing changes.

## Table decisions

- The DM adds NPCs on the map and can enable trading individually from their sheets. An interactive NPC has a public combat sheet, belongs to the DM and uses no player slot. Closing trade leaves the NPC visible. Other assets retain their usual private sheets. Old saves with an open shop receive one merchant on load.
- Each purchase identifies an NPC. Reject purchases when that NPC is missing, closed, incapacitated or at zero HP. Each merchant offers the same unlimited catalog at listed prices. The DM can also grant goods or set a character’s total funds. Trading occurs outside encounters. Players can give items and coins independently. Agree on prices at the table. There is no escrow or automatic resale.
- Account in integer copper and return change in gold, silver and copper. The purse does not track physical coin identity, electrum or platinum.
- Keep original equipment usable through the existing slot controls. Template equipment may be tied to custom attacks by ID. Only purchased or granted instances participate in the new transfer and use controls until those links have a migration path.
- Consuming food records a quantity change. The table handles hunger and time. A healer’s kit spends a use and, in combat, an action. The table decides physical reach.

Revisit when starting gear is generated in Phase 5, or when a campaign needs finite merchants or conditional exchanges. Regression evidence lives in tests/test_inventory.py and tests/test_core_mechanics.py::test_merchant.

## Magic item activations · 2026-12-21

The DM can grant unpriced items. Merchants offer only priced stock. A use spends the category specified by its definition, so an ordinary Healer's Kit use and a Magic action draw on different extra-action allowances.

For the Chime of Opening the player names a visible object within 60 feet. The board tracks the Magic action during combat, the ten charges and the ring in history. The DM confirms the target, handles what opens, and tracks the ten-minute suppression of Arcane Lock. The spent chime remains as a cracked item. See [SRD 5.2.1, pp. 143–144, 206 and 215](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=215).
