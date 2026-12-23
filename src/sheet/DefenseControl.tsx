import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";
import { cleanName } from "./sheetUtils";

export function DefenseHint() {
  return <p>When eligible, answer under Interruptions after a hit or when targeted by Magic Missile.
    Use manual casting for triggers at the table.</p>;
}

export function DefenseControl({ sheet, roomId, playerKey, turnId, disabled, canRoll, reload }:
  MarkContext & { sheet: CharacterSheet; canRoll: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  if (!sheet.hitDefense) return null;
  const name = sheet.spells.find(s => s.mechanics?.hitDefense === sheet.hitDefense)?.nameLabel ?? "defense";
  async function dismiss() {
    setBusy(true);
    setError(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/dismiss-defense`,
        { playerKey, turnId });
    } catch {
      setError(true);
    } finally {
      await reload();
      setBusy(false);
    }
  }
  return <div className="roll-action-buttons">
    <strong>{cleanName(sheet.hitDefense)} until the start of {sheet.name}’s next turn.</strong>
    {canRoll && <button type="button" onClick={dismiss} disabled={disabled || busy}>Dismiss {name}</button>}
    {error && <small role="alert">Could not dismiss {name}. Check conditions and pending decisions.</small>}
  </div>;
}
