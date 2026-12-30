import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet, EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter?: EncounterState | null;
  review: boolean;
  done?: () => void;
};

function attempt(sheet: CharacterSheet, encounter?: EncounterState | null) {
  return encounter?.participantStates.find(p => p.participantId === sheet.id)?.kindling;
}

function tool(sheet: CharacterSheet) {
  return sheet.equipment.find(i => i.definitionId === "tinderbox" && i.slot === "carried" && i.quantity > 0);
}

export function hasTinderbox(sheet: CharacterSheet, encounter?: EncounterState | null) {
  return !!(tool(sheet) || attempt(sheet, encounter));
}

export function Tinderbox(props: Props) {
  const pending = attempt(props.sheet, props.encounter);
  const box = tool(props.sheet);
  if (!box && !pending) return null;
  const form = <FireForm {...props} key={JSON.stringify([props.sheet.id, props.turnId, box?.id, pending?.id,
    props.sheet.groundOil?.map(p => p.revision)])} />;
  return props.done ? form : <details><summary>Tinderbox · {pending ? pending.location : "Start a fire"}</summary>{form}</details>;
}

function FireForm({sheet, roomId, playerKey, encounter, review, disabled, reload, done, turnId}: Props) {
  const pending = attempt(sheet, encounter);
  const box = tool(sheet);
  const squares = sheet.groundOil?.filter(p => !p.lit && !p.heavyRain && !p.strongWind) ?? [];
  const [target, choose] = useState(squares[0]?.id ?? "exposed");
  const [location, name] = useState("");
  const [elapsed, setElapsed] = useState("");
  const [confirmed, confirm] = useState(false);
  const [busy, wait] = useState(false);
  const [status, show] = useState("");
  const area = squares.find(p => p.id === target);
  const minute = target === "other" && !encounter;
  const invalid = pending ? pending.turns > 0 : !area && (!location.trim() ||
    (minute && (!Number.isSafeInteger(Number(elapsed)) || Number(elapsed) < 60)));
  const own = !encounter || encounter.currentParticipantId === sheet.id;

  async function send(stop: boolean) {
    wait(true);
    show("");
    try {
      const result = await postJson<{proposal?: object; outcome?: string}>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/tinderbox`,
        {playerKey, turnId}, {
          fire: stop ? "stop" : pending ? "finish" : area ? "oil" : target,
          confirmed: stop || confirmed, item: pending ? undefined : box?.id, attempt: pending?.id,
          patch: pending ? undefined : area?.id, revision: pending ? undefined : area?.revision,
          location: area || pending ? undefined : location.trim(),
          seconds: minute && !pending ? Number(elapsed) : undefined,
        });
      show(result.proposal ? "Sent to the DM." : result.outcome ?? "Fire recorded.");
      confirm(false);
      name("");
      setElapsed("");
      done?.();
    } catch {
      show("Check the Tinderbox, fire name, reach, free hand and available time.");
    } finally {
      wait(false);
      await reload();
    }
  }

  return <fieldset className="roll-action-buttons" disabled={disabled || busy}>
    <legend>Tinderbox · {sheet.name}</legend>
    {pending ? <small>{pending.location} · {pending.turns ? `${pending.turns} of your turns remaining` : "Ready to finish"}</small> : <>
      <label>Fire target <select value={target} onChange={e => { choose(e.target.value); confirm(false); }}>
        {squares.map(p => <option key={p.id} value={p.id}>Ground Oil · {p.location}</option>)}
        <option value="exposed">Other exposed fuel</option>
        <option value="other">Other fire · 1 minute</option>
      </select></label>
      {!area && <label>Public fire name <input maxLength={80} value={location}
        onChange={e => { name(e.target.value); confirm(false); }} /></label>}
      {minute && <label>Elapsed seconds <input type="number" min={60} value={elapsed}
        onChange={e => { setElapsed(e.target.value); confirm(false); }} /></label>}
      {!area && <small>Records a fire in History. Use Lighting for carried lights.</small>}
    </>}
    {(!pending || !pending.turns) && <>
      <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
        Confirm reach, free hand and {pending || minute ? "one minute of uninterrupted work" :
          target === "other" ? "a place to start kindling" : "exposed fuel"}.</label>
      <button type="button" disabled={!box || !own || !confirmed || invalid} onClick={() => send(false)}>
        {review && "Send to DM · "}{pending || minute ? "Finish fire" : target === "other" ?
          "Begin kindling · 1 minute" : "Light · Bonus Action"}
      </button>
    </>}
    {pending && <button type="button" onClick={() => send(true)}>Stop kindling</button>}
    {status && <small role="status">{status}</small>}
  </fieldset>;
}
