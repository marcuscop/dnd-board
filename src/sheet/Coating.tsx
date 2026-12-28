import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet, EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { cleanName } from "./sheetUtils";

export function coatingLabel(effect: NonNullable<CharacterSheet["coating"]>) {
  return `${effect.label} · +${effect.bonus} ${cleanName(effect.damageType)}`;
}

export function Coating({ sheet, dm, encounter, sheets, disabled, reload, roomId, playerKey }:
  MarkContext & { sheet: CharacterSheet; dm: boolean; encounter?: EncounterState | null }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const effect = sheet.coating;
  if (!effect) return null;
  const anchor = encounter?.participants.some(p => p.participantId === effect.anchor)
    ? sheets.find(s => s.id === effect.anchor) : undefined;
  return <fieldset className="roll-action-buttons" disabled={disabled || busy}>
    <legend>{coatingLabel(effect)} before defenses</legend>
    <small>{anchor ? `Dries after ${effect.turns} more turn starts for ${anchor.name}.`
      : "Dries after 1 minute. The DM tracks elapsed time."}</small>
    {dm && <button type="button" onClick={async () => {
      setBusy(true);
      setError(false);
      try {
        await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/dry-coating`,
          {playerKey, revision: effect.revision});
      } catch {
        setError(true);
      } finally {
        setBusy(false);
        await reload();
      }
    }}>Confirm {effect.label} has dried</button>}
    {error && <small role="alert">Check the current coating and pending decisions.</small>}
  </fieldset>;
}
