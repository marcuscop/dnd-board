# 002 · Campaign snapshots and history

Accepted for one server process per game.

## What persists

The authored party seeds a new game. Subsequent character creation, progression, defenses and conditions use the live party in the room. Editing the template does not replace a saved party. Uploaded assets and board images remain separate files. Keep member IDs stable across edits and preserve the dynamic token counter across deletes.

The save format retains the campaign-scoped filename and the existing board and effect fields for compatibility. CampaignState projects the live room into a versioned snapshot with party, runtime overlays, active encounter and ordered events. A temporary file in the same directory is flushed and replaced atomically. Run one writer per campaign. Concurrent processes need coordination before this can scale.

Save token positions on release or disconnect. A pending rest, reaction or turn transition defers checkpoints. Restart resumes the last persisted state. Sockets, drag locks, prepared choices, unresolved roll cards and pending execution objects are ephemeral. A player may need to repeat an interrupted action. The old manual save API remains available to compatible clients.

## History and authority

History contains gameplay summaries including rolls, outcomes, character changes, rests, encounter changes and corrections. It does not reconstruct state by replay. Board drags and fog strokes update the snapshot without adding history noise. The short roll display is session-only. A DM HP correction does not spend a resource or trigger healing. Players see party history. Private asset corrections and rolls stay with the DM. Interactive NPC visibility follows [004](004-inventory.md). Prompt details go to the owner and DM.

When the DM clears an NPC’s card, remove its pending and resolved rolls for all viewers of that NPC. Keep the live log, campaign History and subsequent rolls intact. Use the existing per-viewer sheet projection for live updates and reconnects. Party characters retain their existing local dismissal of resolved rolls.

Player keys are still self-asserted. Use only with a trusted table until authenticated membership is implemented. Revisit storage when history growth makes full snapshots expensive or multiple writers are needed.

## Migration and rollback

1. Keep a separate copy of the campaign directory and any older data/saves files before deploying.
2. Opening an unversioned save reads the old overlays and seeds the party from the template. The first replacement saves its original bytes beside it as `<room>.legacy.json`. An older file under data/saves remains in place when migrating to the campaign path.
3. For rollback stop the server, archive the current snapshot, restore the old file under its original name and restart the earlier build with the matching party template. Changes after migration remain in the archived snapshot.
4. Verify with `poetry run pytest tests/test_campaign_state.py` and `npm run test:e2e`.
