import { useState } from "react";

import { characterLabel } from "./sheetUtils";
import { maxShortRestTarget } from "./Charges";
import type { CharacterSheet, ResourceId, ShortRests } from "../types";

export type RestHitDieSelection = {
  sheetId: string;
  resourceId: ResourceId;
  count: number;
};

export type RestReport = {
  revision: string;
  participants: string[];
  elapsedMinutes: number;
} | {
  revision: string;
  participants: string[];
  hitDice: RestHitDieSelection[];
  sequential: boolean;
  mountsRested?: boolean;
  knockoutSeconds?: number;
  meditate?: boolean;
  lightMinutes?: Record<string, number>;
  cause?: string;
  minutes?: number;
  resume: boolean;
  abandon: boolean;
};

function duration(minutes: number) {
  const hours = Math.floor(minutes / 60);
  return [hours && hours + " h", minutes % 60 && minutes % 60 + " min"].filter(Boolean).join(" ") || "0 min";
}

function recorded(seconds: number) {
  const remainder = seconds % 60;
  return duration(Math.floor(seconds / 60)) + (remainder ? " " + remainder + " s" : "");
}

type RestControlsProps = {
  rests?: ShortRests;
  isDm: boolean;
  sheets: CharacterSheet[];
  disabled: boolean;
  onRest: (rest: "short" | "long", report: RestReport) => Promise<boolean>;
};

export function RestControls({ rests, isDm, sheets, disabled, onRest }: RestControlsProps) {
  const [mode, setMode] = useState<"short" | "long" | null>(null);
  const [sequential, setSequential] = useState(false);
  const [selections, setSelections] = useState<RestHitDieSelection[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const [light, setLight] = useState<Record<string, string>>({});
  const [useMeditation, setUseMeditation] = useState(false);
  const [confirmation, setConfirmation] = useState("");
  const [mountsRested, setMountsRested] = useState(false);
  const [cause, setCause] = useState("");
  const [hoursSince, setHoursSince] = useState("16");
  const [minutesSince, setMinutesSince] = useState("0");
  const [minutes, setMinutes] = useState("");
  const [resume, setResume] = useState(false);
  const [excluded, setExcluded] = useState<string[]>([]);
  const timing = rests?.timing;
  disabled ||= !!timing?.stage;
  const continuing = !!timing?.interruptions;
  const abandoning = cause === "abandon";
  const correcting = cause === "interval";
  const interrupted = !!cause && !abandoning && !correcting;
  const since = Number(hoursSince) * 60 + Number(minutesSince);
  const validSince = [hoursSince, minutesSince].every(s => s !== "" && Number.isInteger(Number(s)) && Number(s) >= 0)
    && Number(minutesSince) < 60 && since <= 960;
  const eligible = correcting ? sheets : sheets.filter(sheet => sheet.hp.current > 0 && !sheet.conditions.includes("dead") &&
    (!continuing || timing.participants.includes(sheet.id)));
  const selected = eligible.filter(s => !excluded.includes(s.id));
  const participants = selected.map(s => s.id);
  const balances = selected.map(s => s.knockoutResting ? s.knockoutRestSeconds ?? 0 : 0);
  const credit = mode === "short" && !cause && balances.length ? Math.min(...balances) : 0;
  const confirmationKey = JSON.stringify([timing?.revision, participants, credit]);
  const stale = !!confirmation && confirmation !== confirmationKey;
  const waiting = mode === "long" && !continuing && !correcting && participants.some(id => timing?.waitSeconds[id]);
  const track = mode === "long" && !abandoning && !correcting;
  const option = timing?.meditationOptions[participants[0]];
  const canMeditate = !!option && participants.every(id => timing?.meditationOptions[id] === option);
  const meditate = track && (continuing ? !!timing.meditationMinutes : useMeditation && canMeditate);
  const remaining = mode === "short" ? 60 : meditate && !continuing ? option! : timing?.remaining ?? 480;
  const elapsed = Number(minutes);
  const valid = minutes !== "" && Number.isInteger(elapsed) && elapsed >= 0 && elapsed < remaining;
  const shortBenefits = interrupted ? mode === "long" && valid && elapsed >= 60 : mode === "short";
  const stretch = interrupted ? elapsed : remaining;
  const total = (timing?.minutes ?? 0) + stretch;
  const ordinary = track && !meditate;
  function activity(id: string) {
    const previous = timing?.lightMinutes[id];
    const min = previous ?? 0;
    const max = Math.min(previous === undefined ? total : min + stretch, interrupted && !resume ? total : 120);
    const input = light[id] ?? String(min);
    const value = Number(input);
    return { min, max, input, value, ok: input !== "" && Number.isInteger(value) && value >= min && value <= max };
  }
  const invalidActivity = ordinary && participants.some(id => !activity(id).ok);
  function open(next: "short" | "long") {
    setMode(mode === next ? null : next);
    setConfirmation("");
    setCause("");
    setMountsRested(false);
    setLight({});
    setUseMeditation(false);
    setHoursSince("16");
    setMinutesSince("0");
    setMinutes("");
    setResume(false);
    setExcluded([]);
    setSequential(false);
    setSelections([]);
  }

  const setCount = (sheetId: string, resourceId: ResourceId, count: number) => {
    setSelections((current) => [
      ...current.filter((selection) => selection.sheetId !== sheetId || selection.resourceId !== resourceId),
      ...(count > 0 ? [{ sheetId, resourceId, count }] : [])
    ]);
  };

  const submit = async () => {
    if (!mode || submitting || !timing || stale) return;
    setSubmitting(true);
    try {
      if (await onRest(mode, correcting ? {
        revision: timing.revision, participants, elapsedMinutes: since
      } : {
        revision: timing.revision, participants: abandoning ? [] : participants, abandon: abandoning,
        cause: interrupted ? cause : undefined, minutes: interrupted ? elapsed : undefined,
        resume: interrupted && resume,
        knockoutSeconds: confirmation ? credit : undefined,
        mountsRested: !cause && mountsRested,
        meditate,
        lightMinutes: ordinary ? Object.fromEntries(participants.map(id => [id, activity(id).value])) : undefined,
        sequential: shortBenefits && sequential,
        hitDice: shortBenefits && !sequential ? selections.filter(s => participants.includes(s.sheetId)) : []
      })) {
        setMode(null);
        setSelections([]);
      }
    } finally {
      setSubmitting(false);
    }
  };

  const target = Math.min(maxShortRestTarget, rests?.target ?? 0);
  const left = Math.max(0, target - (rests?.taken ?? 0));
  const hint = rests ? `Short Rests · ${rests.target === null ? "" : left + " of " + target + " left · "}${rests.taken} taken since the last Long Rest` : "Short Rest";
  const mug = <>
    <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 9h14v6a5 5 0 0 1-5 5H8a5 5 0 0 1-5-5ZM17 10h2a3 3 0 0 1 0 6h-2"/>
      <path d="M6 6c1.6-1.5-1.6-2.5 0-4M10 6c1.6-1.5-1.6-2.5 0-4M14 6c1.6-1.5-1.6-2.5 0-4"/>
    </svg>
    {target > 0 && <span className="rest-dots" aria-hidden="true"
      style={{ gridTemplateColumns: `repeat(${target <= 4 ? target : Math.ceil(target / 2)}, 7px)` }}>
      {Array.from({ length: target }, (_, index) => <i key={index} data-filled={index < left} />)}
    </span>}
  </>;

  return (
    <div className="rest-actions">
      {isDm ? (
        <button type="button" className="short-rest" disabled={disabled || !timing || continuing} title={continuing ? "Finish or end the resumed Long Rest first" : hint} aria-label="Short Rest"
          aria-description={hint} aria-expanded={mode === "short"} onClick={() => open("short")}>
          {mug}
        </button>
      ) : rests && (
        <span className="short-rest" role="img" title={hint} aria-label={hint}>{mug}</span>
      )}
      {isDm && (
        <button type="button" disabled={disabled || !timing} title="Long Rest" aria-label="Long Rest"
          aria-expanded={mode === "long"} onClick={() => open("long")}>
          <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor"
            strokeWidth="1.7" strokeLinejoin="round" aria-hidden="true">
            <path d="M21 14A9.4 9.4 0 0 1 10 3a9.4 9.4 0 1 0 11 11Z"/>
          </svg>
        </button>
      )}
      {timing?.stage && <small className="rest-progress">Travel · {timing.stage.voyage?.vessel ?? timing.stage.pace} · {timing.stage.terrain}</small>}
      {continuing && <small className="rest-progress">Long Rest · {duration(remaining)} left</small>}
      {isDm && mode && (
        <div className="rest-panel" role="dialog" aria-label={`${mode === "short" ? "Short" : "Long"} Rest`}>
          <div className="rest-panel-heading">
            <strong>{mode === "short" ? "Short Rest" : "Long Rest"}</strong>
            <button type="button" aria-label="Close rest panel" title="Close" onClick={() => setMode(null)}>X</button>
          </div>
          {continuing ? <p>{duration(timing.minutes)} rested · {timing.interruptions} {timing.interruptions === 1 ? "interruption" : "interruptions"} · {duration(remaining)} left.
            {timing.meditationMinutes ? "Continue conscious meditation." : "Confirm sleep and activity before completing the rest."}</p> : <p>{mode === "short"
            ? "Confirm 1 hour of light activity or rest. Rolling Initiative, taking damage or casting a spell above level 0 interrupts the rest."
            : "Confirm at least 16 hours elapsed between the end of the previous Long Rest and the start of this one. Ordinary rest takes 8 hours, including at least 6 asleep and at most 2 of light activity."}</p>}
          {mode === "long" && <details>
            <summary>Interruptions</summary>
            Rolling Initiative, damage, a spell above level 0 or 1 hour of walking or other physical exertion interrupts the rest.
            After at least 1 hour of rest, resolve a Short Rest. If resuming immediately, add 1 hour per interruption.
          </details>}
          <label className="rest-report">Outcome
            <select value={cause} onChange={e => {
              if (e.target.value === "interval") {
                setExcluded(sheets.filter(s => !participants.includes(s.id)).map(s => s.id));
              }
              setConfirmation("");
              setCause(e.target.value);
              setSelections([]);
              setResume(false);
            }}>
              <option value="">Completed</option>
              {mode === "long" && !continuing && <option value="interval">Correct time since last Long Rest</option>}
              <option value="initiative">Interrupted · Rolled Initiative</option>
              <option value="damage">Interrupted · Took damage</option>
              <option value="spell">Interrupted · Cast a non-cantrip</option>
              {mode === "long" && <option value="exertion">Interrupted · One hour of exertion</option>}
              {continuing && <option value="abandon">End without further recovery</option>}
            </select>
          </label>
          {correcting && <>
            <p>Set time since the selected characters finished their last Long Rest. Use 16 h for 16 hours or more. This only changes eligibility.</p>
            <label className="rest-report">Hours since last Long Rest
              <input type="number" min={0} max={16} value={hoursSince} onChange={e => setHoursSince(e.target.value)} />
            </label>
            <label className="rest-report">Additional minutes
              <input type="number" min={0} max={59} value={minutesSince} onChange={e => setMinutesSince(e.target.value)} />
            </label>
            {!validSince && <small role="alert">Enter whole hours and minutes up to 16 h.</small>}
          </>}
          {track && !continuing && canMeditate && <label><input type="checkbox" checked={meditate}
            onChange={e => setUseMeditation(e.target.checked)} /> Trance · {duration(option)} of conscious meditation</label>}
          {ordinary && <p>Enter total minutes of watch and other light activity across the whole rest. The remaining time counts as sleep. Record sleeping and waking separately.</p>}
          {waiting && <p role="status">Some participants need more time. Deselect them or choose “Correct time since last Long Rest” under Outcome to account for time away.</p>}
          {interrupted && <>
            <label className="rest-report">Minutes rested {continuing ? "since resuming" : "before interruption"}
              <input type="number" min={0} max={remaining - 1} step={1} value={minutes} onChange={e => setMinutes(e.target.value)} />
            </label>
            {mode === "long" && <label><input type="checkbox" checked={resume} onChange={e => setResume(e.target.checked)} /> Resume immediately (+1 hour)</label>}
            <p role="status">{!valid ? `Enter 0–${remaining - 1} whole minutes.` :
              (shortBenefits ? "Short Rest benefits apply." : "No recovery.") +
              (resume ? " Remaining time · " + duration(remaining + 60 - elapsed) : "")}</p>
          </>}
          {!abandoning && <>
          {!correcting && <small>Select the participants. Each must have started with at least 1 HP. The DM tracks time.</small>}
          {stale && <button type="button" onClick={() => setConfirmation("")}>Time changed · review rest</button>}
          {credit > 0 && !stale && <label><input type="checkbox" disabled={mountsRested}
            checked={!!confirmation} onChange={e => setConfirmation(e.target.checked ? confirmationKey : "")} />
            Count {recorded(credit)} of uninterrupted knockout rest · advance {recorded(3600 - credit)}</label>}
          {mode === "short" && !cause && !credit && balances.some(Boolean) &&
            <small>Select only characters with recorded knockout time to count it toward this hour.</small>}
          {shortBenefits && <label><input type="checkbox" checked={sequential}
            onChange={e => setSequential(e.target.checked)} /> Choose one Hit Die at a time</label>}
          {shortBenefits && sequential && <small>Each player or the DM can roll or stop after seeing each result.</small>}
          <div className="rest-panel-characters">
            {eligible.map((sheet) => (
              <div className="rest-panel-character" key={sheet.id}>
                <div className="rest-panel-character-heading">
                  <label><input type="checkbox" checked={participants.includes(sheet.id)}
                    onChange={e => {
                      setUseMeditation(false);
                      setConfirmation("");
                      setExcluded(e.target.checked ? excluded.filter(id => id !== sheet.id) : [...excluded, sheet.id]);
                    }} /> {characterLabel(sheet, sheets)}</label>
                  <span>{sheet.hp.current}/{sheet.hp.max} HP</span>
                </div>
                {mode === "long" && !!timing?.waitSeconds[sheet.id] &&
                  <small>Wait {duration(Math.ceil(timing.waitSeconds[sheet.id] / 60))} before starting a Long Rest</small>}
                {ordinary && participants.includes(sheet.id) && (!interrupted || valid) &&
                  <ActivityInput {...activity(sheet.id)} total={total}
                    onChange={input => setLight(current => ({ ...current, [sheet.id]: input }))} />}
                {shortBenefits && !sequential && participants.includes(sheet.id) && sheet.resources.filter((resource) => resource.kind === "hitDie" && resource.currentUses > 0).map((resource) => (
                  <label className="rest-hit-die-row" key={resource.id}>
                    <span>{resource.name} ({resource.currentUses})</span>
                    <input
                      type="number"
                      min={0}
                      max={resource.currentUses}
                      value={selections.find((selection) => selection.sheetId === sheet.id && selection.resourceId === resource.resource)?.count ?? 0}
                      onChange={(event) => setCount(sheet.id, resource.resource, Math.max(0, Math.min(resource.currentUses, Number(event.target.value) || 0)))}
                    />
                  </label>
                ))}
              </div>
            ))}
          </div>
          </>}
          <div className="rest-panel-actions">
            <button type="button" onClick={() => setMode(null)}>Cancel</button>
            {!cause && timing && timing.mountMinutes < 60 && <label><input type="checkbox" disabled={!!confirmation} checked={mountsRested}
              onChange={e => setMountsRested(e.target.checked)} /> Mounts also completed this rest</label>}
            <button type="button" disabled={stale || submitting || disabled || !timing || invalidActivity || waiting || (correcting && !validSince) || (!abandoning && !participants.length) || (interrupted && !valid)}
              onClick={submit}>{submitting ? "Saving…" : correcting ? "Save timing" : abandoning ? "End Long Rest" : interrupted ? "Record interruption" : "Complete Rest"}</button>
          </div>
        </div>
      )}
    </div>
  );
}


function ActivityInput({ min, max, input, value, ok, total, onChange }: {
  min: number; max: number; input: string; value: number; ok: boolean; total: number;
  onChange: (input: string) => void;
}) {
  return <>
    <label className="rest-report">Watch / light activity (min)
      <input type="number" min={min} max={max} value={input} aria-invalid={!ok}
        onChange={e => onChange(e.target.value)} />
    </label>
    {ok ? <small>{duration(total - value)} asleep · {duration(value)} light activity</small>
      : <small role="alert">Enter {min}–{max} whole minutes including prior activity.</small>}
  </>;
}
