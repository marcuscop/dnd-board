# 005 · Heroic Inspiration after rolling

Accepted on 2026-12-20. Follow the [2024 rules on Advantage and Heroic Inspiration](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=8). This replaces pre-declaration and automatic spending on failure or minimum damage.

The roller sees the dice before the game commits their effects. Keep preserves the use. Selecting one die spends it and accepts the new face even if worse. With Advantage or Disadvantage either die is eligible and the same selection rule applies to the updated pair. A result with several damage components retains the other dice and modifiers.

The owner and DM can respond on the board or sheet. The server holds the roll and continuation in memory, serializes room actions and refuses conflicting updates until the choice is made. The DM can finish an absent player’s decision. Reconnecting to the running process restores the choice. As with reactions in decision 002, a restart resumes the previous checkpoint and may require repeating the interrupted action.

Record gaps in coverage/d20.json. Keep duplicate grants, creature traits and the eligibility of dice inside other features under separate review.

### Awards and rest completion

The DM's Award Inspiration button represents a grant. Adjusting the tracker corrects the recorded balance. When a grant exceeds the cap, only the recipient or DM may pass the excess to another party character without Inspiration or let it expire. If nobody qualifies the excess expires immediately. The original use stays with its owner.

A completed Long Rest awards Human Resourceful. Apply direct rest grants before offering any excess and check balances again after each transfer. A Hit Die reroll can spend an existing use before a Musician grant takes effect. As in decision 002, pending decisions defer the checkpoint. The room waits for a response to prevent eligibility changes. A restart during a decision returns to the preceding checkpoint.

A turn-start option that requires an empty tracker cannot generate excess. Offer it before processing other turn-start triggers so the player can spend the use on a subsequent roll. Resolve the decision once and resume that same turn.
