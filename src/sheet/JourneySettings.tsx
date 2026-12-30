import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet, RestTiming } from "../types";
import { formatElapsed } from "./TimeSettings";
import { DraftSettings, draftRequest } from "./DraftSettings";
import { VoyageSettings, voyageRequest } from "./VoyageSettings";
import { characterLabel } from "./sheetUtils";

export function JourneySettings({ timing, sheets, roomId, playerKey, reload, isDm, disabled }: {
  timing: RestTiming; sheets: CharacterSheet[]; roomId: string; playerKey: string;
  reload: () => Promise<void>; isDm: boolean; disabled: boolean;
}) {
  const { stage, rates, mountMinutes, revision } = timing;
  const [unit, setUnit] = useState("hour");
  const [count, setCount] = useState("1");
  const [altitude, setAltitude] = useState("");
  const [method, setMethod] = useState<"ordinary" | "drawn" | "sustained">("ordinary");
  const special = method === "sustained";
  const drawn = method === "drawn";
  const [confirmDay, setConfirmDay] = useState(false);
  const [terrain, setTerrain] = useState("Grassland");
  const water = terrain === "Waterborne";
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [distance, setDistance] = useState<{revision: string; text: string}>();
  async function rollDistance() {
    if (busy || disabled || !isDm) return;
    setBusy(true);
    try {
      const {dice, feet} = await postJson<{dice: number[]; feet: number}>(
        `/api/rooms/${encodeURIComponent(roomId)}/journey/distance`, {playerKey, revision});
      setDistance({revision, text: "(" + dice.join(" + ") + ") × 10 = " + feet + " ft"});
    } catch {
      setDistance({revision, text: "Check the current stage and try again."});
    } finally {
      setBusy(false);
    }
  }
  const rate = rates.find(r => r.unit === unit) ?? rates[0];

  async function change(data: object) {
    if (busy || disabled || !isDm) return;
    setBusy(true);
    setMessage("");
    try {
      const result = await postJson<{ summary: string }>(`/api/rooms/${encodeURIComponent(roomId)}/journey`,
        { playerKey }, { ...data, revision });
      setMessage(result.summary);
      setConfirmDay(false);
      setMethod("ordinary");
      setAltitude("");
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

  const traveled = sheets.filter(s => timing.travelMinutes?.[s.id]);
  if (!stage && !isDm && !traveled.length) return null;
  return <details className="settings-section">
    <summary>Overland travel &amp; vessels{stage && " · " + (stage.voyage?.vessel ?? stage.pace)}</summary>
    <form className="journey-settings" onSubmit={e => {
      e.preventDefault();
      const data = new FormData(e.currentTarget);
      const participants = data.getAll("traveler");
      void change(stage ? { unit: rate.unit, count: Number(count) } : {
        participants, altitude: Number(altitude),
        acclimated: data.getAll("acclimated").filter(id => participants.includes(id)),
        natives: data.getAll("native").filter(id => participants.includes(id)), terrain,
        ...(water ? {voyage: voyageRequest(data)} : {
          ...(drawn && {draft: draftRequest(data)}),
          ...(special && {sustainedSpeed: Number(data.get("speed")), sustainedMinutes: Number(data.get("available"))}),
          pace: data.get("pace"), mounted: data.has("mounted"), road: data.has("road"),
          equipped: data.has("equipped"), halfSpeed: data.has("half"), bypass: data.has("bypass")
        })
      });
    }}>
      {message && <small role="status">{message}</small>}
      {!!traveled.length && <small>Counted travel today · {traveled.map(s =>
        characterLabel(s, sheets) + " " + formatElapsed(timing.travelMinutes[s.id] * 60)).join(" · ")}</small>}
      {timing.waterMinutes > 0 && <small>Time on water today · {formatElapsed(timing.waterMinutes * 60)}</small>}
      {stage && <>
        <strong>{stage.terrain} · {stage.voyage?.vessel ?? stage.pace}{stage.mounted && " · Mounted ×2"}</strong>
        {timing.draftLabel && <small>{timing.draftLabel}</small>}
        <span>{sheets.filter(s => stage.participants.includes(s.id)).map(s => characterLabel(s, sheets)).join(", ")}</span>
        <small>Use Quick Search on a traveler to Forage, Navigate or Search.</small>
        {isDm && timing.encounterDistance && <>
          <button type="button" disabled={busy || disabled} onClick={rollDistance}>
            Roll encounter distance · {timing.encounterDistance}
          </button>
          {distance?.revision === revision && <small aria-live="polite">DM only · {distance.text}</small>}
        </>}
        {stage.altitude >= 10000 && <small>{stage.altitude} ft elevation · Double time toward saves for {
          sheets.filter(s => stage.participants.includes(s.id) && !stage.acclimated.includes(s.id))
            .map(s => characterLabel(s, sheets)).join(", ") || "no travelers"}</small>}
        {stage.voyage && <small>{stage.voyage.propulsion} · {stage.voyage.wind} · {stage.voyage.current} · {stage.voyage.dailyHours} h daily limit</small>}
        {stage.pace && stage.pace !== "Normal" && <small>Wisdom (Perception or Survival) · {stage.pace === "Slow" ? "Advantage" : "Disadvantage"}</small>}
        {stage.pace && stage.pace !== "Slow" && <small>Dexterity (Stealth) · Disadvantage</small>}
        {stage.sustainedSpeed ? <>
          <strong>Sustained Speed {stage.sustainedSpeed} ft · {timing.sustainedMph} mph at Normal pace</strong>
          <small>Confirmed for up to {stage.sustainedMinutes} min. Whole miles are counted across consecutive stages today with the same travelers, Speed and pace.</small>
        </> : <small>{rates.map(r => r.distance + " " + r.label + "/" + r.unit).join(" · ")}</small>}
      </>}
      {isDm && <>
        <fieldset disabled={busy || disabled}>
          {stage ? <>
            <small>Up to {rate.limit} {rate.unit}{rate.limit === 1 ? "" : "s"} this stage. Stop for each required save.</small>
            <label>Duration <input type="number" min="1" max={rate.limit} required value={count}
              onChange={e => setCount(e.target.value)} /></label>
            <select aria-label="Travel unit" value={rate.unit} onChange={e => { setUnit(e.target.value); setCount("1"); }}>
              {rates.map(r => <option key={r.unit} value={r.unit}>{r.unit}</option>)}
            </select>
            {Number.isInteger(Number(count)) && Number(count) > 0 && Number(count) <= rate.limit &&
              <strong>{rate.totals?.[Number(count) - 1] ?? Number(count) * rate.distance} {rate.label} · {Number(count) * rate.minutes} min</strong>}
            <button>Finish travel</button>
            <button type="button" onClick={() => change({ cancel: true })}>Cancel without time</button>
          </> : <>
            <small>Confirm everyone can travel. Start a new stage when conditions change.</small>
            {sheets.map(s => <label key={s.id}><input type="checkbox" name="traveler" value={s.id} defaultChecked />
              {characterLabel(s, sheets)} · {s.speed} ft</label>)}
            <label>Elevation (ft) <input type="number" min="0" placeholder="0" value={altitude}
              onChange={e => setAltitude(e.target.value)} /></label>
            {Number(altitude) >= 10000 && <>
              <small>Travel counts twice toward saves unless acclimated for at least 30 days at this elevation. Above 20,000 ft only natives can acclimate.</small>
              {sheets.map(s => <div key={s.id}>
                <label><input type="checkbox" name="acclimated" value={s.id} /> {characterLabel(s, sheets)} acclimated</label>
                {Number(altitude) > 20000 && <label><input type="checkbox" name="native" value={s.id} /> Native</label>}
              </div>)}
            </>}
            <label>Terrain <select value={terrain} onChange={e => setTerrain(e.target.value)}>
              {timing.terrainOptions.map(t => <option key={t}>{t}</option>)}
            </select></label>
            {water ? <VoyageSettings vessels={timing.vessels} /> : <>
            <label>Pace <select name="pace" defaultValue="Normal">
              <option>Slow</option><option>Normal</option><option>Fast</option>
            </select></label>
            <label><input type="checkbox" name="road" /> Good road</label>
            {terrain === "Arctic" && <label><input type="checkbox" name="equipped" /> Equipped for Arctic travel</label>}
            <label><input type="checkbox" name="half" /> Anyone reduced to half Speed or less</label>
            <label><input type="checkbox" name="bypass" /> Everyone flies or ignores Difficult Terrain</label>
            {timing.draftOptions && <label><input type="checkbox" checked={drawn}
              onChange={e => setMethod(e.target.checked ? "drawn" : "ordinary")} /> Animal-drawn vehicle</label>}
            {!drawn && <label><input type="checkbox" checked={special}
              onChange={e => setMethod(e.target.checked ? "sustained" : "ordinary")} />
              Everyone can sustain a high Speed</label>}
            {drawn && timing.draftOptions ? <DraftSettings {...timing.draftOptions} /> : special ? <>
              <small>Use the group’s shared Speed after load and other reductions. Check the source duration and any specific travel rate separately. Confirm flight above if applicable.</small>
              <label>Sustained Speed (ft) <input required type="number" min="10" name="speed" /></label>
              <label>Available travel minutes <input required type="number" min="1" name="available" /></label>
            </> : <>
              <label><input type="checkbox" name="mounted" disabled={!mountMinutes} /> Double mounted distance · {mountMinutes} min left</label>
              <small>Confirm mounts rested during a Short or Long Rest to restore the hour.</small>
            </>}
            </>}
            <button>Start travel</button>
            {!!traveled.length && (confirmDay ? <>
              <small>Clear today’s travel hours for everyone? This resets water travel time and sustained distance rounding and leaves the clock, mounts and Exhaustion unchanged.</small>
              <button type="button" onClick={() => change({ newDay: true })}>Confirm new day</button>
              <button type="button" onClick={() => setConfirmDay(false)}>Keep hours</button>
            </> : <button type="button" onClick={() => setConfirmDay(true)}>New travel day</button>)}
          </>}
        </fieldset>
        {disabled && <small>Finish combat, pending choices, action reviews or the resumed rest first.</small>}
        <small>Mark each new travel day manually, even after resting. Each full hour beyond 8 requires a Constitution save, starting at DC 11 and increasing by 1 each hour. Failure adds 1 Exhaustion.</small>
      </>}
    </form>
  </details>;
}
