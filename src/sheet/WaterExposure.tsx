import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function WaterExposure({ sheet, dm, roomId, playerKey, disabled, reload }: MarkContext & {
  sheet: CharacterSheet; dm: boolean;
}) {
  const [hazard, select] = useState<"deep" | "frigid">(sheet.exposure?.immersed ? "frigid" : "deep");
  const [minutes, edit] = useState("");
  const [depth, setDepth] = useState("");
  const [adapted, adapt] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, show] = useState("");
  const { deep, frigid, revision } = sheet.exposure ?? { deep: 0, frigid: 0, revision: "initial" };
  const immersed = sheet.exposure?.immersed || frigid > 0;
  const summary = [deep && `Deep water · ${deep} min`, immersed && `Frigid water · ${frigid} min`].filter(Boolean).join(" · ");
  const swimming = hazard === "deep";
  const dead = sheet.conditions.includes("dead");
  const limit = swimming ? 60 - deep % 60 : Math.max(1, sheet.abilityScores.constitution - frigid + 1);
  const elapsed = Number(minutes);
  const invalid = !Number.isInteger(elapsed) || elapsed < 1 || elapsed > limit ||
    (swimming && (!Number.isInteger(Number(depth)) || Number(depth) <= 100));

  async function record(end: boolean) {
    setBusy(true);
    show("");
    try {
      const result = await postJson<{outcome?: string}>(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/exposure`,
        { playerKey, hazard, revision, minutes: end ? 0 : elapsed,
          depth: !end && swimming ? Number(depth) : undefined, adapted: !end && !swimming && adapted });
      edit("");
      if (end) { adapt(false); setDepth(""); }
      show(result.outcome ?? "See the saving throw for the result.");
    } catch {
      show("Could not record exposure. Check elapsed time and any pending choice.");
    } finally {
      try { await reload(); } finally { setBusy(false); }
    }
  }

  if (!dm) return summary ? <p>{summary}</p> : null;
  if (dead && !summary) return null;
  return <details>
    <summary>Water exposure{summary && " · " + summary}</summary>
    <fieldset className="roll-action-buttons" disabled={disabled || busy}>
      <legend>Record elapsed time</legend>
      <label>Exposure <select value={hazard} onChange={e => {
        select(e.target.value === "deep" ? "deep" : "frigid"); edit(""); show("");
      }}>
        <option value="deep">Deep water swimming</option>
        <option value="frigid">Frigid water immersion</option>
      </select></label>
      {!dead && <>
        {swimming ? <label>Depth in feet <input type="number" min={101} value={depth}
          onChange={e => setDepth(e.target.value)} /></label> :
          <label><input type="checkbox" checked={adapted} onChange={e => adapt(e.target.checked)} />
            Naturally adapted to ice-cold water</label>}
        <label>Elapsed minutes <input type="number" min={1} max={limit} value={minutes}
          onChange={e => edit(e.target.value)} /></label>
        <button type="button" disabled={invalid} onClick={() => record(false)}>Record time</button>
        <small>{swimming ? "Over 100 ft deep, save each hour unless you have a Swim Speed."
          : `After ${sheet.abilityScores.constitution} minutes, save each minute. Cold resistance, immunity or adaptation guarantees success.`}
          {" "}DC 10 Constitution. Failure adds one Exhaustion. Enter up to {limit} min.</small>
      </>}
      {!!(swimming ? deep : immersed) && <button type="button" onClick={() => record(true)}>End exposure</button>}
    </fieldset>
    {message && <small role="status">{message}</small>}
  </details>;
}
