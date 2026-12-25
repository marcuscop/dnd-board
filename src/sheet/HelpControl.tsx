import { useCardTargets } from "./Targets";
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
  attack?: boolean;
  pendingProposal?: boolean;
  done?: () => void;
};

export function HelpControl({ attack, sheet, sheets, encounter, roomId, playerKey, disabled, reload, review, pendingProposal, done }: Props) {
  const [ally, setAlly] = useState("");
  const [enemy, setEnemy] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const participants = sheets.filter(s => (s.kind === TokenKind.CHARACTER || s.tradeOpen != null)
    && encounter.participantStates.some(p => p.participantId === s.id));
  const allies = participants.filter(s => s.id !== sheet.id);
  const skills = sheet.skills.filter(s => s.proficiency !== "none");
  const tools = sheet.checkTools.filter(t => t.trained);
  const blocked = !canTakeAction(encounter, sheet.id) ? "Requires an action on your turn." :
    pendingProposal ? "An action is awaiting review." : !allies.length ? "No other public participants." : "";
  const reason = blocked || (!skills.length && !tools.length ? "No skill or tool proficiencies." : "");
  const name = (id: string) => sheets.find(s => s.id === id)?.name ?? id;

  const chosen = attack ? enemy : ally;
  useCardTargets(disabled || busy || (attack ? blocked : reason) ? [] : allies, [chosen], id => {
    (attack ? setEnemy : setAlly)(id === chosen ? "" : id);
  });

  async function send(helper: string, path: string, data?: object) {
    setBusy(true);
    try {
      const result = await postJson<{ proposal?: object; outcome?: string }>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(helper)}/help${path}`,
        { playerKey, turnId: encounter.turnId }, data);
      setMessage(result.proposal ? "Sent to the DM for review." : result.outcome ?? "");
      done?.();
    } catch {
      setMessage("Could not update Help. Check the turn and selected participants.");
    } finally {
      await reload();
      setBusy(false);
    }
  }

  const form = <form onSubmit={event => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setAlly("");
    const [kind, id] = String(data.get("training")).split("/");
    void send(sheet.id, "", { target: data.get("target"), [kind]: id, confirmed: data.has("confirmed") });
    event.currentTarget.reset();
  }}>
    <p>Give Advantage on the ally’s next matching check before your next turn. The DM decides whether you can assist at check time.</p>
    {reason && <small>{reason}</small>}
    <fieldset className="roll-action-buttons" disabled={disabled || busy || !!reason}>
      <label>Ally <select required name="target" value={ally} onChange={e => setAlly(e.target.value)}>
        <option value="">Choose an ally</option>
        {allies.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select></label>
      <label>Proficiency <select required name="training" defaultValue="">
        <option value="">Choose a skill or tool</option>
        {skills.map(s => <option key={s.name} value={"skill/" + s.name}>{cleanName(s.name)}</option>)}
        {tools.map(t => <option key={t.id} value={"tool/" + t.id}>{t.name}</option>)}
      </select></label>
      <label><input key={ally} type="checkbox" name="confirmed" required /> This ally is near enough for verbal or physical assistance.</label>
      <button type="submit">{review ? "Send to DM" : "Spend action to Help"}</button>
    </fieldset>
  </form>;

  const roster = (helper: string, target: string, current: string[]) => <fieldset>
    <legend>All allies of {name(helper)}</legend>
    {participants.filter(s => s.id !== helper && s.id !== target).map(s =>
      <label key={s.id}><input type="checkbox" name="ally" value={s.id} defaultChecked={current.includes(s.id)} /> {s.name}</label>)}
    <small>Include everyone on the helper’s side. If none are checked, no one gains Advantage until the DM updates this group.</small>
  </fieldset>;

  const distract = <form onSubmit={event => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    void send(sheet.id, "", { enemy, allies: data.getAll("ally"), withinFiveFeet: data.has("near") });
    setEnemy("");
    event.currentTarget.reset();
  }}>
    <p>The first ally to make an attack roll against this enemy has Advantage. Expires at the start of your next turn.</p>
    {blocked && <small>{blocked}</small>}
    <fieldset className="roll-action-buttons" disabled={disabled || busy || !!blocked}>
      <label>Enemy <select required data-initial value={enemy} onChange={event => setEnemy(event.target.value)}>
        <option value="">Choose an enemy</option>
        {allies.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select></label>
      {enemy && <div key={enemy}>
        {roster(sheet.id, enemy, [])}
        <label><input type="checkbox" name="near" required /> This enemy is within 5 feet.</label>
      </div>}
      <button type="submit">{review ? "Send to DM" : "Spend action to distract"}</button>
    </fieldset>
  </form>;

  const attacks = <section aria-label="Attack assistance">
    {done ? <><h3>Help with an attack</h3>{distract}</> : <details><summary>Help with an attack</summary>{distract}</details>}
    {encounter.participantStates.flatMap(p => p.attackHelp.filter(h =>
      h.target === sheet.id || p.participantId === sheet.id || h.allies.includes(sheet.id)).map(h =>
      <div key={h.id}>
        <p>{name(p.participantId)} distracts {name(h.target)} · next allied attack before {name(p.participantId)}’s next turn.
          Allies · {h.allies.map(name).join(", ") || "none"}</p>
        {playerKey === "dm" && <details><summary>Correct allies</summary>
          <form key={h.allies.join("/")} onSubmit={event => {
            event.preventDefault();
            void send(p.participantId, "/" + h.id + "/allies", { allies: new FormData(event.currentTarget).getAll("ally") });
          }}>
            {roster(p.participantId, h.target, h.allies)}
            <button disabled={disabled || busy}>Update allies</button>
          </form>
        </details>}
      </div>))}
  </section>;

  return <>
    {(!done || attack) && attacks}
    {(!done || !attack) && <section aria-label="Check assistance">
      {done ? <><h3>Help with a check</h3>{form}</> : <details><summary>Help with a check</summary>{form}</details>}
      {encounter.participantStates.flatMap(p => p.checkHelp.filter(h => h.target === sheet.id || p.participantId === sheet.id)
        .map(h => <p key={h.id}>{name(p.participantId)} helps {name(h.target)} · next {h.label} check before {name(p.participantId)}’s next turn.
          {playerKey === "dm" && <button type="button" disabled={disabled || busy}
            onClick={() => void send(p.participantId, "/" + h.id + "/dismiss")}>Rule assistance impossible</button>}
        </p>))}
    </section>}
    {message && <small role="status">{message}</small>}
  </>;
}
