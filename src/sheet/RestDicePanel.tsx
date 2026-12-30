import { useState } from "react";
import { postJson } from "../api/client";
import type { ResourceId, RestDiceChoice } from "../types";

export function RestDicePanel({ choice, roomId, playerKey, reload }: {
  choice: RestDiceChoice;
  roomId: string;
  playerKey: string;
  reload: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  async function decide(resource: ResourceId | null) {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/rest/dice/${choice.id}`, { playerKey }, { resource });
    } catch {
      setFailed(true);
    } finally {
      await reload();
      setBusy(false);
    }
  }

  return (
    <section className="sheet-panel resolution-prompt-panel" aria-label={`Hit Dice for ${choice.name}`} aria-live="polite">
      <h2>{choice.name} · Short Rest</h2>
      <strong>Projected HP {choice.hp}/{choice.maximum} · CON {choice.modifier >= 0 && "+"}{choice.modifier}</strong>
      {choice.history.map((roll, index) => (
        <span key={index}>d{roll.size} rolled {roll.value} · {roll.restored} HP restored</span>
      ))}
      <small>Healing and recovery apply when everyone finishes.</small>
      <div className="resolution-prompt-actions inspiration-actions">
        {choice.pools.map(pool => (
          <button key={pool.resource} disabled={busy || !pool.left} onClick={() => decide(pool.resource)}>
            Roll d{pool.size} · {pool.left} left
          </button>
        ))}
        <button disabled={busy} onClick={() => decide(null)}>{choice.history.length ? "Finish spending" : "Skip Hit Dice"}</button>
      </div>
      {failed && <p role="alert">Couldn’t save this choice. Try again.</p>}
    </section>
  );
}
