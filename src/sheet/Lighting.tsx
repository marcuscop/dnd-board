import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet, EncounterState } from "../types";
import { flasks } from "./Flask";
import type { MarkContext } from "./MarkControl";

type Item = CharacterSheet["equipment"][number];
const patterns = new Map([
  ["candles", "5 ft bright + 5 ft dim · radius"],
  ["torches", "20 ft bright + 20 ft dim · radius"],
  ["lamp", "15 ft bright + 30 ft dim · radius"],
  ["hoodedLantern", "30 ft bright + 30 ft dim · radius"],
  ["bullseyeLantern", "60 ft bright + 60 ft dim · cone"],
]);

function solid(item: Item) {
  return item.definitionId === "candles" || item.definitionId === "torches";
}

export function devices(sheet: CharacterSheet) {
  return sheet.equipment.filter(i => patterns.has(i.definitionId ?? "") &&
    (i.quantity === 1 || (solid(i) && i.quantity > 1 && !i.lamp)) &&
    (i.slot === "carried" || (i.definitionId === "torches" && ["mainHand", "offHand"].includes(i.slot))));
}

export function pattern(item: Item) {
  return item.lamp?.lowered ? "5 ft dim only · radius" : patterns.get(item.definitionId ?? "");
}

function duration(seconds: number) {
  return [Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
    .map(n => String(n).padStart(2, "0")).join(":");
}

type Props = MarkContext & {sheet: CharacterSheet; review: boolean; encounter?: EncounterState | null; done?: () => void};

function Device({item, sheet, roomId, playerKey, turnId, disabled, review, encounter, reload, done}: Props & {item: Item}) {
  const [busy, wait] = useState(false);
  const [error, fail] = useState(false);
  const [confirmed, confirm] = useState(false);
  const [elapsed, setElapsed] = useState("");
  const oil = flasks(sheet, "oil")[0];
  const wet = (sheet.weather?.strongWind || sheet.weather?.precipitation === "rain") && (solid(item) || item.definitionId === "lamp");
  const tinder = sheet.equipment.some(i => i.definitionId === "tinderbox" && i.quantity && i.slot === "carried");
  const {lit, seconds, lowered, revision} = item.lamp ?? {lit:false, seconds:solid(item) ? 3600 : 0, lowered:false, revision:""};
  async function submit(action: string, bonus = false) {
    wait(true);
    fail(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/lighting`,
        {playerKey, turnId}, {item:item.id, count:item.quantity, revision, action, bonus, confirmed,
          oil:action === "fill" ? oil?.id : undefined, quantity:action === "fill" ? oil?.quantity : undefined,
          seconds:action === "elapse" ? Number(elapsed) : undefined});
      confirm(false);
      done?.();
    } catch {
      fail(true);
    } finally {
      wait(false);
      await reload();
    }
  }
  const button = (action: string, name: string, bonus = false) =>
    <button type="button" disabled={!confirmed} onClick={() => submit(action, bonus)}>
      {review && "Send to DM · "}{name}
    </button>;
  return <fieldset className="roll-action-buttons" disabled={disabled || busy}>
    <legend>{item.name}{devices(sheet).filter(i => i.name === item.name).length > 1 && " #" + item.id.slice(-6)} · {lit ? "Lit" : "Unlit"} · {duration(seconds)} left</legend>
    <small>{lit ? "Light" : "When lit"} · {pattern(item)}</small>
    {item.quantity > 1 && <small>Light one of {item.quantity}. The rest stay in the stack.</small>}
    {item.definitionId === "torches" && seconds > 0 && <small>
      {item.slot === "carried" ? "Equip a lit Torch in either hand under Equipment to attack." : lit ? "Held · Melee attack available · 1 Fire." : "Held · Light to enable a 1 Fire melee attack."}
    </small>}
    <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
      Confirm access and any separate costs. Handling requires a free hand except to snuff a held Torch. The DM confirms time and external effects.</label>
    {!seconds && solid(item) && <small>Burned out.</small>}
    {!seconds && !solid(item) && (oil ? button("fill", "Fill · 1 Oil flask") : <small>Requires one Oil flask.</small>)}
    {wet && <small>Weather extinguishes this flame.</small>}
    {!!seconds && !lit && !wet && (tinder ? button("light", "Light with Tinderbox · Bonus Action") : <small>Requires a Tinderbox or external ignition.</small>)}
    {lit && solid(item) && button("snuff", "Snuff · Confirm cost at table")}
    {lit && !solid(item) && button("extinguish", "Extinguish · Utilize")}
    {lit && !solid(item) && sheet.fastHands && button("extinguish", "Extinguish · Fast Hands · Bonus Action", true)}
    {item.definitionId === "hoodedLantern" && (lowered ? button("raise", "Raise hood · Bonus Action") : button("lower", "Lower hood · Bonus Action"))}
    {playerKey === "dm" && !!seconds && <>
      {!wet && (lit ? button("externalOut", "Confirm external extinction") : button("externalLight", "Confirm external ignition"))}
      {lit && !encounter && <>
        <label>Elapsed seconds <input type="number" value={elapsed} min={1} max={21600}
          onChange={e => setElapsed(e.target.value)} /></label>
        <button type="button" disabled={!confirmed || !Number.isInteger(Number(elapsed)) || Number(elapsed) < 1 || Number(elapsed) > 21600}
          onClick={() => submit("elapse")}>Apply elapsed time</button>
      </>}
    </>}
    {error && <small role="alert">Check fuel, free hand, equipment and available action.</small>}
  </fieldset>;
}

export function Lighting(props: Props) {
  const lights = devices(props.sheet);
  if (!lights.length) return null;
  const controls = <>
    <small>Lit items burn for 6 seconds per round, 1 hour per short rest and their remaining time on a long rest.</small>
    {lights.map(item => <Device {...props} item={item} key={item.id + item.quantity + item.lamp?.revision} />)}
  </>;
  return props.done ? controls : <details><summary>Lighting · {lights.length}</summary>{controls}</details>;
}
