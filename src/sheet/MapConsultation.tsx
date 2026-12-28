import { useState } from "react";
import type { CharacterSheet } from "../types";

export function useMapConsultation(sheet: CharacterSheet, enabled: boolean, scope: string) {
  const [selected, select] = useState("");
  const [confirmed, confirm] = useState(false);
  const maps = sheet.equipment.filter(item =>
    item.definitionId === "map" && item.slot === "carried" && item.quantity > 0 && item.itemType === "gear");
  const stale = selected !== "shared" && !maps.some(item => item.id === selected);
  const invalid = enabled && !!selected && (stale || !confirmed);
  function reset() {
    select("");
    confirm(false);
  }
  const control = enabled && <fieldset>
    <legend>{scope} · Wisdom (Survival)</legend>
    <label>Map for wayfinding <select value={selected} onChange={e => { select(e.target.value); confirm(false); }}>
      <option value="">No Map bonus</option>
      {maps.map(item => <option key={item.id} value={item.id}>
        {item.name}{maps.length > 1 ? " #" + item.id.slice(-6) : ""}
      </option>)}
      <option value="shared">Shared or table-provided Map</option>
      {selected && stale && <option value={selected} disabled>Map no longer carried</option>}
    </select></label>
    {selected && !stale && <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
      I consulted this accurate Map to find my way in the place it depicts (+5).</label>}
  </fieldset>;
  return {control, invalid, reset, unconfirm:() => confirm(false), params:enabled && selected && !invalid ? {mapItem:selected, wayfinding:true} : {}};
}
