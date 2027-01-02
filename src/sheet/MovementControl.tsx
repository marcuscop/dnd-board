import { useState } from "react";
import { apiUrl, postJson } from "../api/client";
import { TravelControl } from "./TravelControl";
import { OpportunityAttack } from "./OpportunityAttack";
import type { CharacterSheet, EncounterState, MovementAction, MovementRate } from "../types";
import type { MarkContext } from "./MarkControl";

type Props = MarkContext & {
  sheet: CharacterSheet;
  current: boolean;
  review: boolean;
  actionAvailable: boolean;
  bonusAvailable: boolean;
  isDm: boolean;
  participants: EncounterState["participantStates"];
};

function DepartureCheck({ path, turnId, playerKey, sheet, sheets, participants, reload }:
  Pick<Props, "turnId" | "playerKey" | "sheet" | "sheets" | "participants" | "reload"> & { path: string }) {
  const [trigger, setTrigger] = useState<Record<string, string> | null>(null);
  function reset() { setTrigger(null); setResult(""); }
  const [result, setResult] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <details>
      <summary>Check Opportunity Attack</summary>
      <p>Check each attacker immediately before the move. Use their melee reach and senses.</p>
      <form onChange={reset} onSubmit={async event => {
        event.preventDefault();
        const facts = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
        setBusy(true);
        try {
          const response = await fetch(apiUrl(path + "/departure", { turnId, playerKey, ...facts }));
          if (!response.ok) throw new Error();
          const { provokes } = await response.json();
          setTrigger(provokes ? facts : null);
          setResult(provokes
            ? "Provokes. Resolve one eligible Reaction before moving. Recheck the exit after each attack."
            : "No ordinary Opportunity Attack for this movement.");
        } catch {
          setResult("Could not check this movement. Refresh the turn and retry.");
        } finally {
          setBusy(false);
        }
      }}>
        <fieldset disabled={busy} className="roll-action-buttons">
          <legend>Ordinary movement rules</legend>
          <label>Movement source <select name="departure" required defaultValue="">
            <option value="" disabled>Choose</option>
            <option value="own">Mover’s speed, action, Bonus Action or Reaction</option>
            <option value="teleport">Teleport</option>
            <option value="displaced">Moved without using any of those{sheet.travelingWith && " · Step of the Wind passenger"}</option>
          </select></label>
          <label>Leaving reach? <select name="leaves" required defaultValue="">
            <option value="" disabled>Choose</option><option value="true">Yes</option><option value="false">No</option>
          </select></label>
          <label>Attacker sees mover? <select name="visible" required defaultValue="">
            <option value="" disabled>Choose</option><option value="true">Yes</option><option value="false">No</option>
          </select></label>
          <button>Check departure</button>
        </fieldset>
        {result && <p role="status">{result}</p>}
      </form>
      {trigger && <OpportunityAttack path={path} turnId={turnId} playerKey={playerKey} facts={trigger} mover={sheet}
        actors={sheets} participants={participants} reload={reload} finish={reset} />}
    </details>
  );
}

export function MovementControl({ current, review, roomId, playerKey, turnId, sheet, sheets, participants, disabled, reload, actionAvailable, bonusAvailable, isDm }: Props) {
  const path = `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}`;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [mode, setMode] = useState("speed");
  const rates: MovementRate[] = [{ mode: "speed", feet: sheet.speed }, ...sheet.specialSpeeds];
  const chosen = rates.find(rate => rate.mode === mode) ?? rates[0];
  const mountId = participants.find(p => p.participantId === sheet.id)?.mountId;
  const extra = sheet.dashes.reduce((total, dash) => total + dash.feet, 0);
  function take(action: MovementAction, bonus: boolean) {
    return submit("movement", { action, bonus, mode: action === "dash" ? chosen.mode : undefined });
  }
  async function submit(route: string, params: Record<string, boolean | string | undefined>) {
    setBusy(true);
    setError(false);
    try {
      await postJson(path + "/" + route, { playerKey, turnId, ...params });
    } catch {
      setError(true);
    } finally {
      setBusy(false);
      await reload();
    }
  }
  return (
    <section aria-label="Movement">
      {sheet.compulsoryDash && <p>Dash and move away by the safest route unless there is nowhere to move. Confirm the route at End Turn.</p>}
      {(sheet.passengerId || sheet.travelingWith) && <p>Traveling with {sheets.find(s =>
        s.id === (sheet.passengerId ?? sheet.travelingWith))?.name} until turn end. Move both tokens together.
        Shared travel costs the passenger no movement and provokes no Opportunity Attacks.</p>}
      <p>Speed {sheet.speed} ft{sheet.dashes.length > 0 &&
        <> · Dash +{extra} ft this turn ({sheet.dashes.map(d => d.mode + " " + d.feet).join(" + ")})</>}
        {sheet.disengaged && " · Disengaged for the rest of this turn"}</p>
      <div className="roll-action-buttons">
        {rates.length > 1 && <label>Dash speed <select value={chosen.mode} onChange={e => setMode(e.target.value)}>
          {rates.map(rate => <option key={rate.mode} value={rate.mode}>{rate.mode} · {rate.feet} ft</option>)}
        </select></label>}
        <button type="button" disabled={disabled || busy || !actionAvailable} onClick={() => take("dash", false)}>Dash</button>
        <button type="button" disabled={disabled || busy || !actionAvailable} onClick={() => take("disengage", false)}>Disengage</button>
        {sheet.patientDefense && <>
          <button type="button" disabled={disabled || busy || !bonusAvailable} onClick={() => submit("patient-defense", { focused: false })}>
            {review && "Send to DM · "}{sheet.patientDefense.free}
          </button>
          <button type="button" disabled={disabled || busy || !bonusAvailable || !sheet.patientDefense.focus}
            onClick={() => submit("patient-defense", { focused: true })}>
            {review && "Send to DM · "}{sheet.patientDefense.focused}
          </button>
          {!sheet.speed && <small>No Dodge benefit at zero Speed.</small>}
        </>}
        {sheet.bonusMovementActions.map(action => (
          <button key={action} type="button" disabled={disabled || busy || !bonusAvailable} onClick={() => take(action, true)}>
            {action === "dash" ? "Dash" : "Disengage"} · Bonus Action
          </button>
        ))}
      </div>
      <small>Dash adds {chosen.feet} ft of movement this turn. Disengage prevents movement from provoking Opportunity Attacks until turn end.
        The DM judges the route and terrain. Zero Speed still prevents movement.</small>
      {mountId && <p>Mounted. Being carried does not provoke. Check the mount’s own departure. Dismount before traveling on foot.</p>}
      {current && <TravelControl participants={participants} mounted={!!mountId} key={sheet.movementSpent + "/" + sheet.conditions.includes("prone") + mountId}
        {...{ roomId, playerKey, turnId, sheet, sheets, disabled, reload, review }} />}
      {error && <p role="alert">Could not take that action. Check the turn, conditions and available actions.</p>}
      {isDm && <DepartureCheck key={String(sheet.disengaged)} path={path} playerKey={playerKey} turnId={turnId}
        sheet={sheet} sheets={sheets} participants={participants} reload={reload} />}
    </section>
  );
}
