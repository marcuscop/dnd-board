import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function DodgeControl({ roomId, playerKey, turnId, sheet, disabled, reload, available }:
  MarkContext & { sheet: CharacterSheet; available: boolean }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  async function dodge() {
    setBusy(true);
    setError(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/dodge`,
        { playerKey, turnId });
    } catch {
      setError(true);
    } finally {
      setBusy(false);
      await reload();
    }
  }
  return (
    <div className="roll-action-buttons">
      <button type="button" disabled={!available || disabled || busy} onClick={dodge}>Dodge</button>
      <small>{sheet.dodging ? "Dodging until your next turn." : "Costs one action and lasts until your next turn."}{" "}
        {sheet.speed === 0 ? "At zero Speed you gain no benefit." :
          "Attackers you can see have Disadvantage against you. You have Advantage on Dexterity saves. Both benefits end if you become Incapacitated or your Speed drops to zero."}</small>
      {error && <small role="alert">Could not Dodge. Check your turn, conditions and remaining actions.</small>}
    </div>
  );
}
