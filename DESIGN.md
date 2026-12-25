# Design Notes

- Develop breadth through complete representative features. Pick a class, species, background, feat, spell, or item; implement its real behavior, use the gaps it exposes to extend shared mechanics, test the interaction end to end, then move to the next feature. Do not fill the catalog with description-only entries when existing primitives can model their rules.
- Add new classes to the sheet editor only after their rule model is implemented enough to play.
- Rules live in Python code: typed content definitions, progression tables, and shared mechanics are the source of truth.
- Keep a feature's mechanical contract together in its definition: activation and timing, resource costs and recovery, choices, passive modifiers, effects, interactions, and limitations. A definition can compose reusable primitives; it should not require a named branch elsewhere to make its rules work.
- Shared engines interpret those primitives. Sheet projection, action resolution, turn authorization, and persistence must not identify a feat, spell, class, or item to decide what it does. When a feature does not fit, extend a reusable primitive and prove it with another definition or a focused generic test; remove the named workaround.
- Sheet and quick actions share the server's declaration and resolution path. When the DM requires review, defer dice, payment and reaction windows until acceptance. Resolve each selected creature against the same area roll. See [035](docs/decisions/035-action-declarations.md).
- Distinguish content from runtime state. Definitions describe rules; characters and encounters hold selections, bound targets/items, resources, ongoing effects, and provenance. Loading or recomputing a sheet must not refill spent uses, reroll stored results, or duplicate grants.
- One activation pays its activation costs once; independently resolved parts pay their own per-part costs. Prompts and nested effects must resume the same resolution, preserving the chosen bindings, rolls, and pending event values.
- [Opportunity Attacks](docs/decisions/032-opportunity.md) use the attacker’s Reaction immediately before departure. Resolve one attack against the mover and reassess movement before continuing.
- [Dash and Disengage](docs/decisions/031-movement.md) end with the turn. Keep movement gained separate from Speed. The DM judges the route, reach and visibility for each departure.
- [Dodge](docs/decisions/030-dodge.md) lasts until the start of the participant’s next turn unless Incapacitated or at zero Speed. The DM judges sight for incoming attack rolls. Dexterity save Advantage applies independently of sight.
- Saving throws default to rolling. Respect each character’s choice to pause before a save. A voluntary failure has no die result. Death saves require a roll under decision 006.
- Resolve ordered damage and healing against the state left by each preceding effect. Combine damage components of one attack for death saves. See decisions 003, 011 and 012.
- Preserve published timing for optional interrupts. When a roll gives its owner a decision, show the rolled dice inline before applying consequences. Heroic Inspiration lets the owner keep the roll or spend one use to replace a chosen die immediately, accepting the new result. See decision 005.
- Keep unsupported geometry, timing, or adjudication explicit as manual rules. Do not imply automation that the engine cannot enforce, and do not silently discard a mechanical consequence.
- Avoid stringly rule implementation. Rule identifiers and categories should be enums or typed dataclass fields.
- Strings are acceptable for free-form content and boundaries: names, descriptions, filenames, URLs, external message types, and raw JSON field names.
- Convert rule-bearing strings at the boundary. Once data is loaded, gameplay code should work with dataclasses, enums, and typed collections.

```python
# Boundary code can parse strings.
class_type = enum_value(ClassType, raw_class_name)

# Rule code should receive typed values.
if character_class.name == ClassType.FIGHTER:
    ...
```

- Prefer adding a typed field to a dataclass over encoding a rule in a string, dict shape, or description.

```python
if WeaponProperty.THROWN in attack.properties:
    ...
```

- UI labels should be derived from typed identifiers when possible; descriptive copy should explain rules, not drive them.
- Avoid magic numbers in application logic. Put class progression, resource counts, dice, and level gates in named rule structures.
- JSON is storage and transport, not the rule engine. Load/save should generically encode and decode the Python model.
- UI text is a translation layer derived from code identifiers.

```python
UIStringFormatter.clean_name(AbilityType.STRENGTH.name)
```

- The DM has full control. Players control their own sheets and tokens.
- Enforce rules the model can determine, including resource costs, encounter timing, and resolution order; leave unmodeled geometry and table judgment to the DM. Keep explicit DM correction controls and log overrides.
- The board remains independent from character movement rules; sheets are tools for play, not a rules cage.
- Add or update focused backend and frontend tests for every gameplay or UI feature change.
- Separate the source of a spell from how it is paid for. A slotless declaration can count as a levelled cast. Maintaining a longer casting consumes Magic actions without redeclaring the spell. See decisions 009, 018 and 021.
- Preserve the identity of the slot pool through payment, recovery and interruption. A noncasting expenditure on a hit adds its effects to the original attack. See decision 023.
- A weapon bond follows one item instance across changes of grip. Touch leaves possession and attunement unchanged. Ending a bond removes only a weapon created by that bond. See decision 024.
- Remaining parts of a spell inherit the original preparation and payment pool, including when two pools have slots of the same level. See decisions 009 and 025.
- Derive a single ordinary slot pool per rank from classes granting Spellcasting. Keep preparation limits class-specific and Pact capacity separate. See decision 026.
- Share one declaration, interruption window, payment and Concentration across the recipients and recurring benefits of a protection spell. Ending it stops future grants and preserves existing temporary HP. See decision 027.
- Keep ongoing Magic actions separate from casting. Carry the casting level and environmental rulings through Concentration. Share each strike's damage roll across targets and apply saves and defenses individually. See decision 028.
- Apply the strongest applicable cover bonus once. Apply save multipliers before Resistance and Vulnerability. Keep non-damage consequences when a feature changes only damage.
