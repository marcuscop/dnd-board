import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import { cleanName } from "./sheetUtils";
import type { MarkContext } from "./MarkControl";

type Props = MarkContext & { sheet: CharacterSheet; hasBonus: boolean };

export function ResourceExchange({ roomId, playerKey, sheet, turnId, reload, disabled, hasBonus }: Props) {
  const [key, select] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, show] = useState("");
  const options = sheet.exchanges ?? [];
  const choice = options.find(o => o.key === key) ?? options[0];
  if (!choice && !message) return null;

  async function submit() {
    setBusy(true);
    try {
      const result = await postJson<{outcome: string}>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/exchange/${encodeURIComponent(choice.key)}`,
        { playerKey, turnId });
      show(result.outcome);
    } catch {
      show("Exchange unavailable. Check the turn and resource balances.");
    } finally {
      await reload();
      setBusy(false);
    }
  }

  return <fieldset className="attack-list" disabled={disabled || busy}>
    <legend>Exchange resources</legend>
    {choice && <>
      <select aria-label="Resource exchange" value={choice.key} onChange={e => select(e.target.value)}>
        {options.map(o => <option key={o.key} value={o.key}>{o.label}</option>)}
      </select>
      <small>{choice.activation === "special" ? "No action required" : cleanName(choice.activation)}
        {choice.temporary && " · Extra capacity expires at the end of a Long Rest"}</small>
      <button disabled={choice.activation === "bonusAction" && !hasBonus} onClick={submit}>Confirm exchange</button>
    </>}
    {message && <small role="status">{message}</small>}
  </fieldset>;
}
