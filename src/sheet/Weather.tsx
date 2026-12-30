import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function Weather({sheet, roomId, playerKey, reload, disabled}: MarkContext & {sheet: CharacterSheet}) {
  const [busy, wait] = useState(false);
  const [error, fail] = useState(false);
  const mode = sheet.weather?.precipitation ?? "clear";
  const summary = mode === "clear" ? "" : sheet.weather?.precipitationLabel + " · Lightly Obscured";
  const dm = playerKey === "dm";
  async function change(precipitation: string) {
    wait(true);
    fail(false);
    try {
      await postJson("/api/rooms/" + encodeURIComponent(roomId) + "/sheet/" + encodeURIComponent(sheet.id) + "/weather",
        {playerKey, precipitation, revision: sheet.weather?.revision ?? "initial"});
    } catch {
      fail(true);
    } finally {
      try { await reload(); } finally { wait(false); }
    }
  }
  if (!dm && !summary) return null;
  return <details>
    <summary>Precipitation{summary && " · " + summary}</summary>
    {dm && <label>Weather at this character <select value={mode} disabled={disabled || busy}
      onChange={e => change(e.target.value)}>
      <option value="clear">Clear or sheltered</option>
      <option value="rain">Heavy rain</option>
      <option value="snow">Heavy snow</option>
    </select></label>}
    <p>Heavy rain and snow impose Disadvantage on all Wisdom (Perception) checks inside the area.
      Heavy rain puts out Burning, candles, torches and ordinary lamps. Lanterns stay lit.
      Mark rain on ground Oil separately.</p>
    {error && <small role="alert">Check current weather and pending decisions.</small>}
  </details>;
}

export function SightCheck({sheet, checked, change}: {
  sheet: CharacterSheet; checked: boolean; change: (checked: boolean) => void;
}) {
  if (sheet.weather && sheet.weather.precipitation !== "clear") {
    return <small>{sheet.weather.precipitationLabel} · Disadvantage on Wisdom (Perception)</small>;
  }
  return <label><input type="checkbox" checked={checked} onChange={e => change(e.target.checked)} />
    Looking into a Lightly Obscured space · Wisdom (Perception) Disadvantage · Passive {sheet.obscuredPassive}</label>;
}
