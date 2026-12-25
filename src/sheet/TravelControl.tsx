import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet, MovementRate } from "../types";
import type { MarkContext } from "./MarkControl";

const names = { drop: "Drop Prone", stand: "Stand Up", move: "Move", climb: "Climb", swim: "Swim", crawl: "Crawl", correct: "Correct movement spent" };
export type Step = keyof typeof names;

export function steps(sheet: CharacterSheet) {
  const prone = sheet.conditions.includes("prone") && !sheet.suppressedConditions.includes("prone");
  const options: Step[] = prone ? ["stand", "crawl"] : ["move", "drop", "crawl", "climb", "swim"];
  return options.map(step => ({ step, name: names[step] }));
}

type Props = MarkContext & { sheet: CharacterSheet; initial?: Step; review?: boolean; done?: () => void };

export function TravelControl({ roomId, playerKey, sheet, turnId, disabled, reload, initial, review, done }: Props) {
  const choices = steps(sheet);
  if (playerKey === "dm" && !initial) choices.push({ step: "correct", name: names.correct });
  const [step, select] = useState(initial ?? choices[0].step);
  const [distance, setDistance] = useState("5");
  const [selectedMode, setMode] = useState<MovementRate["mode"]>("speed");
  const [difficult, setDifficult] = useState(false);
  const [drag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const traversal = step === "climb" || step === "swim";
  const moving = traversal || step === "move" || step === "crawl";
  const correction = step === "correct";
  const rates: MovementRate[] = [{ mode: "speed", feet: sheet.speed }, ...sheet.specialSpeeds.filter(r =>
    step === "move" ? r.mode !== "climb" && r.mode !== "swim" : r.mode === step)];
  const { mode, feet: rate } = rates.find(r => r.mode === selectedMode) ?? rates[0];
  const speed = Math.max(0, rate);
  const spent = sheet.movementSpent;
  const remaining = speed ? Math.max(0, speed + sheet.dashes.reduce((sum, d) => sum + d.feet, 0) - spent) : 0;
  const feet = moving || correction ? Number(distance) : 0;
  const cost = moving ? feet * (1 + Number(step === "crawl" || (traversal && mode === "speed")) + Number(difficult) + Number(drag))
    : step === "stand" ? Math.floor(speed / 2) : 0;
  const blocked = !choices.some(c => c.step === step) ? "Check the current posture."
    : !distance || !Number.isSafeInteger(feet) || feet < (moving ? 1 : 0) ? "Enter whole feet."
    : correction ? (feet === spent ? "Enter the corrected total." : "")
    : !speed || sheet.conditions.includes("dead") ? "Movement unavailable."
    : step === "stand" && sheet.cannotStand ? "Hideous Laughter prevents standing."
    : cost > remaining ? "Not enough movement left." : "";

  async function submit(checkOnly = false) {
    if (busy || disabled || blocked) return;
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/travel`,
        { playerKey, turnId, step, spent, feet, mode, difficult, drag, checkOnly });
      done?.();
    } catch {
      setError("Check the current turn, conditions and movement remaining.");
    } finally {
      await reload();
      setBusy(false);
    }
  }
  return <fieldset disabled={disabled || busy}>
    <legend>{initial ? names[initial] : "Track movement"} · {spent} ft spent · {remaining} ft left</legend>
    {!initial && <label>Movement choice <select value={step} onChange={e => {
      const value = e.target.value as Step;
      select(value); setDistance(value === "correct" ? String(spent) : "5");
      setMode("speed"); setDifficult(false); setDrag(false); setError("");
    }}>{choices.map(c => <option key={c.step} value={c.step}>{c.name}</option>)}</select></label>}
    {(step === "move" || traversal) && rates.length > 1 && <label>Travel speed <select value={mode}
      onChange={e => setMode(e.target.value as MovementRate["mode"])}>
      {rates.map(r => <option key={r.mode} value={r.mode}>{r.mode} · {r.feet} ft</option>)}
    </select></label>}
    {(moving || correction) && <label>{correction ? "Total movement spent" : "Distance in feet"}
      <input type="number" min={moving ? 1 : 0} step={1} value={distance} onChange={e => setDistance(e.target.value)} />
    </label>}
    {moving && <>
      <label><input type="checkbox" checked={difficult} onChange={e => setDifficult(e.target.checked)} />Difficult Terrain applies</label>
      <label><input type="checkbox" checked={drag} onChange={e => setDrag(e.target.checked)} />Dragging surcharge applies</label>
      <p>Confirm a legal route and resolve departures before recording each segment.
        Count terrain once. Skip dragging costs for Tiny creatures, those two sizes smaller or an applicable feature.</p>
    </>}
    {traversal && <>
      <small>{step === "climb" ? "For slippery surfaces or few handholds" : "In rough water"}, the DM may call for
        a DC 15 Strength (Athletics) check even with a special speed. Roll first, then record completed travel separately.</small>
      <button type="button" disabled={!!blocked} onClick={() => submit(true)}>
        {review ? "Request Athletics check" : "Roll Athletics"} · DC 15
      </button>
    </>}
    {correction ? <p>Changes only the spent total. Correct Prone separately in Conditions.</p>
      : <p>{step === "stand" ? "Half Speed, rounded down. " : ""}Cost {cost} ft · No action required</p>}
    <button type="button" disabled={!!blocked} onClick={() => submit()}>{review ? "Send to DM" : names[step]}</button>
    {blocked && <small>{blocked}</small>}
    {error && <p role="alert">{error}</p>}
  </fieldset>;
}
