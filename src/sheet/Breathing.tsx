import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function breathLabel(sheet: CharacterSheet) {
  const state = sheet.breathing;
  if (!state) return "";
  const status = sheet.conditions.includes("dead") ? "No air" : state.remaining
    ? `Holding breath · ${state.remaining} ${state.remaining === 1 ? "round" : "rounds"} left` : "Suffocating";
  return status + (state.levels ? ` · ${state.levels} Exhaustion from suffocation` : "");
}

export function Breathing({ sheet, inInitiative, roomId, playerKey, disabled, reload }: MarkContext & {
  sheet: CharacterSheet; inInitiative: boolean;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [elapsed, setElapsed] = useState("1");
  const state = sheet.breathing;
  const dead = sheet.conditions.includes("dead");
  const rounds = Number(elapsed);
  async function update(action: string) {
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/breathing`,
        { playerKey, action, revision: state?.revision, rounds: action === "elapse" ? rounds : undefined });
      setElapsed("1");
      await reload();
    } catch {
      setError("Could not change breathing. Check the current turn and any pending decisions.");
      await reload();
    } finally {
      setBusy(false);
    }
  }
  if (dead && !state) return null;
  return <details>
    <summary>Breathing{state && " · " + breathLabel(sheet)}</summary>
    <fieldset className="roll-action-buttons" disabled={disabled || busy}>
      <legend>Air supply</legend>
      {!dead && !state && <button type="button" onClick={() => update("hold")}>Hold breath</button>}
      {!dead && (!state || state.remaining > 0) &&
        <button type="button" onClick={() => update("choke")}>Choking now</button>}
      {state && <button type="button" onClick={() => update("resume")}>Restore air</button>}
      {!dead && state && !inInitiative && <>
        <label>Elapsed rounds <input type="number" min={1} max={1000} value={elapsed}
          onChange={e => setElapsed(e.target.value)} /></label>
        <button type="button" disabled={!Number.isInteger(rounds) || rounds < 1 || rounds > 1000}
          onClick={() => update("elapse")}>Advance time</button>
      </>}
      <small>{dead ? "Restoring air cannot revive the dead." : <>
        {inInitiative ? "Breath advances at turn end." : "One round is 6 seconds."}
        {" "}Choking skips held breath. Each suffocating turn adds one Exhaustion. Six total levels cause death.
      </>}</small>
    </fieldset>
    {error && <p role="alert">{error}</p>}
  </details>;
}
