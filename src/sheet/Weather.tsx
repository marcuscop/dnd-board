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

const initialSight = {required:false, light:false, heavy:false, special:false, range:"", distance:"", cover:""};

export function useSight(sheet: CharacterSheet) {
  const [value, set] = useState(initialSight);
  const {required, light, heavy, special, range, distance, cover} = value;
  const validFeet = (text: string) => text !== "" && Number.isSafeInteger(Number(text)) && Number(text) >= 0;
  const invalid = required && sheet.unaware ? "Unaware of surroundings" :
    special && (!validFeet(range) || !Number(range) || !validFeet(distance) || !cover)
      ? "Confirm Blindsight range, distance and cover" : "";
  const applies = special && !invalid && Number(distance) <= Number(range) && cover === "clear";
  const blocked = required && !invalid && (sheet.blinded || heavy) && !applies;
  return {
    value, invalid, applies, blocked,
    change: (patch: Partial<typeof value>) => set({...value, ...patch}),
    reset: () => set(initialSight),
    params: (perception: boolean) => ({
      requiresSight: required || undefined,
      lightlyObscured: (light && perception) || undefined,
      heavilyObscured: heavy || undefined,
      blindsightFeet: special ? Number(range) : undefined,
      sightDistance: special ? Number(distance) : undefined,
      totalCover: special ? cover === "total" : undefined,
    }),
  };
}

export function SightCheck({sheet, sight, perception}: {
  sheet: CharacterSheet; sight: ReturnType<typeof useSight>; perception: boolean;
}) {
  const {value, change, reset, invalid, applies, blocked} = sight;
  const {required, light, heavy, special, range, distance, cover} = value;
  const weather = sheet.weather;
  const passive = light && !applies ? sheet.obscuredPassive : sheet.passiveChecks.perception;
  return <>
    <label><input type="checkbox" checked={required} disabled={sheet.unaware && !required}
      onChange={e => e.target.checked ? change({required:true}) : reset()} /> Requires sight{sheet.blinded && " · Blinded"}</label>
    {perception && !sheet.unaware && <>
      {weather?.sandstorm ? <small>Sandstorm · Disadvantage on Wisdom (Perception)</small>
        : weather && weather.precipitation !== "clear" && <small>{weather.precipitationLabel} · Disadvantage on Wisdom (Perception)</small>}
      <label><input type="checkbox" checked={light} onChange={e => change({required:true, light:e.target.checked, heavy:false})} />
        Looking into a Lightly Obscured space · Wisdom (Perception){!applies && " Disadvantage"}</label>
    </>}
    {required && !sheet.unaware && <>
      <label><input type="checkbox" checked={heavy} onChange={e => change({heavy:e.target.checked, light:false})} />
        Heavily Obscured subject</label>
      <label><input type="checkbox" checked={special} onChange={e => change({special:e.target.checked, range:"", distance:"", cover:""})} />
        Check Blindsight</label>
      {special && <>
        <small>Confirm the sense and geometry with the DM for this check.</small>
        <label>Blindsight range (ft)<input type="number" min="1" value={range} onChange={e => change({range:e.target.value})} /></label>
        <label>Distance to subject (ft)<input type="number" min="0" value={distance} onChange={e => change({distance:e.target.value})} /></label>
        <label>Cover from observer<select value={cover} onChange={e => change({cover:e.target.value})}>
          <option value="">Choose cover</option><option value="clear">No Total Cover</option><option value="total">Total Cover</option>
        </select></label>
        <small>{invalid || (applies ? "Blindsight applies" : "Blindsight unavailable · Check ordinary sight")}</small>
      </>}
      {!invalid && <small>{blocked ? "Automatic failure without rolling · No visual Passive Perception"
        : "Passive Perception by sight " + passive}</small>}
    </>}
  </>;
}
