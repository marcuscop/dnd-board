import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function Weather({sheet, roomId, playerKey, reload, disabled}: MarkContext & {sheet: CharacterSheet}) {
  const [busy, wait] = useState(false);
  const [error, fail] = useState(false);
  const weather = sheet.weather;
  const mode = weather?.precipitation ?? "clear";
  const wind = weather?.sandstorm ? "sandstorm" : weather?.strongWind ? "strong" : "calm";
  const summary = [mode !== "clear" && weather?.precipitationLabel + " · Lightly Obscured",
    weather?.strongWind && "Strong Wind", weather?.sandstorm && "Sandstorm",
    weather?.fog && "Unseen in fog", weather?.aloft && "Flying"].filter(Boolean).join(" · ");
  const dm = playerKey === "dm";
  async function change(update: {precipitation?: string; wind?: string; fog?: boolean; aloft?: boolean}) {
    wait(true);
    fail(false);
    try {
      await postJson("/api/rooms/" + encodeURIComponent(roomId) + "/sheet/" + encodeURIComponent(sheet.id) + "/weather",
        {playerKey, ...update, revision: sheet.weather?.revision ?? "initial"});
    } catch {
      fail(true);
    } finally {
      try { await reload(); } finally { wait(false); }
    }
  }
  if (!dm && !summary) return null;
  return <details>
    <summary>Precipitation and wind{summary && " · " + summary}</summary>
    {dm && <fieldset className="roll-action-buttons" disabled={disabled || busy}>
      <label>Weather at this character <select value={mode} disabled={disabled || busy}
      onChange={e => change({precipitation: e.target.value})}>
      <option value="clear">Clear or sheltered</option>
      <option value="rain">Heavy rain</option>
      <option value="snow">Heavy snow</option>
      </select></label>
      <label>Wind at this character <select value={wind} onChange={e => change({wind: e.target.value})}>
        <option value="calm">No strong wind</option>
        <option value="strong">Strong Wind</option>
        <option value="sandstorm">Strong Wind with desert sandstorm</option>
      </select></label>
      {weather?.strongWind
        ? <label><input type="checkbox" checked={weather.aloft} onChange={e => change({aloft:e.target.checked})} />
          Flying in Strong Wind · uncheck to confirm landing</label>
        : <label><input type="checkbox" checked={!!weather?.fog} onChange={e => change({fog:e.target.checked})} />
          Unseen in ordinary dense fog</label>}
    </fieldset>}
    {weather?.aloft && <strong>Before ending the turn, have the DM confirm landing or use Resolve fall, even with Hover.</strong>}
    {weather?.strongWind && <p>Disadvantage on ranged weapon attacks, including throws. Strong Wind disperses fog and extinguishes open flames.
      {weather.sandstorm && " Sandstorm imposes Disadvantage on all Wisdom (Perception) checks."}</p>}
    <p>Heavy rain and snow impose Disadvantage on all Wisdom (Perception) checks inside the area.
      Heavy rain puts out Burning, candles, torches and ordinary lamps. Lanterns stay lit.
      Mark rain and wind over ground Oil separately.</p>
    {error && <small role="alert">Check current weather and pending decisions.</small>}
  </details>;
}

export function HearingCheck({sheet, checked, change}: {
  sheet: CharacterSheet; checked: boolean; change: (checked: boolean) => void;
}) {
  return <label><input type="checkbox" checked={checked} onChange={e => change(e.target.checked)}
    disabled={sheet.unaware && !checked} /> Requires hearing
    {sheet.unaware ? " · Unaware of surroundings" : sheet.deafened
      ? checked ? " · Deafened · Automatic failure without rolling" : " · Deafened"
      : sheet.hearingPassive != null && " · Passive Perception by sound " + sheet.hearingPassive}
  </label>;
}

export function SightCheck({sheet, checked, change}: {
  sheet: CharacterSheet; checked: boolean; change: (checked: boolean) => void;
}) {
  if (sheet.unaware) return <small>Unaware of surroundings. Perception is unavailable.</small>;
  if (sheet.weather?.sandstorm) return <small>Sandstorm · Disadvantage on Wisdom (Perception)</small>;
  if (sheet.weather && sheet.weather.precipitation !== "clear") {
    return <small>{sheet.weather.precipitationLabel} · Disadvantage on Wisdom (Perception)</small>;
  }
  return <label><input type="checkbox" checked={checked} onChange={e => change(e.target.checked)} />
    Looking into a Lightly Obscured space · Wisdom (Perception) Disadvantage · Passive {sheet.obscuredPassive}</label>;
}
