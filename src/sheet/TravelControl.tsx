import { useLanding } from "./FallControl";
import { useHeldMovement } from "./HeldMovement";
import { usePassage } from "./OccupiedSpace";
import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState, type MovementRate } from "../types";
import type { MarkContext } from "./MarkControl";

const names = { vertical: "Move along a wall", liquid: "Cross liquid", long: "Long Jump", high: "High Jump", drop: "Drop Prone", stand: "Stand Up", move: "Move", climb: "Climb", swim: "Swim", crawl: "Crawl", correct: "Correct movement spent" };
export type Step = keyof typeof names;

export function steps(sheet: CharacterSheet, mounted = false) {
  const prone = sheet.conditions.includes("prone") && !sheet.suppressedConditions.includes("prone");
  const options: Step[] = prone ? ["stand", "crawl"] : ["move", "drop", "crawl", "climb", "swim", "long", "high", ...sheet.surfaceSteps];
  return options.filter(step => !mounted || step === "stand" || step === "drop").map(step => ({ step, name: names[step] }));
}

type Props = MarkContext & { participants?: EncounterState["participantStates"]; sheet: CharacterSheet; initial?: Step; riderId?: string; mounted?: boolean; review?: boolean; done?: () => void };

export function TravelControl({ participants, roomId, playerKey, sheet, sheets, turnId, disabled, reload, initial, riderId, mounted, review, done }: Props) {
  const choices = steps(sheet, mounted);
  if (playerKey === "dm" && !initial) choices.push({ step: "correct", name: names.correct });
  const [step, select] = useState(initial ?? choices[0].step);
  const [distance, setDistance] = useState(initial === "high" ? "1" : "5");
  const [selectedMode, setMode] = useState<MovementRate["mode"]>("speed");
  const [difficult, setDifficult] = useState(false);
  const [manualDrag, setDrag] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const surface = step === "vertical" || step === "liquid";
  const [ending, setEnding] = useState("");
  const fall = useLanding(sheet, participants);
  const falling = surface && ending === "fall";
  const traversal = step === "climb" || step === "swim";
  const [approach, setApproach] = useState("standing");
  const [useDex, setDex] = useState(false);
  const [landing, setLanding] = useState(false);
  const [height, setHeight] = useState("");
  const jumping = step === "long" || step === "high";
  const [jumpSource, setJumpSource] = useState("");
  const fixed = jumping && !!jumpSource;
  const grant = fixed ? sheet.fixedJumps.find(g => g.source === jumpSource) : undefined;
  const thief = sheet.classes.some(c => c.name === "rogue" && c.subclass === "thief" && c.level >= 3);
  const dexterity = jumping && !fixed && thief && useDex;
  const score = dexterity ? sheet.abilityScores.dexterity : sheet.abilityScores.strength;
  const full = step === "long" ? score : Math.max(0, 3 + Math.floor((score - 10) / 2));
  const limit = grant ? grant.distance * sheet.jumpMultiplier : Math.floor(full * sheet.jumpMultiplier / (approach === "standing" ? 2 : 1));
  const heightInches = step === "high" ? Number(height) : 0;
  const moving = surface || jumping || traversal || step === "move" || step === "crawl";
  const space = usePassage(sheet, moving);
  const holds = useHeldMovement(sheet, sheets, moving);
  const drag = manualDrag && !holds.active;
  const correction = step === "correct";
  const rates: MovementRate[] = [{ mode: "speed", feet: sheet.speed }, ...sheet.specialSpeeds.filter(r =>
    step === "move" ? r.mode !== "climb" && r.mode !== "swim" : r.mode === step)];
  const { mode, feet: rate } = rates.find(r => r.mode === selectedMode) ?? rates[0];
  const [iceChoice, chooseIce] = useState<{revision?: string; value: boolean}>();
  const ground = sheet.kind === TokenKind.CHARACTER && (step === "move" || step === "crawl") && mode === "speed";
  const slippery = ground ? (iceChoice && iceChoice.revision === sheet.ice?.revision
    ? iceChoice.value : !!sheet.ice?.present) : undefined;
  const speed = Math.max(0, rate);
  const spent = sheet.movementSpent;
  const dash = sheet.dashes.reduce((sum, d) => sum + d.feet, 0);
  const remaining = speed ? Math.max(0, speed + dash - spent) : 0;
  const feet = moving || correction ? Number(distance) : 0;
  const startCost = jumping && !fixed && approach === "fresh" ? 10 * (1 + Number(drag) + holds.charges.length) : 0;
  const charges = ["distance"];
  if (step === "crawl" || (traversal && mode === "speed")) charges.push(names[step].toLowerCase());
  if (slippery || difficult || space.terrain) charges.push("terrain");
  if (drag) charges.push("dragging");
  charges.push(...holds.charges.map(name => "moving " + name));
  const cost = moving ? startCost + (grant?.cost ?? feet) + feet * (charges.length - 1)
    : step === "stand" ? Math.floor(speed / 2) : 0;
  const blocked = !choices.some(c => c.step === step) ? "Check the current posture."
    : !distance || !Number.isSafeInteger(feet) || feet < (moving ? 1 : 0) ? "Enter whole feet."
    : correction ? (feet === spent ? "Enter the corrected total." : "")
    : !speed || sheet.conditions.includes("dead") ? "Movement unavailable."
    : step === "stand" && sheet.cannotStand ? "Hideous Laughter prevents standing."
    : surface && !ending ? "Choose how this segment ends."
    : falling && sheet.delayedImpact ? "Resolve the previous landing first."
    : falling && fall.blocked ? "Check the fall distance and Reaction."
    : fixed && !grant ? "Choose a current jump source."
    : grant && !grant.available ? "Already used this turn. Choose another jump source."
    : jumping && !fixed && approach === "paid" && spent < 10 ? "Record the approach first."
    : jumping && feet > limit ? (fixed ? "Beyond the selected jump distance." : "Beyond ordinary jump distance.")
    : heightInches < 0 || !Number.isSafeInteger(heightInches) ? "Enter height in whole inches."
    : space.reason ? space.reason
    : holds.reason ? holds.reason
    : holds.body && space.params.moverSize && holds.body.mover !== space.params.moverSize ? "Use the same mover size for passage and grapple."
    : cost > remaining ? "Not enough movement left." : "";

  async function submit(checkOnly = false, vault = false) {
    if (busy || disabled || blocked) return;
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(riderId ?? sheet.id)}/travel`,
        { playerKey, turnId, directMount: riderId ? sheet.id : undefined, step, spent, feet, mode, difficult, slippery, drag, checkOnly, ...space.params,
          surfaceEnd: surface ? ending : undefined, fallFeet: falling ? fall.feet : undefined, fallEntry: falling ? fall.entry : undefined,
          jumpSource: grant?.source, approach: jumping && !fixed ? approach : "standing", dexterity, heightInches, vault,
          landing: step === "long" && landing && !checkOnly }, holds.body);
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
      setEnding(""); fall.reset(); setJumpSource(""); setApproach("standing"); setLanding(false); setDex(false); setHeight("");
      select(value); setDistance(value === "correct" ? String(spent) : value === "high" ? "1" : "5");
      space.reset(); holds.reset(); chooseIce(undefined); setMode("speed"); setDifficult(false); setDrag(false); setError("");
    }}>{choices.map(c => <option key={c.step} value={c.step}>{c.name}</option>)}</select></label>}
    {(step === "move" || traversal) && rates.length > 1 && <label>Travel speed <select value={mode}
      onChange={e => setMode(e.target.value as MovementRate["mode"])}>
      {rates.map(r => <option key={r.mode} value={r.mode}>{r.mode} · {r.feet} ft</option>)}
    </select></label>}
    {jumping && (!!sheet.fixedJumps.length || fixed) && <>
      <label>Jump source <select value={jumpSource} onChange={e => setJumpSource(e.target.value)}>
        <option value="">Ordinary jump</option>
        {fixed && !grant && <option value={jumpSource} disabled>Source no longer active</option>}
        {sheet.fixedJumps.map(g => <option key={g.source} value={g.source} disabled={!g.available}>
          {g.sourceLabel} · {g.available ? "1/1" : "0/1"} this turn
        </option>)}
      </select></label>
      {grant && <>
        <strong>Up to {limit} ft for {grant.cost} ft of movement</strong>
        <small>No approach required. Shorter jumps cost the same. Terrain and dragging add costs per foot traveled.</small>
      </>}
    </>}
    {jumping && !fixed && <>
      <label>Approach <select value={approach} onChange={e => setApproach(e.target.value)}>
        <option value="standing">Standing</option>
        <option value="fresh">Add 10 ft on foot over clear ground</option>
        <option value="paid" disabled={spent < 10}>Already moved 10 ft{step === "high" ? " on foot" : ""} immediately before</option>
      </select></label>
      {thief && <label><input type="checkbox" checked={useDex} onChange={e => setDex(e.target.checked)} />Use Dexterity for distance</label>}
      <strong>{dexterity ? "Dexterity" : "Strength"} limit {limit} ft</strong>
    </>}
    {(moving || correction) && <label>{correction ? "Total movement spent" : "Distance in feet"}
      <input type="number" min={moving ? 1 : 0} step={1} value={distance} onChange={e => setDistance(e.target.value)} />
    </label>}
    {surface && <>
      <p>Acrobatic Movement prevents falling only while moving. Record the distance traveled before any interruption.
        Confirm support and terrain with the DM. Resolve hazards separately.</p>
      <label>End of movement <select value={ending} onChange={e => setEnding(e.target.value)}>
        <option value="">Choose</option>
        <option value="supported">Reach support</option>
        {step === "liquid" && <option value="enter">Enter liquid at surface level</option>}
        <option value="interrupted">Interrupted · resolve support or fall separately</option>
        <option value="fall">Fall after moving · resolve landing now</option>
      </select></label>
      {ending === "enter" && <small>Check submersion and breathing separately. Use Swim for further travel in water.</small>}
      {falling && !sheet.delayedImpact && fall.fields}
    </>}
    {moving && <>
      {space.control}
      {ground && <label><input type="checkbox" checked={slippery}
        onChange={e => chooseIce({revision: sheet.ice?.revision, value: e.target.checked})} />Slippery Ice</label>}
      {slippery && <small>{!sheet.ice?.present && sheet.ice?.entered !== turnId
        ? "Stop at entry. DC 10 Dexterity save or fall Prone." : "No entry save for this segment."}
        {" "}Uncheck when leaving.</small>}
      <label><input type="checkbox" disabled={slippery || space.terrain} checked={!!slippery || difficult || space.terrain} onChange={e => setDifficult(e.target.checked)} />Difficult Terrain applies{jumping && " throughout jump"}</label>
      {holds.control}
      {!holds.active && <label><input type="checkbox" checked={drag} onChange={e => setDrag(e.target.checked)} />Dragging surcharge applies (manual)</label>}
      <p>Confirm a legal route and resolve departures before recording each segment.
        Weight limits are under Carrying capacity. Count terrain once. Skip dragging costs for Tiny creatures or those at least two sizes smaller.
        Fast Wrestler also waives the cost for creatures your size or smaller.</p>
    </>}
    {moving && !jumping && <>
      <p>Up to {Math.floor(remaining / charges.length)} ft on this route
        {!!dash && speed > 0 && ` · Turn allowance ${speed} ft + ${dash} ft from Dash`}
        {!!spent && sheet.specialSpeeds.length > 0 && " · Changing speeds keeps earlier costs paid."}</p>
      {charges.length > 1 && Number.isSafeInteger(feet) && feet > 0 &&
        <small>{charges.map(charge => `${feet} ft ${charge}`).join(" + ")}</small>}
    </>}
    {step === "high" && <>
      <label>Height in inches (optional)<input type="number" min={0} step={1} value={height} onChange={e => setHeight(e.target.value)} /></label>
      {!!heightInches && !blocked && <p>Extended reach {feet + Math.floor(heightInches / 8)} ft</p>}
    </>}
    {step === "long" && <>
      <label><input type="checkbox" checked={landing} onChange={e => setLanding(e.target.checked)} />
        Land in Difficult Terrain · DC 10 Acrobatics or fall Prone</label>
      <details>
        <summary>Obstacle check · up to {feet / 4} ft high</summary>
        <p>At the DM’s request, roll DC 10 Strength (Athletics) before recording travel. Failure hits the obstacle.</p>
        <button type="button" disabled={!!blocked} onClick={() => submit(true)}>{review ? "Request Athletics" : "Roll Athletics"}</button>
        <button type="button" disabled={!!blocked} onClick={() => submit(true, true)}>{review ? "Request" : "Roll"} with Pole · Advantage</button>
      </details>
    </>}
    {traversal && <>
      <small>{step === "climb" ? "For slippery surfaces or few handholds" : "In rough water"}, the DM may call for
        a DC 15 Strength (Athletics) check even with a special speed. Roll first, then record completed travel separately.</small>
      <button type="button" disabled={!!blocked} onClick={() => submit(true)}>
        {review ? "Request Athletics check" : "Roll Athletics"} · DC 15
      </button>
    </>}
    {correction ? <p>Changes only the spent total. Correct Prone separately in Conditions.</p>
      : <p>{step === "stand" ? "Half Speed, rounded down. " : ""}Cost {cost} ft
        {moving && (!jumping || fixed) && !blocked && ` · ${remaining - cost} ft left after travel`} · No action required</p>}
    <button type="button" disabled={!!blocked} onClick={() => submit()}>{review ? "Send to DM" : names[step]}</button>
    {blocked && <small>{blocked}</small>}
    {error && <p role="alert">{error}</p>}
  </fieldset>;
}
