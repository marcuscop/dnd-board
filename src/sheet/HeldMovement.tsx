import { useState } from "react";
import { TokenKind, type CharacterSheet } from "../types";
import { sizes, SizeChoice } from "./OccupiedSpace";

export function useHeldMovement(sheet: CharacterSheet, sheets: CharacterSheet[], moving: boolean) {
  const [chosen, choose] = useState<Record<string, string>>({});
  const [size, setSize] = useState("");
  const mover = sheet.creatureSize || size;
  const held = sheets.filter(s => (s.kind === TokenKind.CHARACTER || s.tradeOpen != null) &&
    sheet.grapples?.some(g => g.sourceId === sheet.id && g.targetId === s.id) &&
    s.conditions.includes("grappled") && !s.suppressedConditions.includes("grappled"));
  const selected = held.filter(s => Object.hasOwn(chosen, s.id));
  const active = moving && Object.keys(chosen).length > 0;
  const passengers = Object.fromEntries(selected.map(s => [s.id, s.creatureSize || chosen[s.id]]));
  const wrestler = sheet.features.some(f => f.id === "grappler");
  function exemption(other: string) {
    const gap = sizes.indexOf(mover) - sizes.indexOf(other);
    if (other === "tiny" || gap >= 2) return "Size exemption";
    if (wrestler && gap >= 0) return "Fast Wrestler";
    return "";
  }
  const stale = selected.length !== Object.keys(chosen).length;
  const reason = !active ? "" : stale ? "A hold changed. Clear the selection."
    : !mover || Object.values(passengers).includes("") ? "Confirm sizes for grapple movement." : "";
  const charges = active && !reason ? selected.filter(s => !exemption(passengers[s.id])).map(s => s.name) : [];
  function reset() { choose({}); setSize(""); }
  return { active, reason, charges, reset, body: active ? { mover, passengers } : undefined,
    control: (held.length > 0 || stale) && <fieldset>
      <legend>Drag or carry grappled creatures</legend>
      {held.map(s => <label key={s.id}><input type="checkbox" checked={Object.hasOwn(chosen, s.id)}
        onChange={e => {
          const next = { ...chosen };
          if (e.target.checked) next[s.id] = "";
          else delete next[s.id];
          choose(next);
        }} />Move {s.name} with me</label>)}
      {stale && <button type="button" onClick={reset}>Clear selection</button>}
      {active && <SizeChoice label="Grappler size" fixed={!!sheet.creatureSize} value={mover} change={setSize} />}
      {selected.map(s => <div key={s.id}>
        <SizeChoice label={s.name + " size"} fixed={!!s.creatureSize} value={passengers[s.id]}
          change={value => choose({ ...chosen, [s.id]: value })} />
        {mover && passengers[s.id] && <small>{exemption(passengers[s.id]) || "+1 ft per foot moved"}</small>}
      </div>)}
      <small>Check reach for each hold. Release if separated. Only check departures for the mover.
        Confirm combined weight separately.</small>
    </fieldset> };
}
