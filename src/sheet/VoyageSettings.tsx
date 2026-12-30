import { useState } from "react";
import type { RestTiming } from "../types";

export function voyageRequest(data: FormData) {
  return {
    vessel: data.get("vessel"), propulsion: data.get("propulsion"), wind: data.get("wind"),
    current: data.get("current") ?? "No significant current",
    crew: Number(data.get("crew")), passengers: Number(data.get("passengers")),
    private: data.has("private"), cargo: Number(data.get("cargo")), dailyHours: Number(data.get("dailyHours")),
    currentMph: data.has("currentMph") ? Number(data.get("currentMph")) : undefined,
    towMph: data.has("towMph") ? Number(data.get("towMph")) : undefined
  };
}

export function VoyageSettings({vessels}: Pick<RestTiming, "vessels">) {
  const [name, setName] = useState("Sailing Ship");
  const ship = vessels.find(v => v.name === name) ?? vessels[0];
  if (!ship) return null;
  return <>
    <label>Vessel <select name="vessel" value={ship.name} onChange={e => setName(e.target.value)}>
      {vessels.map(v => <option key={v.name}>{v.name}</option>)}
    </select></label>
    <Manifest key={ship.name} ship={ship} />
  </>;
}

function Manifest({ship}: {ship: RestTiming["vessels"][number]}) {
  const [cabin, setCabin] = useState(false);
  const [current, setCurrent] = useState("No significant current");
  const [wind, setWind] = useState("Ordinary");
  const [method, setMethod] = useState(ship.sails ? "Sail" : "Row");
  const capacity = cabin ? ship.private : ship.passengers;
  const upstream = current === "Against significant current";
  const sail = ship.sails && wind !== "Dead calm";
  const propulsion = upstream && (!sail || method !== "Sail") ? "Tow" :
    sail && method === "Sail" ? "Sail" : "Row";
  return <>
    <small>{ship.mph} mph · {ship.river ? "Lake or river" : "Skilled crew required"} · Count everyone aboard, including the selected travelers.</small>
    <label>{ship.river ? "Crew" : "Skilled crew"} (min {ship.crew})
      <input name="crew" type="number" min={ship.crew} defaultValue={ship.crew} required /></label>
    <label>Private accommodations <input type="checkbox" name="private" checked={cabin}
      onChange={e => setCabin(e.target.checked)} /></label>
    <label>Passengers (max {capacity}) <input type="number" name="passengers" min="0" max={capacity} defaultValue="0" required /></label>
    <small>Capacity counts Small and Medium passengers. Confirm unusual sizes at the table.</small>
    <label>Cargo in tons (max {ship.tons}) <input type="number" step="any" name="cargo" min="0" max={ship.tons} defaultValue="0" required /></label>
    <label>Wind at vessel <select name="wind" value={wind} onChange={e => setWind(e.target.value)}>
      <option>Ordinary</option><option>Strong headwind</option><option>Dead calm</option>
    </select></label>
    {ship.river && <label>River current <select name="current" value={current} onChange={e => setCurrent(e.target.value)}>
      <option>No significant current</option><option>Downstream</option><option>Against significant current</option>
    </select></label>}
    <label>Propulsion <select name="propulsion" value={propulsion} onChange={e => setMethod(e.target.value)}>
      {sail && <option>Sail</option>}
      {upstream ? <option>Tow</option> : <option>Row</option>}
    </select></label>
    {current === "Downstream" && <label>Current (mph) <input type="number" min="0.25" step="0.25" defaultValue="3" name="currentMph" required /></label>}
    {propulsion === "Tow" && <label>Shore draft animals · upstream speed (mph)
      <input type="number" min="0.25" step="0.25" name="towMph" required /></label>}
    <small>Confirm the selected propulsion is available. Mark personal weather exposure on sheets separately.</small>
    <label>Daily hours supported by vessel and crew <input type="number" min="1" max="24" name="dailyHours" required /></label>
    <small>Water travel counts across stages today. Travelers still make extended travel saves.</small>
  </>;
}
