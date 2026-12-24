import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { canTakeAction } from "./ReadyControl";
import { cleanName } from "./sheetUtils";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter: EncounterState;
  review: boolean;
  pendingProposal?: boolean;
  done?: () => void;
};

export function CheckHelp({ sheet, sheets, encounter, roomId, playerKey, disabled, reload, review, pendingProposal, done }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const allies = sheets.filter(s => s.id !== sheet.id && (s.kind === TokenKind.CHARACTER || s.tradeOpen != null)
    && encounter.participantStates.some(p => p.participantId === s.id));
  const skills = sheet.skills.filter(s => s.proficiency !== "none");
  const tools = sheet.checkTools.filter(t => t.trained);
  const reason = !canTakeAction(encounter, sheet.id) ? "Requires an action on your turn." :
    pendingProposal ? "An action is awaiting review." : !allies.length ? "No other public participants." :
    !skills.length && !tools.length ? "No skill or tool proficiencies." : "";
  const name = (id: string) => sheets.find(s => s.id === id)?.name ?? id;

  async function send(helper: string, path: string, data?: object) {
    setBusy(true);
    try {
      const result = await postJson<{ proposal?: object; outcome?: string }>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(helper)}/help${path}`,
        { playerKey, turnId: encounter.turnId }, data);
      setMessage(result.proposal ? "Sent to the DM for review." : result.outcome ?? "");
      done?.();
    } catch {
      setMessage("Could not update Help. Check the turn, proficiency and target.");
    } finally {
      await reload();
      setBusy(false);
    }
  }

  const form = <form onSubmit={event => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const [kind, id] = String(data.get("training")).split("/");
    void send(sheet.id, "", { target: data.get("target"), [kind]: id, confirmed: data.has("confirmed") });
    event.currentTarget.reset();
  }}>
    <p>Give Advantage on the ally’s next matching check before your next turn. The DM decides whether you can assist at check time.</p>
    {reason && <small>{reason}</small>}
    <fieldset className="roll-action-buttons" disabled={disabled || busy || !!reason}>
      <label>Ally <select required name="target" defaultValue="">
        <option value="">Choose an ally</option>
        {allies.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select></label>
      <label>Proficiency <select required name="training" defaultValue="">
        <option value="">Choose a skill or tool</option>
        {skills.map(s => <option key={s.name} value={"skill/" + s.name}>{cleanName(s.name)}</option>)}
        {tools.map(t => <option key={t.id} value={"tool/" + t.id}>{t.name}</option>)}
      </select></label>
      <label><input type="checkbox" name="confirmed" required /> This ally is near enough for verbal or physical assistance.</label>
      <button type="submit">{review ? "Send to DM" : "Spend action to Help"}</button>
    </fieldset>
  </form>;

  return <section aria-label="Check assistance">
    {done ? <><h3>Help with a check</h3>{form}</> : <details><summary>Help with a check</summary>{form}</details>}
    {encounter.participantStates.flatMap(p => p.checkHelp.filter(h => h.target === sheet.id || p.participantId === sheet.id)
      .map(h => <p key={h.id}>{name(p.participantId)} helps {name(h.target)} · next {h.label} check before {name(p.participantId)}’s next turn.
        {playerKey === "dm" && <button type="button" disabled={disabled || busy}
          onClick={() => void send(p.participantId, "/" + h.id + "/dismiss")}>Rule assistance impossible</button>}
      </p>))}
    {message && <small role="status">{message}</small>}
  </section>;
}
