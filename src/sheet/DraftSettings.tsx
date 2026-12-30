import { useState } from "react";
import type { RestTiming } from "../types";

export function draftRequest(data: FormData) {
  const team = Object.fromEntries(Array.from(data.entries())
    .filter(([key, value]) => key.startsWith("team/") && Number(value) > 0)
    .map(([key, value]) => [key.slice(5), Number(value)]));
  return { vehicle: data.get("vehicle"), team, payload: Number(data.get("payload")) };
}

export function DraftSettings({vehicles, pull}: NonNullable<RestTiming["draftOptions"]>) {
  const [vehicle, select] = useState("Wagon");
  const [counts, setCounts] = useState<Record<string, string>>({});
  const [load, setLoad] = useState("");
  const total = Object.entries(pull).reduce((sum, [name, pounds]) =>
    sum + pounds * Number(counts[name] || 0), 0);
  const capacity = total - vehicles[vehicle];
  const remaining = capacity - Number(load);
  return <fieldset>
    <legend>Draft team</legend>
    <label>Vehicle <select name="vehicle" value={vehicle} onChange={e => select(e.target.value)}>
      {Object.entries(vehicles).map(([name, weight]) =>
        <option value={name} key={name}>{name} · {weight} lb</option>)}
    </select></label>
    <small>Count only animals pulling this vehicle. Confirm the route and pace for the whole team.</small>
    <div className="draft-counts">
      {Object.keys(pull).map(name => <label key={name}>{name}
        <input type="number" min="0" name={"team/" + name} placeholder="0" value={counts[name] ?? ""}
          onChange={e => setCounts({...counts, [name]: e.target.value})} />
      </label>)}
    </div>
    <label>Passengers and cargo (lb)
      <input name="payload" type="number" min="0" max={total ? capacity : undefined} required step="any"
        value={load} onChange={e => setLoad(e.target.value)} />
    </label>
    <small aria-live="polite">{!total ? "Enter at least one animal." :
      total + " lb pull − " + vehicles[vehicle] + " lb vehicle = " + capacity + " lb payload"}</small>
    {total > 0 && load && <strong aria-live="polite">
      {Number(Math.abs(remaining).toFixed(8))} lb {remaining < 0 ? "over capacity" : "remaining"}
    </strong>}
  </fieldset>;
}
