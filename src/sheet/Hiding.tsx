import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { canTakeAction } from "./ReadyControl";
import { useCardTargets } from "./Targets";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter?: EncounterState | null;
  loadingTurn: boolean;
  pendingProposal?: boolean;
  review: boolean;
  search?: boolean;
  done?: () => void;
};

export function Hiding({sheet, sheets, encounter, loadingTurn, pendingProposal, roomId, playerKey, turnId,
  disabled, reload, review, search, done}: Props) {
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  const [selected, select] = useState("");
  const [bonus, quick] = useState(false);
  const [cover, setCover] = useState("");
  const [cue, setCue] = useState("");
  function choose(value: string) { select(value); setCue(""); }
  const hidden = sheet.hidden;
  const targets = sheets.filter(s => s.id !== sheet.id && s.hidden && (s.kind === TokenKind.CHARACTER || s.tradeOpen != null));
  const target = targets.find(s => s.hidden?.revision === selected);
  const actor = encounter?.participantStates.find(p => p.participantId === sheet.id);
  const action = !encounter || canTakeAction(encounter, sheet.id);
  const bonusAvailable = sheet.bonusHide && (!encounter || (encounter.status === "active" &&
    encounter.currentParticipantId === sheet.id && actor?.resources.some(r => r.resource === "bonusAction" && r.current > 0)));
  const blocked = disabled || loadingTurn || busy || !!pendingProposal;
  useCardTargets(targets, target ? [target.id] : [], id =>
    choose(target?.id === id ? "" : targets.find(s => s.id === id)?.hidden?.revision ?? ""),
    !!search && !!done && !blocked && action && !sheet.unaware);

  async function send(body?: object, reason?: string) {
    wait(true);
    fail("");
    try {
      const path = "/api/rooms/" + encodeURIComponent(roomId) + "/sheet/" + encodeURIComponent(sheet.id) + "/hide";
      if (reason) await postJson(path + "/end", {playerKey, reason, revision:hidden?.revision});
      else await postJson(path, {playerKey, turnId}, body);
      choose(""); setCover(""); quick(false);
      done?.();
    } catch (e) {
      let message = "Check the current turn and Hide status.";
      if (e instanceof Error) {
        try { message = JSON.parse(e.message).detail || message; } catch { /* Network failure */ }
      }
      fail(message);
    } finally {
      await reload();
      wait(false);
    }
  }

  if (search && !targets.length && !done) return null;
  const title = search ? "Search for a hidden enemy" : hidden ? "Hidden · Discovery DC " + hidden.dc : "Hide";
  const form = <fieldset disabled={blocked} className="roll-action-buttons">
    {search ? <>
      <label>Hidden enemy <select value={selected} onChange={e => choose(e.target.value)}>
        <option value="">Choose an enemy</option>
        {targets.map(s => <option value={s.hidden!.revision} key={s.id}>{s.name}</option>)}
      </select></label>
      <label>Confirm enemy and cue <select value={cue} key={selected} onChange={e => setCue(e.target.value)}>
        <option value="">Choose a cue</option>
        <option value="hearing">Requires hearing</option>
        <option value="other">Independent cue, such as tracks</option>
      </select></label>
      {target?.hidden && <small>Wisdom (Perception) · DC {target.hidden.dc}. Success ends Hide.
        {cue === "hearing" && sheet.deafened && " Deafened · Automatic failure."}</small>}
      <button type="button" disabled={!target || !action || !cue || sheet.unaware}
        onClick={() => send({target:target!.id, revision:selected, enemy:true, cue})}>
        {review ? "Send to DM" : "Spend action and Search"}</button>
    </> : hidden ? <>
      <small>{sheet.hiddenInvisible ? "Invisible from Hide." : "Invisible from Hide is suppressed or blocked."} Reveal your location when attacking. Report sounds louder than a whisper.</small>
      {["Noise louder than a whisper", ...(playerKey === "dm" ? ["Enemy found", "DM correction"] : [])].map(reason =>
        <button key={reason} type="button" onClick={() => send(undefined, reason)}>End Hide · {reason}</button>)}
    </> : <>
      <small>DC 15 Dexterity (Stealth). The total sets the discovery DC. You can tell whether a creature you see can see you.</small>
      <label>Hiding place <select value={cover} onChange={e => setCover(e.target.value)}>
        <option value="">Choose cover or obscuration</option>
        <option>Heavily Obscured</option><option>Three-Quarters Cover</option><option>Total Cover</option>
        {sheet.hideBehindLarger && <option value="Larger creature">Obscured by a creature at least one size larger</option>}
      </select></label>
      {sheet.bonusHide && <label><input type="checkbox" checked={bonus} onChange={e => quick(e.target.checked)} />
        {sheet.bonusHide} · Bonus Action</label>}
      <small>Confirm you are outside every enemy’s line of sight.</small>
      <button type="button" disabled={!cover || !(bonus ? bonusAvailable : action)}
        onClick={() => send({cover, unseen:true, bonus})}>
        {review ? "Confirm unseen and send to DM" : "Confirm unseen and Hide"}</button>
    </>}
  </fieldset>;
  return <section aria-label={search ? "Search for a hidden enemy" : "Hiding"}>
    {done ? <><h3>{title}</h3>{form}</> : <details><summary>{title}</summary>{form}</details>}
    {error && <small role="alert">{error}</small>}
  </section>;
}
