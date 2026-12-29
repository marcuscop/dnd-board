import { useState } from "react";

import type { CharacterSheet, ResourceId } from "../types";

export type RestHitDieSelection = {
  sheetId: string;
  resourceId: ResourceId;
  count: number;
};

type RestControlsProps = {
  sheets: CharacterSheet[];
  disabled: boolean;
  onRest: (rest: "short" | "long", hitDice?: RestHitDieSelection[]) => Promise<boolean>;
};

export function RestControls({ sheets, disabled, onRest }: RestControlsProps) {
  const [mode, setMode] = useState<"short" | "long" | null>(null);
  const [selections, setSelections] = useState<RestHitDieSelection[]>([]);
  const [submitting, setSubmitting] = useState(false);

  const eligible = sheets.filter(sheet => sheet.hp.current > 0 && !sheet.conditions.includes("dead"));

  const setCount = (sheetId: string, resourceId: ResourceId, count: number) => {
    setSelections((current) => [
      ...current.filter((selection) => selection.sheetId !== sheetId || selection.resourceId !== resourceId),
      ...(count > 0 ? [{ sheetId, resourceId, count }] : [])
    ]);
  };

  const submit = async () => {
    if (!mode || submitting) return;
    setSubmitting(true);
    try {
      if (await onRest(mode, mode === "short" ? selections.filter(s => eligible.some(sheet => sheet.id === s.sheetId)) : [])) {
        setMode(null);
        setSelections([]);
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="rest-actions">
      <button type="button" disabled={disabled} title="Short Rest" aria-label="Short Rest"
        aria-expanded={mode === "short"} onClick={() => setMode(mode === "short" ? null : "short")}>
        <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M3 9h14v6a5 5 0 0 1-5 5H8a5 5 0 0 1-5-5ZM17 10h2a3 3 0 0 1 0 6h-2"/>
          <path d="M6 6c1.6-1.5-1.6-2.5 0-4M10 6c1.6-1.5-1.6-2.5 0-4M14 6c1.6-1.5-1.6-2.5 0-4"/>
        </svg>
      </button>
      <button type="button" disabled={disabled} title="Long Rest" aria-label="Long Rest"
        aria-expanded={mode === "long"} onClick={() => setMode(mode === "long" ? null : "long")}>
        <svg width="23" height="23" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="1.7" strokeLinejoin="round" aria-hidden="true">
          <path d="M21 14A9.4 9.4 0 0 1 10 3a9.4 9.4 0 1 0 11 11Z"/>
        </svg>
      </button>
      {mode && (
        <div className="rest-panel" role="dialog" aria-label={`${mode === "short" ? "Short" : "Long"} Rest`}>
          <div className="rest-panel-heading">
            <strong>{mode === "short" ? "Short Rest" : "Long Rest"}</strong>
            <button type="button" aria-label="Close rest panel" title="Close" onClick={() => setMode(null)}>X</button>
          </div>
          <p>{mode === "short"
            ? "Confirm 1 hour of light activity or rest. Rolling Initiative, taking damage or casting a spell above level 0 interrupts the rest."
            : "Confirm at least 16 hours elapsed between the end of the previous Long Rest and the start of this one. Confirm 8 hours of rest, including at least 6 asleep and at most 2 of light activity. Apply any special sleep rules."}</p>
          {mode === "long" && <details>
            <summary>Interruptions</summary>
            Rolling Initiative, damage, a spell above level 0 or 1 hour of walking or other physical exertion interrupts the rest.
            After at least 1 hour of rest, resolve a Short Rest. If resuming immediately, add 1 hour per interruption.
          </details>}
          <small>Only living characters who started with at least 1 HP qualify. The DM tracks time.</small>
          <div className="rest-panel-characters">
            {eligible.map((sheet) => (
              <div className="rest-panel-character" key={sheet.id}>
                <div className="rest-panel-character-heading">
                  <span>{sheet.name}</span>
                  <span>{sheet.hp.current}/{sheet.hp.max} HP</span>
                </div>
                {mode === "short" && sheet.resources.filter((resource) => resource.kind === "hitDie" && resource.currentUses > 0).map((resource) => (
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
          <div className="rest-panel-actions">
            <button type="button" onClick={() => setMode(null)}>Cancel</button>
            <button type="button" disabled={submitting || disabled || !eligible.length} onClick={submit}>{submitting ? "Resting..." : "Complete Rest"}</button>
          </div>
        </div>
      )}
    </div>
  );
}
