import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState, type MovementRate } from "../types";
import type { MarkContext } from "./MarkControl";
import { useCardTargets } from "./Targets";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter: EncounterState;
  review: boolean;
  targetedReview: boolean;
  done?: () => void;
};

export function StepWind({roomId, playerKey, sheet, sheets, encounter, review, targetedReview, disabled, reload, done}: Props) {
  const [mode, setMode] = useState("speed");
  const [focused, setFocused] = useState(false);
  const [target, setTarget] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const grant = sheet.stepWind;
  const states = encounter.participantStates;
  const available = encounter.status === "active" && encounter.currentParticipantId === sheet.id &&
    states.find(p => p.participantId === sheet.id)?.resources.some(r => r.resource === "bonusAction" && r.current > 0);
  const rates: MovementRate[] = [{mode:"speed", feet:sheet.speed}, ...sheet.specialSpeeds];
  const rate = rates.find(r => r.mode === mode) ?? rates[0];
  const candidates = sheets.filter(s => s.kind === TokenKind.CHARACTER && s.id !== sheet.id &&
    states.some(p => p.participantId === s.id) && !s.conditions.includes("dead") &&
    s.creatureSize !== "huge" && s.creatureSize !== "gargantuan");
  const canCarry = focused && grant?.passenger;
  const passenger = candidates.find(s => s.id === target);
  const blocked = !available || disabled || busy || !grant;
  useCardTargets(candidates, target ? [target] : [], id => setTarget(id === target ? "" : id),
    !!done && !!canCarry && !blocked);
  if (!grant) return null;
  return <form onSubmit={async event => {
    event.preventDefault();
    if (blocked || (target && !passenger)) return;
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/step-wind`,
        {playerKey, turnId: encounter.turnId}, {focused, mode: rate.mode, passenger: target || undefined, confirmed: !!target});
      done?.();
    } catch {
      setError("Check the turn, Focus, speed and passenger, then retry.");
    } finally {
      await reload();
      setBusy(false);
    }
  }}>
    <fieldset disabled={blocked}>
      <legend>Step of the Wind · Bonus Action</legend>
      {rates.length > 1 && <label>Step speed <select value={rate.mode} onChange={e => setMode(e.target.value)}>
        {rates.map(r => <option key={r.mode} value={r.mode}>{r.mode} · {r.feet} ft</option>)}
      </select></label>}
      <label><input type="checkbox" checked={focused} disabled={!grant.focus && !focused}
        onChange={e => { setFocused(e.target.checked); setTarget(""); }} />
        Spend 1 Focus for Disengage and double jump distance · {grant.focus} left</label>
      {canCarry && <>
        <label>Passenger <select value={target} onChange={e => setTarget(e.target.value)}>
          <option value="">Travel alone</option>
          {candidates.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
        </select></label>
        {target && <label key={target}><input type="checkbox" required />
          {passenger?.name} is willing, within 5 ft and Large or smaller.</label>}
      </>}
      <button disabled={(focused && !grant.focus) || (!!target && !passenger)}>
        {(review || (target && targetedReview)) && "Send to DM · "}Dash +{rate.feet} ft{focused && " + Disengage"}
      </button>
      {error && <small role="alert">{error}</small>}
    </fieldset>
  </form>;
}
