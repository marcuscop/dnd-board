import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";

type Props = {
  sheet: CharacterSheet;
  roomId: string;
  playerKey: string;
  disabled: boolean;
  reload: () => Promise<void>;
};

export function NpcInitiative({ sheet, roomId, playerKey, disabled, reload }: Props) {
  const printed = sheet.printedInitiative;
  const [modifier, setModifier] = useState(printed?.modifier.toString() ?? "");
  const [score, setScore] = useState(printed?.score.toString() ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const valid = [modifier, score].every(value => /^[+-]?\d+$/.test(value.trim()) && Number.isSafeInteger(Number(value)));
  const save = async (reset: boolean) => {
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/npcs/initiative`, { playerKey }, {
        npc: sheet.id,
        initiative: reset ? null : { modifier: Number(modifier), score: Number(score) }
      });
      await reload();
    } catch {
      setError("Could not update Initiative. Check for a pending decision and try again.");
    } finally {
      setBusy(false);
    }
  };

  return <details className="npc-initiative">
    <summary>Set Initiative from a stat block</summary>
    <p>Enter the full modifier and the score in parentheses. Include any proficiency already printed. Changes apply to future rolls and scores.</p>
    <form onSubmit={event => { event.preventDefault(); if (valid && !disabled && !busy) void save(false); }}>
      <label>Initiative modifier<input disabled={busy || disabled} placeholder="+4" value={modifier}
        onChange={event => setModifier(event.target.value)} /></label>
      <label>Initiative score<input disabled={busy || disabled} placeholder="14" value={score}
        onChange={event => setScore(event.target.value)} /></label>
      <button disabled={!valid || busy || disabled}>Save Initiative</button>
      {printed && <button type="button" disabled={busy || disabled} onClick={() => void save(true)}>Use generated Initiative</button>}
    </form>
    {(modifier || score) && !valid && <small>Enter two whole numbers.</small>}
    {error && <p role="alert">{error}</p>}
  </details>;
}
