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

function protection(sheet: CharacterSheet) {
  return sheet.descent && !sheet.suppressedConditions.includes(sheet.descent.condition) ? sheet.descent : undefined;
}

export function descentLabel(sheet: CharacterSheet) {
  const state = protection(sheet);
  if (!state) return "";
  const remaining = state.remaining ? state.remaining + " ft remaining · " : "";
  return remaining + state.rate + " ft per round · " + state.rounds + " rounds of protection left";
}

export function FallControl({ roomId, sheet, turnId, playerKey, encounter, disabled, review, reload, done }: Props) {
  const [cause, setCause] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const landing = useLanding(sheet, encounter?.participantStates, !encounter || encounter.status === "active");
  const flight = cause === "flight";
  const hover = cause === "hover";
  const blocked = !cause || hover || (flight && !sheet.flightLoss) || landing.blocked;
  async function submit() {
    if (busy || disabled || blocked) return;
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/fall`,
        { playerKey, turnId, feet: landing.feet, entry: landing.entry, flying: flight });
      done?.();
      setCause("");
      landing.reset();
    } catch {
      setError("Check the current turn, flight conditions and availability of the Reaction.");
    } finally {
      await reload();
      setBusy(false);
    }
  }
  return <fieldset disabled={disabled || busy}>
    <legend>Resolve fall · {sheet.name}</legend>
    {protection(sheet)?.remaining ? landing.fields : <>
    <label>Cause <select value={cause} onChange={e => setCause(e.target.value)}>
      <option value="">Choose a cause</option>
      <option value="other">{sheet.weather?.aloft ? "Strong Wind or other confirmed fall" : "Other fall confirmed by the table"}</option>
      <option value="flight">Flying without hover</option>
      <option value="hover">Flying with hover</option>
    </select></label>
    {sheet.weather?.aloft && <p>Strong Wind requires landing or falling at turn end even with Hover. Select the confirmed fall above.</p>}
    {hover && <p>Hover lets you stay aloft through Prone, Incapacitated or zero Fly Speed.</p>}
    {flight && <p>{sheet.flightLoss ? sheet.flightLoss + " · resolve one fall."
      : "No flight loss from Prone, Incapacitated or zero Fly Speed."}</p>}
    {!hover && (!flight || sheet.flightLoss) && <>
      {landing.fields}
      <button type="button" disabled={!!blocked} onClick={submit}>{review ? "Send to DM" : protection(sheet) ? "Begin descent" : "Resolve landing"}</button>
    </>}
    </>}
    {error && <p role="alert">{error}</p>}
  </fieldset>;
}

export function useLanding(sheet: CharacterSheet, participants?: EncounterState["participantStates"], active = true) {
  const [distance, setDistance] = useState("10");
  const [entry, setEntry] = useState("dry");
  const feet = Number(distance);
  const count = Math.min(20, Math.floor(feet / 10));
  const state = protection(sheet);
  if (state) {
    const valid = Number.isSafeInteger(feet) && feet > 0;
    const liquid = entry === "protectedLiquid";
    return {
      feet, entry: liquid ? "protectedLiquid" : "protected", reset: () => setEntry("dry"),
      blocked: !valid || !!state.remaining,
      fields: <>
        <p>{descentLabel(sheet)}</p>
        {state.remaining ? <small>Descent in progress. Advance rounds or DM time to continue.</small> : <>
          <label>Distance to landing<input type="number" min={1} step={1} value={distance}
            onChange={e => setDistance(e.target.value)} /></label>
          <label>Landing <select value={liquid ? "protectedLiquid" : "protected"} onChange={e => setEntry(e.target.value)}>
            <option value="protected">Dry ground</option>
            <option value="protectedLiquid">Liquid</option>
          </select></label>
          <small>Confirm the full drop. Descend up to {state.rate} ft now and again each round.
            {valid && (feet <= state.rate * state.rounds
              ? " Landing ends protection without fall damage."
              : " Protection expires before landing. Resolve impact separately.")}</small>
        </>}
      </>
    };
  }
  const reaction = participants?.find(s => s.participantId === sheet.id)
    ?.resources.find(r => r.resource === "reaction")?.current;
  const canReact = sheet.entryConditionAllowsReaction && (!participants || (active && !!reaction));
  const reduction = sheet.features.find(f => f.mechanics?.fallReactionReduction)?.mechanics?.fallReactionReduction;
  const slow = entry === "slowDry" || entry === "slowLiquid";
  const attempting = entry === "athletics" || entry === "acrobatics";
  return {
    feet, entry, reset: () => setEntry("dry"),
    blocked: !Number.isSafeInteger(feet) || feet < 1 || ((attempting || slow) && !canReact) || (slow && !reduction) || entry === "protectedLiquid",
    fields: <>
      <label>Feet fallen<input type="number" min={1} step={1} value={distance} onChange={e => setDistance(e.target.value)} /></label>
      <label>Landing <select value={entry} onChange={e => setEntry(e.target.value)}>
        <option value="dry">Dry ground</option>
        {!!reduction && <option value="slowDry" disabled={!canReact}>Dry ground · Reaction · Slow Fall</option>}
        <option value="liquid">Liquid · no Reaction</option>
        {!!reduction && <option value="slowLiquid" disabled={!canReact}>Liquid · Reaction · Slow Fall</option>}
        <option value="athletics" disabled={!canReact}>Liquid · Reaction · Strength (Athletics)</option>
        <option value="acrobatics" disabled={!canReact}>Liquid · Reaction · Dexterity (Acrobatics)</option>
      </select></label>
      {!canReact && <small>No Reaction available for this fall.</small>}
      {!!reduction && canReact && <small>Slow Fall reduces damage by up to {reduction}. Choose before rolling.
        It uses your Reaction even at zero damage and replaces the liquid entry check.</small>}
      {attempting && <p>Enter head or feet first. DC 15 for half damage. The Reaction is spent even on failure.</p>}
      <p>{Number.isSafeInteger(feet) && feet > 0 ? count ? count + "d6 Bludgeoning" : "No damage" : "Enter whole feet"} · Prone if damage is taken</p>
      <small>Confirm distance and resolve any fall prevention first. Falling does not provoke Opportunity Attacks.</small>
    </>
  };
}
