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
  return sheet.descentRates?.length ? sheet.descent : undefined;
}

export function descentLabel(sheet: CharacterSheet) {
  const state = protection(sheet);
  const pending = sheet.delayedImpact;
  if (pending) return "Impact pending · " + pending.remaining + " ft remaining" +
    (pending.reduction ? " · Slow Fall up to " + pending.reduction : "");
  if (!state) return "";
  const remaining = state.remaining ? state.remaining + " ft remaining · " : "";
  const worn = sheet.equipment.filter(i => state.worn.includes(i.id)).map(i => i.name);
  const duration = worn.length ? worn.join(" + ") + " · while worn" +
    (state.rounds ? " · spell " + state.rounds + " rounds left" : "") : state.rounds + " rounds of protection left";
  const rate = (sheet.descentRates?.length ?? 0) > 1 && !state.chosenRate
    ? "DM rate needed" : state.rate + " ft per round";
  return remaining + rate + " · " + duration +
    (state.reduction ? " · Slow Fall up to " + state.reduction : "");
}

export function FallControl(props: Props) {
  return <FallForm key={props.sheet.delayedImpact?.id ?? props.sheet.id} {...props} />;
}

function FallForm({ roomId, sheet, turnId, playerKey, encounter, disabled, review, reload, done }: Props) {
  const pending = sheet.delayedImpact;
  const [cause, setCause] = useState(pending ? "other" : "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const landing = useLanding(sheet, encounter?.participantStates, !encounter || encounter.status === "active");
  const flight = cause === "flight";
  const hover = cause === "hover";
  const blocked = !cause || hover || (flight && !sheet.flightLoss) || landing.blocked;
  async function chooseRate(rate: number) {
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/descent-rate`,
        { playerKey, turnId, rate, routeId: sheet.descent?.routeId });
    } catch {
      setError("Check the current fall and available rates.");
    } finally {
      await reload();
      setBusy(false);
    }
  }
  async function submit(cancel = false) {
    if (busy || disabled || (blocked && !cancel)) return;
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/fall`,
        { playerKey, turnId, feet: cancel ? 0 : landing.feet, entry: cancel ? "cancel" : landing.entry,
          impactId: pending?.id, flying: flight });
      done?.();
      // A declined proposal leaves this same impact open for resubmission.
      if (!pending) {
        setCause("");
        landing.reset();
      }
    } catch {
      setError("Check the current turn, flight conditions and availability of the Reaction.");
    } finally {
      await reload();
      setBusy(false);
    }
  }
  return <fieldset disabled={disabled || busy}>
    <legend>Resolve fall · {sheet.name}</legend>
    {playerKey === "dm" && (sheet.descentRates?.length ?? 0) > 1 &&
      <div>Confirm the applicable rate {sheet.descentRates?.map(rate =>
        <button type="button" key={rate} aria-pressed={sheet.descent?.chosenRate === rate}
          onClick={() => chooseRate(rate)}>{rate} ft per round</button>)}</div>}
    {protection(sheet)?.remaining ? landing.fields : <>
    {!pending && <>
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
    </>}
    {!hover && (!flight || sheet.flightLoss) && <>
      {landing.fields}
      <button type="button" disabled={!!blocked} onClick={() => submit()}>{review ? "Send to DM" : protection(sheet) ? "Begin descent" : "Resolve landing"}</button>
    </>}
    </>}
    {pending && playerKey === "dm" && !sheet.descent &&
      <button type="button" onClick={() => submit(true)}>Clear pending fall without damage</button>}
    {error && <p role="alert">{error}</p>}
  </fieldset>;
}

export function useLanding(sheet: CharacterSheet, participants?: EncounterState["participantStates"], active = true) {
  const reaction = participants?.find(s => s.participantId === sheet.id)
    ?.resources.find(r => r.resource === "reaction")?.current;
  const canReact = sheet.entryConditionAllowsReaction && (!participants || (active && !!reaction));
  const reduction = sheet.features.find(f => f.mechanics?.fallReactionReduction)?.mechanics?.fallReactionReduction;
  const pending = sheet.delayedImpact;
  const [distance, setDistance] = useState(String(pending?.distance || pending?.remaining || 10));
  const [entry, setEntry] = useState(pending?.liquid ? "liquid" : "dry");
  const [first, setFirst] = useState(false);
  const feet = Number(distance);
  const count = Math.min(20, Math.floor(feet / 10));
  const state = protection(sheet);
  if (state) {
    if ((sheet.descentRates?.length ?? 0) > 1 && !state.chosenRate) {
      return {feet, entry: "protected", reset: () => setEntry("dry"), blocked: true,
        fields: <p>Different descent rates apply. Ask the DM to choose a rate in Resolve fall before advancing time.</p>};
    }
    const valid = Number.isSafeInteger(feet) && feet > 0;
    const selected = entry.startsWith("protected") ? entry : "protected";
    const spend = selected.startsWith("protectedSlow");
    return {
      feet, entry: selected, reset: () => setEntry("dry"),
      blocked: !valid || !!state.remaining || (spend && (!canReact || !reduction)),
      fields: <>
        <p>{descentLabel(sheet)}</p>
        {state.remaining ? <small>Descent in progress. Advance rounds or DM time to continue.</small> : <>
          <label>Distance to landing<input type="number" min={1} step={1} value={distance}
            onChange={e => setDistance(e.target.value)} /></label>
          <label>Landing <select value={selected} onChange={e => setEntry(e.target.value)}>
            <option value="protected">Dry ground</option>
            <option value="protectedLiquid">Liquid</option>
            {!!reduction && <option disabled={!canReact} value="protectedSlow">Dry ground · Reaction · Slow Fall</option>}
            {!!reduction && <option disabled={!canReact} value="protectedSlowLiquid">Liquid · Reaction · Slow Fall</option>}
          </select></label>
          {!!reduction && <small>{canReact
            ? "Choose Slow Fall now to reduce any later damage by up to " + reduction + ". A safe landing still spends the Reaction."
            : "No Reaction available for Slow Fall."}</small>}
          <small>Confirm the full drop. Descend up to {state.rate} ft now and again each round.
            {state.worn.length ? " Protection continues while worn and attuned." : valid && (feet <= state.rate * state.rounds
              ? " Landing ends protection without fall damage."
              : " Protection expires before landing. Resolve impact separately.")}</small>
        </>}
      </>
    };
  }
  const slow = entry === "slowDry" || entry === "slowLiquid";
  const attempting = entry === "athletics" || entry === "acrobatics";
  return {
    feet, entry: attempting && pending?.reduction && first ? entry + "First" : entry, reset: () => setEntry("dry"),
    blocked: !Number.isSafeInteger(feet) || feet < 1 || ((attempting || slow) && !canReact) || (slow && !reduction) || entry.startsWith("protected"),
    fields: <>
      {pending && <p>{descentLabel(sheet)}. Confirm the distance that counts for damage.
        {pending.reduction ? " Slow Fall was already spent." : " The fall has already started."}</p>}
      <label>Feet fallen<input type="number" min={1} step={1} value={distance} onChange={e => setDistance(e.target.value)} /></label>
      <label>Landing <select value={entry} onChange={e => setEntry(e.target.value)}>
        <option value="dry">Dry ground</option>
        {!pending && !!reduction && <option value="slowDry" disabled={!canReact}>Dry ground · Reaction · Slow Fall</option>}
        <option value="liquid">Liquid · no Reaction</option>
        {!pending && !!reduction && <option value="slowLiquid" disabled={!canReact}>Liquid · Reaction · Slow Fall</option>}
        <option value="athletics" disabled={!canReact}>Liquid · Reaction · Strength (Athletics)</option>
        <option value="acrobatics" disabled={!canReact}>Liquid · Reaction · Dexterity (Acrobatics)</option>
      </select></label>
      {!canReact && <small>No Reaction available for this fall.</small>}
      {!pending && !!reduction && canReact && <small>Slow Fall reduces damage by up to {reduction}. Choose before rolling.
        It uses your Reaction even at zero damage and replaces the liquid entry check.</small>}
      {attempting && !!pending?.reduction && <label>Order agreed with the turn controller
        <select value={first ? "liquid" : "slow"} onChange={e => setFirst(e.target.value === "liquid")}>
          <option value="slow">Slow Fall then halve</option>
          <option value="liquid">Halve then Slow Fall</option>
        </select>
      </label>}
      {attempting && <p>Enter head or feet first. DC 15 for half damage. The Reaction is spent even on failure.</p>}
      <p>{Number.isSafeInteger(feet) && feet > 0 ? count ? count + "d6 Bludgeoning" : "No damage" : "Enter whole feet"} · Prone if damage is taken</p>
      <small>Confirm distance and resolve any fall prevention first. Falling does not provoke Opportunity Attacks.</small>
    </>
  };
}
