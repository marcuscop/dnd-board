import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function Burning({ roomId, playerKey, turnId, sheet, disabled, reload, canAct, review, done }:
  MarkContext & { sheet: CharacterSheet; canAct: boolean; review: boolean; done?: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [confirmed, confirm] = useState(false);
  const dm = playerKey === "dm" && !done;
  async function submit(self: boolean) {
    setBusy(true);
    setError(false);
    try {
      const path = self ? "extinguish" : "burning";
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/${path}`,
        { playerKey, revision: sheet.burning, ...(self ? { confirmed, turnId } : { active: !sheet.burning }) });
      done?.();
    } catch {
      setError(true);
    } finally {
      setBusy(false);
      await reload();
    }
  }
  if (!sheet.burning && (!dm || sheet.underwater || sheet.weather?.strongWind || sheet.weather?.precipitation === "rain")) return null;
  return <fieldset className="roll-action-buttons" disabled={busy || disabled}>
    <legend>Burning{sheet.burning && " · 1d4 Fire at turn start"}</legend>
    {dm && <button type="button" onClick={() => submit(false)}>
      {sheet.burning ? "Confirm fire is out" : "Confirm ignition"}
    </button>}
    {sheet.burning && canAct && <>
      <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
        I can roll on the ground and remain Prone</label>
      <button type="button" disabled={!confirmed} onClick={() => submit(true)}>
        {review ? "Propose extinguishing" : "Extinguish self"} · Action
      </button>
    </>}
    {sheet.burning && <small>Dousing, submerging or smothering the fire also puts it out.</small>}
    {error && <small role="alert">Check the fire, your turn, conditions and available actions.</small>}
  </fieldset>;
}
