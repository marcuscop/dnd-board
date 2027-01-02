import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

type Props = MarkContext & { sheet: CharacterSheet; slotUsed: boolean; quickened: boolean };

export function TableCasting({ roomId, playerKey, sheet, turnId, reload, disabled, slotUsed, quickened }: Props) {
  const [busy, setBusy] = useState(false);
  const [message, show] = useState("");
  const active = sheet.activeConcentration;
  const options = sheet.tableCasts ?? [];
  const ritualBlock = active?.ritualActionsLeft && options.find(o => o.key === "ritual-" + active.spellId)?.castBlock;
  const [selected, select] = useState("");
  const option = options.find(o => o.key === selected) ?? options[0];

  async function submit(key: string, spellSlotLevel?: number) {
    setBusy(true);
    show("");
    try {
      const result = await postJson<{outcome?: string}>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/casting/${encodeURIComponent(key)}`,
        { playerKey, turnId, spellSlotLevel });
      show(result.outcome ?? "Waiting for a decision.");
    } catch {
      show("Casting unavailable. Check your turn, action, equipment and resources.");
    } finally {
      await reload();
      setBusy(false);
    }
  }

  if (!option && !active?.ritualActionsLeft && !message) return null;
  return <fieldset className="attack-list" disabled={disabled || busy}>
    <legend>Magic action</legend>
    {active?.ritualActionsLeft && <>
      <strong>{active.spellName} · Ritual in progress</strong>
      <small>Maintain concentration. {active.ritualActionsLeft} Magic actions left. Missing a turn ends the ritual.</small>
      {ritualBlock && <small>{ritualBlock}</small>}
      <button disabled={!!ritualBlock || (!!turnId && active.ritualTurn === turnId)} onClick={() => submit("continue")}>
        {turnId ? "Continue ritual" : "Finish after remaining time has elapsed"}
      </button>
      <button onClick={() => submit("stop")}>Stop ritual</button>
    </>}
    {option && <>
      <select aria-label="Casting source" value={option.key} onChange={e => select(e.target.value)}>
        {options.map(o => <option key={o.key} value={o.key}>{o.label}</option>)}
      </select>
      <small>{option.requirement}</small>
      <small>{option.effect}</small>
      {option.castBlock && <small>{option.castBlock}</small>}
      <button disabled={!!option.castBlock || quickened || (slotUsed && !!option.slot)}
        onClick={() => submit(option.key, option.slot ?? undefined)}>Cast · {option.label}</button>
    </>}
    {message && <small role="status">{message}</small>}
  </fieldset>;
}
