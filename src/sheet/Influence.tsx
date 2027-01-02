import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState, type Proposal } from "../types";
import type { MarkContext } from "./MarkControl";
import { canTakeAction } from "./ReadyControl";
import { cleanName } from "./sheetUtils";
import { useCardTargets } from "./Targets";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter?: EncounterState | null;
  loadingTurn: boolean;
  pendingProposal?: boolean;
  done?: () => void;
};

export function Influence({roomId, playerKey, sheet, sheets, turnId, encounter, disabled, loadingTurn,
  pendingProposal, reload, done}: Props) {
  const [selected, select] = useState("");
  const [approach, describe] = useState("");
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const npcs = sheets.filter(s => s.id !== sheet.id && s.kind === TokenKind.ASSET && s.tradeOpen != null);
  const target = npcs.find(s => s.id === selected);
  const blocked = disabled || busy || loadingTurn || !!pendingProposal || (!!encounter && !canTakeAction(encounter, sheet.id));
  useCardTargets(npcs, target ? [target.id] : [], id => select(selected === id ? "" : id),
    !!done && !blocked && !!npcs.length);

  async function send() {
    wait(true);
    fail("");
    try {
      await postJson("/api/rooms/" + encodeURIComponent(roomId) + "/sheet/" + encodeURIComponent(sheet.id) + "/influence",
        {playerKey, turnId}, {target:selected, approach:approach.trim()});
      describe("");
      select("");
      done?.();
    } catch (e) {
      let message = "Could not send the request.";
      if (e instanceof Error) {
        try { message = JSON.parse(e.message).detail || message; } catch { /* Network failure */ }
      }
      fail(message);
    } finally {
      await reload();
      wait(false);
    }
  }

  const form = npcs.length ? <fieldset className="roll-action-buttons" disabled={blocked}>
    <label>Influence NPC <select value={selected} onChange={e => select(e.target.value)}>
      <option value="">Choose an NPC</option>
      {npcs.map(s => <option value={s.id} key={s.id}>{s.name}</option>)}
    </select></label>
    <label>Request and approach <input data-initial maxLength={160} value={approach}
      placeholder="Offer the guard a bribe to open the gate" onChange={e => describe(e.target.value)} /></label>
    <small>Costs an action on approval. The request and outcome appear in campaign history.</small>
    <button type="button" disabled={!target || !approach.trim()} onClick={send}>Send for DM ruling</button>
  </fieldset> : <small>No visible NPCs to influence.</small>;
  return <section aria-label="Influence">
    {done ? <><h3>Influence</h3>{form}</> : <details><summary>Influence</summary>{form}</details>}
    {error && <small role="alert">{error}</small>}
  </section>;
}

export function influenceRuling(data: FormData) {
  if (!data.has("response")) return {};
  const response = data.get("response");
  return {influence: {response, distinct:data.has("distinct"),
    ...(response === "Hesitant" && {
      attitude:data.get("attitude"), skill:data.get("skill") || undefined, ability:data.get("ability"),
      understood:data.has("understood"), beastOrMonstrosity:data.has("beastOrMonstrosity"),
      dc:Number(data.get("dc")), waitMinutes:Number(data.get("waitMinutes"))
    })}};
}

const suggested = ["deception", "intimidation", "performance", "persuasion", "animalHandling"];

export function InfluenceReview({details, actor}: {details:NonNullable<Proposal["influence"]>; actor?:CharacterSheet}) {
  const [response, respond] = useState("");
  const [skill, choose] = useState("");
  const [ability, change] = useState("charisma");
  const skills = actor?.skills ?? [];
  return <>
    {details.waits.length > 0 && <>
      <p>Still blocked for this NPC · {details.waits.join(" · ")}</p>
      <label><input type="checkbox" name="distinct" required /> This approach differs from all of these</label>
    </>}
    <label>NPC response <select name="response" value={response} required onChange={e => respond(e.target.value)}>
      <option value="">Choose a response</option>
      <option value="Willing">Willing · complies without a check</option>
      <option value="Unwilling">Unwilling · refuses without a check</option>
      <option value="Hesitant">Hesitant · roll a check</option>
    </select></label>
    {response === "Hesitant" && <>
      <label>Attitude toward this character <select name="attitude" defaultValue="Indifferent">
        <option value="Friendly">Friendly · Advantage</option>
        <option>Indifferent</option>
        <option value="Hostile">Hostile · Disadvantage</option>
      </select></label>
      <label>Influence skill <select name="skill" value={skill} onChange={e => {
        choose(e.target.value);
        change(skills.find(s => s.name === e.target.value)?.ability ?? "charisma");
      }}>
        <option value="">Ability only</option>
        <optgroup label="Suggested checks">{suggested.map(s => <option key={s} value={s}>{cleanName(s)}</option>)}</optgroup>
        <optgroup label="Other skills">{skills.filter(s => !suggested.includes(s.name)).map(s =>
          <option key={s.name} value={s.name}>{cleanName(s.name)}</option>)}</optgroup>
      </select></label>
      <label>Ability <select name="ability" value={ability} onChange={e => change(e.target.value)}>
        {["strength","dexterity","constitution","intelligence","wisdom","charisma"].map(a =>
          <option key={a} value={a}>{cleanName(a)}</option>)}
      </select></label>
      {["persuasion","deception"].includes(skill) && <label><input name="understood" required type="checkbox" /> NPC understands the speaker</label>}
      {skill === "animalHandling" && <label><input name="beastOrMonstrosity" required type="checkbox" /> Coaxing a Beast or Monstrosity</label>}
      <label>Difficulty Class <input type="number" name="dc" required min={1} max={99} defaultValue={details.dc} /></label>
      <label>Wait after failure (minutes) <input type="number" name="waitMinutes" required min={0} max={52560000} defaultValue={1440} /></label>
      <small>Defaults to 24 game hours for the same approach.</small>
    </>}
  </>;
}
