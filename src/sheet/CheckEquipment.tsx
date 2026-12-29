import { useState } from "react";
import type { CharacterSheet } from "../types";

export function useCheckEquipment(sheet: CharacterSheet, kind: "map" | "crowbar" | undefined, scope: string) {
  const [selected, select] = useState("");
  const [confirmed, confirm] = useState(false);
  const map = kind === "map";
  const items = sheet.equipment.filter(item =>
    item.definitionId === kind && item.slot === "carried" && item.quantity > 0 && item.itemType === "gear");
  const stale = (!map || selected !== "shared") && !items.some(item => item.id === selected);
  const enabled = map || (kind === "crowbar" && (!!selected || items.length > 0));
  const invalid = enabled && !!selected && (stale || !confirmed);
  function reset() {
    select("");
    confirm(false);
  }
  const control = enabled && <fieldset>
    <legend>{scope} · {map ? "Wisdom (Survival)" : "Strength"}</legend>
    <label>{map ? "Map for wayfinding" : "Crowbar for leverage"} <select value={selected} onChange={e => { select(e.target.value); confirm(false); }}>
      <option value="">{map ? "No Map bonus" : "No Crowbar"}</option>
      {items.map(item => <option key={item.id} value={item.id}>
        {item.name}{items.length > 1 ? " #" + item.id.slice(-6) : ""}
      </option>)}
      {map && <option value="shared">Shared or table-provided Map</option>}
      {selected && stale && <option value={selected} disabled>{map ? "Map" : "Crowbar"} no longer carried</option>}
    </select></label>
    {selected && !stale && <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
      {map ? "I consulted this accurate Map to find my way in the place it depicts (+5)." :
        "I have a free hand and am using the Crowbar where leverage applies (Advantage)."}</label>}
  </fieldset>;
  const params = !enabled || !selected || invalid ? {} :
    map ? {mapItem:selected, wayfinding:true} : {crowbar:selected, leverage:true};
  return {control, invalid, reset, unconfirm:() => confirm(false), params};
}
