import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet, RestTiming } from "../types";
import { characterLabel } from "./sheetUtils";

export function JourneySettings({ timing, sheets, roomId, playerKey, reload, isDm, disabled }: {
  timing: RestTiming; sheets: CharacterSheet[]; roomId: string; playerKey: string;
  reload: () => Promise<void>; isDm: boolean; disabled: boolean;
}) {
  const { stage, rates, mountMinutes, revision } = timing;
  const [unit, setUnit] = useState("hour");
  const [count, setCount] = useState("1");
  const [terrain, setTerrain] = useState("Grassland");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const rate = rates.find(r => r.unit === unit) ?? rates[0];

  async function change(data: object) {
    if (busy || disabled || !isDm) return;
    setBusy(true);
    setMessage("");
    try {
      const result = await postJson<{ summary: string }>(`/api/rooms/${encodeURIComponent(roomId)}/journey`,
        { playerKey }, { ...data, revision });
      setMessage(result.summary);
      setUnit("hour");
      setCount("1");
    } catch (error) {
      let detail;
      try { detail = JSON.parse((error as Error).message).detail; } catch { /* network failure */ }
      setMessage(typeof detail === "string" ? detail : "Check current travel before trying again.");
    } finally {
      setBusy(false);
      await reload();
    }
  }

  if (!stage && !isDm) return null;
  return <details className="settings-section">
    <summary>Overland travel{stage && " · " + stage.pace}</summary>
    <form className="journey-settings" onSubmit={e => {
      e.preventDefault();
      const data = new FormData(e.currentTarget);
      void change(stage ? { unit: rate.unit, count: Number(count) } : {
        participants: data.getAll("traveler"), terrain, pace: data.get("pace"), mounted: data.has("mounted"),
        road: data.has("road"), equipped: data.has("equipped"), halfSpeed: data.has("half"), bypass: data.has("bypass")
      });
    }}>
      {message && <small role="status">{message}</small>}
      {stage && <>
        <strong>{stage.terrain} · {stage.pace}{stage.mounted && " · Mounted ×2"}</strong>
        <span>{sheets.filter(s => stage.participants.includes(s.id)).map(s => characterLabel(s, sheets)).join(", ")}</span>
        {stage.pace !== "Normal" && <small>Wisdom (Perception or Survival) · {stage.pace === "Slow" ? "Advantage" : "Disadvantage"}</small>}
        {stage.pace !== "Slow" && <small>Dexterity (Stealth) · Disadvantage</small>}
        <small>{rates.map(r => r.distance + " " + r.label + "/" + r.unit).join(" · ")}</small>
      </>}
      {isDm && <>
        <fieldset disabled={busy || disabled}>
          {stage ? <>
            <label>Duration <input type="number" min="1" max={rate.limit} required value={count}
              onChange={e => setCount(e.target.value)} /></label>
            <select aria-label="Travel unit" value={rate.unit} onChange={e => { setUnit(e.target.value); setCount("1"); }}>
              {rates.map(r => <option key={r.unit} value={r.unit}>{r.unit}</option>)}
            </select>
            <strong>{Number(count) * rate.distance} {rate.label} · {Number(count) * rate.minutes} min</strong>
            <button>Finish travel</button>
            <button type="button" onClick={() => change({ cancel: true })}>Cancel without time</button>
          </> : <>
            <small>Confirm everyone can travel. Use ordinary overland speeds only. Start a new stage when conditions change.</small>
            {sheets.map(s => <label key={s.id}><input type="checkbox" name="traveler" value={s.id} defaultChecked />
              {characterLabel(s, sheets)} · {s.speed} ft</label>)}
            <label>Terrain <select value={terrain} onChange={e => setTerrain(e.target.value)}>
              {timing.terrainOptions.map(t => <option key={t}>{t}</option>)}
            </select></label>
            <label>Pace <select name="pace" defaultValue="Normal">
              <option>Slow</option><option>Normal</option><option>Fast</option>
            </select></label>
            <label><input type="checkbox" name="road" /> Good road</label>
            {terrain === "Arctic" && <label><input type="checkbox" name="equipped" /> Equipped for Arctic travel</label>}
            <label><input type="checkbox" name="half" /> Anyone reduced to half Speed or less</label>
            <label><input type="checkbox" name="bypass" /> Everyone flies or ignores Difficult Terrain</label>
            <label><input type="checkbox" name="mounted" disabled={!mountMinutes} /> Double mounted distance · {mountMinutes} min left</label>
            <small>Confirm mounts rested during a Short or Long Rest to restore the hour.</small>
            <button>Start travel</button>
          </>}
        </fieldset>
        {disabled && <small>Finish combat, pending choices, action reviews or the resumed rest first.</small>}
        <small>Track hours and altitude manually. After 8 travel hours today, roll a Constitution save each additional hour. Start at DC 11 and increase by 1 each hour. Failure adds 1 Exhaustion.</small>
      </>}
    </form>
  </details>;
}
