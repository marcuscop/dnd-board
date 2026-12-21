import { useState } from "react";

import { postJson } from "../api/client";
import type { InspirationChoice } from "../types";

export function InspirationPanel({ choice, name, roomId, playerKey, reload }: {
  choice: InspirationChoice;
  name: string;
  roomId: string;
  playerKey: string;
  reload: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const decide = async (dieIndex?: number) => {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/inspiration/${encodeURIComponent(choice.id)}`, { playerKey, dieIndex });
    } catch {
      setFailed(true);
    } finally {
      // The DM and the owner can both see this choice. Refresh after a stale response, too.
      await reload();
      setBusy(false);
    }
  };

  return (
    <section className="sheet-panel resolution-prompt-panel" aria-label={`Heroic Inspiration for ${name}`} aria-live="polite">
      <h2>{name} · Heroic Inspiration</h2>
      <strong>{choice.label}</strong>
      <small>Keep the roll and save your Inspiration, or spend it to reroll one die. The new result stands.</small>
      <div className="resolution-prompt-actions inspiration-actions">
        <button type="button" disabled={busy} onClick={() => decide()}>Keep roll</button>
        {choice.dice.map((die, index) => (
          <button key={index} type="button" disabled={busy} onClick={() => decide(index)}>
            Reroll {die.label} · d{die.sides} rolled {die.value}
          </button>
        ))}
      </div>
      {failed && <small role="alert">Couldn’t resolve this roll. Check the current choice and try again.</small>}
    </section>
  );
}
