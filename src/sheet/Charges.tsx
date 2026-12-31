import { cleanName } from "./sheetUtils";
import { useState } from "react";
import type { CharacterSheet, EncounterState, ShortRests } from "../types";

export const maxShortRestTarget = 8;

type Pool = CharacterSheet["resources"][number];
type Participant = EncounterState["participantStates"][number];

export function RemainingAttacks({ participant }: { participant?: Participant }) {
  const count = participant?.activeActions.reduce((total, {key, remainingParts}) =>
    key.kind === "attackAction" && key.sourceId === "attack" ? total + remainingParts : total, 0);
  return count ? <span className="charge">{count} {count === 1 ? "attack" : "attacks"} remaining</span> : null;
}

function Charge({ label, current, maximum, hint }: {
  label: string; current: number; maximum: number; hint?: string;
}) {
  return <span className="charge" title={hint} data-empty={current === 0}>
    {label} <b>{current}/{maximum}</b>
  </span>;
}

function PoolCharge({ pool }: { pool: Pool }) {
  const label = pool.spellSlotLevel && pool.resource !== "pactMagicSlots"
    ? "Level " + pool.spellSlotLevel : pool.name;
  const hint = pool.recoveries.map(r => {
    const recovery = r.restoreTo != null ? "restore to " + Math.min(pool.maxUses, r.restoreTo)
      : r.amount == null ? "full" : "+" + r.amount;
    return r.triggerLabel + " · " + recovery;
  }).join(", ");
  return <Charge label={label} current={pool.currentUses} maximum={pool.maxUses} hint={hint || pool.description} />;
}

export function SheetCharges({ sheet, participant }: { sheet: CharacterSheet; participant?: Participant }) {
  const slots = sheet.resources.filter(r => r.kind === "spellSlot");
  const uses = sheet.resources.filter(r => r.kind !== "spellSlot");
  if (!participant && !sheet.resources.length) return null;
  return <section className="sheet-charges" aria-label="Remaining uses">
    {participant && <div><strong>Turn</strong>
      {participant.resources.map(r => <Charge key={r.resource}
        label={cleanName(r.resource)}
        current={r.current} maximum={r.maximum} />)}
      <RemainingAttacks participant={participant} />
      {participant.allowances.map(a => <span key={a.sourceResource + a.sourceGrantIndex}>
        +{a.amount} {cleanName(a.resource)} {a.allowedCategories.length > 0 && "(" + a.allowedCategories.join(", ") + ")"}
      </span>)}
    </div>}
    {!!slots.length && <div><strong>Spell slots</strong>{slots.map(r => <PoolCharge key={r.id} pool={r} />)}</div>}
    {!!uses.length && <div><strong>Resources</strong>{uses.map(r => <PoolCharge key={r.id} pool={r} />)}</div>}
  </section>;
}

export function RestSettings({ roomId, playerKey, rests, reload }: {
  roomId: string; playerKey: string; rests: ShortRests; reload: () => Promise<void>;
}) {
  const [value, setValue] = useState(String(rests.target ?? ""));
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  return <details className="settings-section">
    <summary>Short Rests</summary>
    <form className="rest-target" onSubmit={async e => {
      e.preventDefault();
      const query = new URLSearchParams({ playerKey });
      if (value !== "") query.set("target", String(Number(value)));
      setSaving(true);
      setError("");
      try {
        const response = await fetch(`/api/rooms/${encodeURIComponent(roomId)}/short-rest-target?${query}`, { method: "POST" });
        if (!response.ok) throw new Error("Could not save. Finish pending choices and try again.");
        await reload();
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not save the target.");
      } finally {
        setSaving(false);
      }
    }}>
      <small>{rests.taken} taken since the last Long Rest. Set up to {maxShortRestTarget} dots. Filled dots show remaining rests. Leave blank to hide the dots. A target never blocks a rest.</small>
      <label>Target per Long Rest <input type="number" min="0" max={maxShortRestTarget} placeholder="None"
        value={value} onChange={e => setValue(e.target.value)} /></label>
      <button disabled={saving || Number(value) > maxShortRestTarget || value === String(rests.target ?? "")}>{saving ? "Saving…" : "Save target"}</button>
      {Number(value) > maxShortRestTarget && <small role="alert">Choose at most {maxShortRestTarget} Short Rests.</small>}
      {error && <small role="alert">{error}</small>}
    </form>
  </details>;
}
