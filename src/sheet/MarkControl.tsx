import { useState } from "react";
import { formatElapsed } from "./TimeSettings";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";

export type MarkContext = {
  roomId: string;
  playerKey: string;
  sheets: CharacterSheet[];
  turnId?: string;
  reload: () => Promise<void>;
  disabled: boolean;
};

type Props = MarkContext & {
  sheet: CharacterSheet;
  castKey: string;
  slot?: number;
  canCast: boolean;
};

export function MarkControl({ roomId, playerKey, sheets, turnId, reload, disabled, sheet, castKey, slot, canCast }: Props) {
  const [selected, select] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const active = sheet.activeConcentration?.spellId === "hunterSMark" ? sheet.activeConcentration : undefined;
  const creatures = sheets.filter(s => s.kind === TokenKind.CHARACTER || s.tradeOpen != null);
  const marked = creatures.find(s => s.id === active?.markedTargetId);
  const target = creatures.find(s => s.id === selected);

  async function submit(action: "cast" | "move" | "end") {
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/mark/${action}`,
        { playerKey, turnId, targetSheetId: target?.id, castKey, spellSlotLevel: action === "cast" ? slot : undefined });
      select("");
    } catch {
      setError("Could not update the mark. Check the turn, target and available resources.");
    } finally {
      await reload();
      setBusy(false);
    }
  }

  return (
    <fieldset className="attack-list" disabled={disabled || busy}>
      <legend>{active ? `Marked · ${marked?.name ?? "Unknown creature"}` : "Hunter’s Mark"}</legend>
      {active && <small>Up to {formatElapsed(active.markSeconds ?? (active.markHours ?? 1) * 3600)} left. End the mark if unrecorded time expires it.</small>}
      <small>Confirm sight and range (90 ft). Casting requires speech and ends any current concentration.</small>
      <select aria-label="Mark target" value={target?.id ?? ""} onChange={e => select(e.target.value)}>
        <option value="">Choose a creature</option>
        {creatures.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select>
      <button disabled={!canCast || !target} onClick={() => submit("cast")}>{active ? "Recast mark" : "Cast mark"}</button>
      {active?.canMoveMark && <button disabled={!target || target.id === active.markedTargetId}
        onClick={() => submit("move")}>Move mark · Bonus Action</button>}
      {active && <button onClick={() => submit("end")}>End mark</button>}
      {error && <small role="alert">{error}</small>}
    </fieldset>
  );
}
