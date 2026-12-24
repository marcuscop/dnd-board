import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState, type RollPayload } from "../types";
import type { MarkContext } from "./MarkControl";
import { canTakeAction } from "./ReadyControl";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter?: EncounterState | null;
  review: boolean;
  pendingProposal?: boolean;
  done?: () => void;
};

export function FirstAid({ sheet, sheets, roomId, playerKey, turnId, disabled, pendingProposal, encounter, review, reload, done }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  if (sheet.kind !== TokenKind.CHARACTER) return null;
  const patients = sheets.filter(s => s.id !== sheet.id && s.kind === TokenKind.CHARACTER &&
    s.hp.current === 0 && s.hp.max > 0 && !s.conditions.includes("dead") && !s.deathSaves?.stable);
  const reason = sheet.hp.current <= 0 || sheet.conditions.includes("dead") ? "You cannot give first aid while dead or at 0 HP." :
    !patients.length ? "No other character needs stabilization." :
    encounter && !canTakeAction(encounter, sheet.id) ? "Requires an action on your turn." :
    pendingProposal ? "An action is awaiting review." : "";

  async function submit(data: FormData) {
    setBusy(true);
    try {
      const result = await postJson<{ roll?: RollPayload; proposal?: object }>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/first-aid`,
        { playerKey, turnId, targetSheetId: String(data.get("patient")), confirmed: data.has("confirmed") });
      setMessage(result.proposal ? "Sent to the DM for review." : !result.roll ? "Finish the roll decision." :
        result.roll.testSucceeded ? "Stable at 0 HP. The patient remains unconscious." : "First aid failed. Death saves are unchanged.");
      done?.();
    } catch {
      setMessage("Could not give first aid. Check your turn, conditions and patient.");
    } finally {
      await reload();
      setBusy(false);
    }
  }

  const form = <form onSubmit={event => {
    event.preventDefault();
    void submit(new FormData(event.currentTarget));
    event.currentTarget.reset();
  }}>
    <p>Help action · DC 10 Wisdom (Medicine). No training or kit required. Success stabilizes the patient at 0 HP without waking them.</p>
    {reason && <small>{reason}</small>}
    <fieldset className="roll-action-buttons" disabled={disabled || busy || !!reason}>
      <label>Patient <select name="patient" data-initial required defaultValue="">
        <option value="">Choose a character at 0 HP</option>
        {patients.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select></label>
      <label><input type="checkbox" name="confirmed" required /> I can reach this patient to give first aid.</label>
      <button type="submit">{review ? "Send to DM" : "Spend action and roll Medicine"}</button>
    </fieldset>
  </form>;
  return <section aria-label="First aid">
    {done ? <><h3>First aid</h3>{form}</> : <details><summary>First aid</summary>{form}</details>}
    {message && <small role="status">{message}</small>}
  </section>;
}
