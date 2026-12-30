import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function Temperature({ sheet, dm, roomId, playerKey, disabled, reload }: MarkContext & {
  sheet: CharacterSheet; dm: boolean;
}) {
  const { temperature, temperatureOptions: options } = sheet;
  const [reading, setReading] = useState(String(temperature?.fahrenheit ?? ""));
  const [elapsed, setElapsed] = useState("");
  const [water, setWater] = useState("");
  const [gear, setGear] = useState("");
  const [armor, setArmor] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, show] = useState("");
  if (!options) return null;
  const total = temperature?.minutes ?? 0;
  const summary = total ? `${temperature?.fahrenheit}°F · ${total} min` : "";
  const dead = sheet.conditions.includes("dead");
  if (!dm || dead && !total) return summary ? <p>Temperature exposure · {summary}</p> : null;
  const degrees = Number(reading);
  const heat = degrees >= 100;
  const cold = !!reading && degrees <= 0;
  const switching = total > 0 && heat !== (Number(temperature?.fahrenheit) >= 100);
  const confirmArmor = heat && water === "no" && options.unknownArmor;
  const minutes = Number(elapsed);
  const limit = heat && water === "yes" ? 60 : 60 - total % 60;
  const invalid = switching || (!heat && !cold) || (heat && !water) || (confirmArmor && !armor)
    || !Number.isInteger(minutes) || minutes < 1 || minutes > limit;

  async function record(end: boolean) {
    setBusy(true);
    show("");
    try {
      const result = await postJson<{outcome?: string}>(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/temperature`,
        { playerKey }, {
          revision: temperature?.revision ?? "initial", minutes: end ? 0 : minutes,
          fahrenheit: end ? undefined : degrees,
          water: !end && heat ? water === "yes" : undefined,
          armor: !end && confirmArmor ? armor === "yes" : undefined,
          protection: !end && cold && gear ? gear : undefined
        });
      setElapsed("");
      if (end) { setReading(""); setGear(""); setWater(""); setArmor(""); }
      show(result.outcome ?? "See the Constitution save for the result.");
    } catch {
      show("Check the interval, gear and pending decisions before trying again.");
    } finally {
      try { await reload(); } finally { setBusy(false); }
    }
  }

  return <details>
    <summary>Temperature exposure{summary && " · " + summary}</summary>
    <fieldset className="temperature-exposure" disabled={disabled || busy}>
      {!dead && <>
        <label>Temperature (°F) <input type="number" step="any" value={reading} onChange={e => {
          setReading(e.target.value); show("");
        }} /></label>
        {!heat && !cold ? <small>Extreme cold starts at 0°F or below. Extreme heat starts at 100°F or above.</small>
          : switching ? <small>End the previous exposure before switching.</small>
          : <>
            {heat ? <>
              <label>Drinkable water available <select value={water} onChange={e => setWater(e.target.value)}>
                <option value="">Choose</option><option value="yes">Yes</option><option value="no">No</option>
              </select></label>
              {confirmArmor && <label>Wearing Medium or Heavy armor <select value={armor} onChange={e => setArmor(e.target.value)}>
                <option value="">Choose</option><option value="yes">Yes</option><option value="no">No</option>
              </select></label>}
              {water === "yes" ? <small>Access to water ends the heat streak. Record daily intake separately.</small>
                : <small>Without water, next Constitution save DC {5 + Math.floor(total / 60)}.
                  {options.heatPenalty || (confirmArmor && armor === "yes") ? " Armor imposes Disadvantage." : ""}
                  {" "}Fire resistance or immunity gives automatic success.</small>}
            </> : <>
              <label>Cold protection in use <select value={gear} onChange={e => setGear(e.target.value)}>
                <option value="">None</option>
                {Object.entries(options.coldGear).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select></label>
              <small>DC 10 Constitution. A Blanket gives Advantage. A Bedroll, Cold resistance or immunity gives automatic success.</small>
            </>}
            <label>Minutes exposed <input type="number" min="1" max={limit} value={elapsed}
              onChange={e => setElapsed(e.target.value)} /></label>
            <small>Enter up to {limit} min. Check protection at each hour. Failure adds 1 Exhaustion. This leaves recorded time unchanged.</small>
            <button type="button" disabled={!!invalid} onClick={() => record(false)}>Record exposure</button>
          </>}
      </>}
      {total > 0 && <button type="button" onClick={() => record(true)}>End temperature exposure</button>}
    </fieldset>
    {message && <small role="status">{message}</small>}
  </details>;
}
