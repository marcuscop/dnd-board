import { useCardTargets } from "./Targets";
import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState, type RollPayload } from "../types";
import type { MarkContext } from "./MarkControl";
import { canTakeAction } from "./ReadyControl";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter?: EncounterState | null;
  review: boolean;
  loadingTurn: boolean;
  pendingProposal?: boolean;
  done?: () => void;
};

export function FirstAid({ sheet, sheets, roomId, playerKey, turnId, disabled, loadingTurn, pendingProposal, encounter, review, reload, done }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [patient, setPatient] = useState("");
  const patients = sheets.filter(s => s.id !== sheet.id && s.kind === TokenKind.CHARACTER &&
    (s.hp.current === 0 || s.knockoutResting != null) && s.hp.max > 0 && !s.conditions.includes("dead") && !s.deathSaves?.stable);
  const reason = loadingTurn ? "Waiting for the current turn…" :
    sheet.hp.current <= 0 || sheet.conditions.includes("dead") ? "You cannot give first aid while dead or at 0 HP." :
    !patients.length ? "No other character needs first aid." :
    encounter && !canTakeAction(encounter, sheet.id) ? "Requires an action on your turn." :
    pendingProposal ? "An action is awaiting review." : "";

  useCardTargets(disabled || busy || reason ? [] : patients, [patient], id => setPatient(id === patient ? "" : id));
  if (sheet.kind !== TokenKind.CHARACTER) return null;

  async function submit(data: FormData) {
    setBusy(true);
    try {
      const result = await postJson<{ roll?: RollPayload; proposal?: object }>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/first-aid`,
        { playerKey, turnId, targetSheetId: String(data.get("patient")), confirmed: data.has("confirmed") });
      setMessage(result.proposal ? "Sent to the DM for review." : !result.roll ? "Finish the roll decision." :
        !result.roll.testSucceeded ? "First aid failed." :
        patients.find(s => s.id === data.get("patient"))?.hp.current ? "Knockout ended." :
        "Stable at 0 HP. The patient remains unconscious.");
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
    setPatient("");
  }}>
    <p>Help action · DC 10 Wisdom (Medicine). No training or kit required. Success stabilizes a patient at 0 HP without waking them, or ends a knockout at positive HP.</p>
    {reason && <small>{reason}</small>}
    <fieldset className="roll-action-buttons" disabled={disabled || busy || !!reason}>
      <label>Patient <select name="patient" data-initial required value={patient} onChange={e => setPatient(e.target.value)}>
        <option value="">Choose a patient</option>
        {patients.map(s => <option key={s.id} value={s.id}>{s.name}{s.hp.current > 0 && " · Knocked out"}</option>)}
      </select></label>
      <label><input key={patient} type="checkbox" name="confirmed" required /> I can reach this patient to give first aid.</label>
      <button type="submit">{review ? "Send to DM" : "Spend action and roll Medicine"}</button>
    </fieldset>
  </form>;
  return <section aria-label="First aid">
    {done ? <><h3>First aid</h3>{form}</> : <details><summary>First aid</summary>{form}</details>}
    {message && <small role="status">{message}</small>}
  </section>;
}
