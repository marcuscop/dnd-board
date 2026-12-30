import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet, EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { flasks } from "./Flask";

type Props = MarkContext & {sheet: CharacterSheet; encounter?: EncounterState | null};

export function PourOil({roomId, playerKey, sheet, turnId, disabled, reload, review, done}:
  Props & {review: boolean; done?: () => void}) {
  const [location, name] = useState("");
  const [feet, distance] = useState("");
  const [fast, choose] = useState(false);
  const bonus = sheet.fastHands && fast;
  const [confirmed, confirm] = useState(false);
  const [busy, wait] = useState(false);
  const [status, show] = useState("");
  const item = flasks(sheet, "oil")[0];
  if (!item) return null;
  const valid = location.trim() && feet !== "" && Number.isInteger(Number(feet)) && Number(feet) >= 0 && Number(feet) <= 5;
  async function submit() {
    wait(true);
    try {
      const result = await postJson<{proposal?: object}>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/pour-oil`,
        {playerKey, turnId}, {item: item.id, quantity: item.quantity, location, feet: Number(feet), confirmed, bonus});
      name(""); distance(""); confirm(false);
      show(result.proposal ? "Sent to the DM." : "Oil poured. The square is unlit.");
      done?.();
    } catch {
      show("Check the location name, flask, free hand and available action.");
    } finally {
      wait(false);
      await reload();
    }
  }
  const form = <fieldset className="roll-action-buttons" disabled={disabled || busy}>
    <legend>Pour Oil · Utilize</legend>
    <small>Spend one flask on a level 5-foot square. The DM confirms ignition separately.</small>
    <label>Public location <input maxLength={80} value={location} placeholder="East gate"
      onChange={e => {name(e.target.value); confirm(false);}} /></label>
    <label>Distance in feet <input type="number" min={0} max={5} value={feet}
      onChange={e => {distance(e.target.value); confirm(false);}} /></label>
    {sheet.fastHands && <label><input type="checkbox" checked={bonus}
      onChange={e => choose(e.target.checked)} /> Fast Hands · Bonus Action</label>}
    <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
      I have a free hand, the flask ready and level ground within 5 feet.</label>
    <button type="button" disabled={!confirmed || !valid} onClick={submit}>
      {review ? "Send to DM" : bonus ? "Pour · Bonus Action" : "Pour · Action"}
    </button>
    {status && <small role="status">{status}</small>}
  </fieldset>;
  return done ? form : <details><summary>Pour Oil on the ground</summary>{form}</details>;
}

export function GroundOil({roomId, playerKey, sheet, sheets, encounter, turnId, disabled, reload, reviewPending}: Props & {reviewPending: boolean}) {
  const [busy, wait] = useState(false);
  const [error, show] = useState(false);
  const patches = sheet.groundOil;
  if (!patches?.length) return null;
  async function change(area: typeof patches[number], action: string) {
    wait(true);
    show(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/ground-oil`,
        {playerKey, turnId}, {action, patch: area.id, revision: area.revision});
    } catch {
      show(true);
    } finally {
      wait(false);
      await reload();
    }
  }
  return <details>
    <summary>Ground Oil · {patches.length} {patches.length === 1 ? "square" : "squares"}</summary>
    <small>Lit Oil deals 5 Fire on entry or at turn end, once per creature per turn. Report movement for {sheet.name} here.</small>
    {patches.map(area => {
      const anchor = encounter?.participants.some(p => p.participantId === area.anchor)
        ? sheets.find(s => s.id === area.anchor) : undefined;
      return <fieldset className="roll-action-buttons" key={area.id} disabled={busy || disabled}>
        <legend>{area.location} · {area.lit ? "Lit" : "Unlit"}</legend>
        <small>{sheet.name} · {area.inside ? "Inside" : "Outside"}
          {area.hit && " · Ground Oil already resolved this turn"}</small>
        {area.strongWind && <small>Strong Wind · no open flame</small>}
        {area.heavyRain && <small>Heavy rain · no open flame</small>}
        {area.lit && <small>{anchor ? `Expires at the end of ${anchor.name}’s turn in ${area.remaining} round(s).`
          : "The DM removes this patch after 12 seconds."}</small>}
        {playerKey === "dm" && <>
          <button onClick={() => change(area, area.inside ? "leave" : "enter")} type="button">
            {sheet.name} {area.inside ? "leaves" : "enters"}
          </button>
          <button type="button" disabled={reviewPending} onClick={() => change(area, area.heavyRain ? "clear" : "rain")}>
            {area.heavyRain ? "Clear rain over Oil" : "Heavy rain over Oil"}
          </button>
          <button type="button" disabled={reviewPending} onClick={() => change(area, area.strongWind ? "calm" : "wind")}>
            {area.strongWind ? "Clear wind over Oil" : "Strong Wind over Oil"}
          </button>
          {!area.strongWind && !area.heavyRain && !area.lit && <button type="button" onClick={() => change(area, "light")}>Confirm Oil ignition</button>}
          {!encounter && area.lit && area.inside && !area.hit &&
            <button type="button" onClick={() => change(area, "endTurn")}>Ends turn here</button>}
          <button type="button" onClick={() => change(area, "remove")}>Remove patch</button>
        </>}
      </fieldset>;
    })}
    {playerKey === "dm" && !encounter && patches[0].canAdvance &&
      <button type="button" disabled={busy || disabled} onClick={() => change(patches[0], "nextTurn")}>New turn for all ground Oil</button>}
    {error && <small role="alert">Check the patch, turn and pending choices.</small>}
  </details>;
}
