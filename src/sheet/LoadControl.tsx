import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

type Props = MarkContext & {
  sheet: CharacterSheet;
  review: boolean;
  canEdit?: boolean;
  done?: () => void;
};

export function LoadControl({roomId, playerKey, turnId, sheet, disabled, review, canEdit = true, done, reload}: Props) {
  const { load, loadOptions } = sheet;
  const [mode, choose] = useState<string>(load?.mode ?? "carry");
  const [size, select] = useState(sheet.creatureSize ?? load?.size ?? "");
  const [weight, enter] = useState(load?.mode ? String(load.pounds) : "");
  const [busy, wait] = useState(false);
  const [error, fail] = useState("");
  if (!loadOptions) return null;
  const cap = loadOptions[size];
  const pounds = Number(weight);
  const max = cap && (mode === "carry" ? cap.carry : cap.maximum);
  const invalid = !cap || !(pounds > 0 && pounds <= max);
  const same = load?.mode === mode && load.size === size && load.pounds === pounds;
  const active = load?.mode && loadOptions[sheet.creatureSize ?? load.size];
  const current = load?.mode && active
    ? load.pounds > (load.mode === "carry" ? active.carry : active.maximum) ? " · Over limit, release or adjust"
      : load.pounds > active.carry ? " · Speed capped at 5 ft" : ""
    : "";

  async function submit(release: boolean) {
    if (disabled || busy || !canEdit || (!release && (invalid || same))) return;
    wait(true);
    fail("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/load`,
        {playerKey, turnId}, {revision: load?.revision ?? "initial", ...(!release && {mode, size, pounds})});
      done?.();
    } catch {
      fail("Check the current load, size, turn and pending decisions.");
    } finally {
      try { await reload(); } finally { wait(false); }
    }
  }
  const title = <>Carrying capacity{load?.mode && ` · ${load.mode} ${load.pounds} lb`}{current}</>;
  const body = <fieldset className="roll-action-buttons" disabled={!canEdit || disabled || busy}>
    <label>Creature size <select value={size} disabled={!!sheet.creatureSize} onChange={e => select(e.target.value)}>
      <option value="">Confirm size</option>
      {Object.keys(loadOptions).map(key => <option key={key}>{key}</option>)}
    </select></label>
    {cap && <small>Strength {sheet.abilityScores.strength}{cap.effective !== size && " · counts as " + cap.effective}
      {" · Carry "}{cap.carry} lb · Drag, lift or push {cap.maximum} lb · Hoist with Block and Tackle {cap.hoist} lb (table only)</small>}
    {canEdit && <>
      <small>Use when the DM calls for weight tracking. Enter the total load. Mark grapple movement costs separately.</small>
      <label>Load type <select value={mode} onChange={e => choose(e.target.value)}>
        <option value="carry">Carry</option><option value="drag">Drag</option>
        <option value="lift">Lift</option><option value="push">Push</option>
      </select></label>
      <label>Load (lb) <input type="number" min="0" step="any" value={weight} onChange={e => enter(e.target.value)} /></label>
      {cap && pounds > max ? <small role="alert">Above the {max} lb limit.</small>
        : cap && pounds > cap.carry && <small>Speed capped at 5 ft until released. Check the group’s travel pace.</small>}
      <button type="button" disabled={invalid || same} onClick={() => submit(false)}>{review ? "Send load to DM" : "Record load"}</button>
      {load?.mode && <button type="button" onClick={() => submit(true)}>{review ? "Request release" : "Release load"}</button>}
      {error && <small role="alert">{error}</small>}
    </>}
  </fieldset>;
  return done ? <><strong>{title}</strong>{body}</> : <details><summary>{title}</summary>{body}</details>;
}
