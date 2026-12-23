import { useState } from "react";
import { apiUrl, postJson } from "../api/client";
import type { CharacterSheet, MovementAction, MovementRate } from "../types";
import type { MarkContext } from "./MarkControl";

type Props = MarkContext & {
  sheet: CharacterSheet;
  actionAvailable: boolean;
  bonusAvailable: boolean;
  isDm: boolean;
};

function DepartureCheck({ path, turnId, playerKey }: { path: string; turnId?: string; playerKey: string }) {
  const [result, setResult] = useState("");
  const [busy, setBusy] = useState(false);
  return (
    <details>
      <summary>Check Opportunity Attack</summary>
      <p>Check each attacker immediately before the move. Use their melee reach and senses.</p>
      <form onChange={() => setResult("")} onSubmit={async event => {
        event.preventDefault();
        const facts = Object.fromEntries(new FormData(event.currentTarget)) as Record<string, string>;
        setBusy(true);
        try {
          const response = await fetch(apiUrl(path + "/departure", { turnId, playerKey, ...facts }));
          if (!response.ok) throw new Error();
          setResult((await response.json()).provokes
            ? "Provokes. An eligible attacker can spend a Reaction now for one melee weapon attack or Unarmed Strike. Resolve at the table before moving."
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
            <option value="displaced">Moved without using any of those</option>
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
    </details>
  );
}

export function MovementControl({ roomId, playerKey, turnId, sheet, disabled, reload, actionAvailable, bonusAvailable, isDm }: Props) {
  const path = `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}`;
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);
  const [mode, setMode] = useState("speed");
  const rates: MovementRate[] = [{ mode: "speed", feet: sheet.speed }, ...sheet.specialSpeeds];
  const chosen = rates.find(rate => rate.mode === mode) ?? rates[0];
  const extra = sheet.dashes.reduce((total, dash) => total + dash.feet, 0);
  async function take(action: MovementAction, bonus: boolean) {
    setBusy(true);
    setError(false);
    try {
      await postJson(path + "/movement", { playerKey, turnId, action, bonus, mode: action === "dash" ? chosen.mode : undefined });
    } catch {
      setError(true);
    } finally {
      setBusy(false);
      await reload();
    }
  }
  return (
    <section aria-label="Movement">
      <p>Speed {sheet.speed} ft{sheet.dashes.length > 0 &&
        <> · Dash +{extra} ft this turn ({sheet.dashes.map(d => d.mode + " " + d.feet).join(" + ")})</>}
        {sheet.disengaged && " · Disengaged for the rest of this turn"}</p>
      <div className="roll-action-buttons">
        {rates.length > 1 && <label>Dash speed <select value={chosen.mode} onChange={e => setMode(e.target.value)}>
          {rates.map(rate => <option key={rate.mode} value={rate.mode}>{rate.mode} · {rate.feet} ft</option>)}
        </select></label>}
        <button type="button" disabled={disabled || busy || !actionAvailable} onClick={() => take("dash", false)}>Dash</button>
        <button type="button" disabled={disabled || busy || !actionAvailable} onClick={() => take("disengage", false)}>Disengage</button>
        {sheet.bonusMovementActions.map(action => (
          <button key={action} type="button" disabled={disabled || busy || !bonusAvailable} onClick={() => take(action, true)}>
            {action === "dash" ? "Dash" : "Disengage"} · Bonus Action
          </button>
        ))}
      </div>
      <small>Dash adds {chosen.feet} ft of movement this turn. Disengage prevents movement from provoking Opportunity Attacks until turn end.
        Track distance and terrain at the table. Subtract distance already moved when switching speeds. Zero Speed still prevents movement.</small>
      {error && <p role="alert">Could not take that action. Check the turn, conditions and available actions.</p>}
      {isDm && <DepartureCheck key={String(sheet.disengaged)} path={path} playerKey={playerKey} turnId={turnId} />}
    </section>
  );
}
