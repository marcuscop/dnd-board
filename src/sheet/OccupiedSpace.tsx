import { useRef, useState } from "react";
import type { CharacterSheet } from "../types";

export const sizes = ["tiny", "small", "medium", "large", "huge", "gargantuan"];
const footprints = ["4 per square", "1 square", "1 square", "2×2 squares", "3×3 squares", "4×4 squares"];

export function SizeChoice({ label, value, change, fixed }: {
  label: string; value: string; change: (size: string) => void; fixed?: boolean;
}) {
  return <label>{label}
    <select value={value} disabled={fixed} onChange={e => change(e.target.value)}>
      <option value="">Choose size</option>
      {sizes.map((s, i) => <option key={s} value={s}>{s} · {footprints[i]}</option>)}
    </select>
  </label>;
}

function useSizes(sheet: CharacterSheet) {
  const [chosen, choose] = useState("");
  const [other, setOther] = useState("");
  const mover = sheet.creatureSize || chosen;
  const gap = sizes.indexOf(other) - sizes.indexOf(mover);
  const fields = <>
    <SizeChoice label="Mover size" value={mover} change={choose} fixed={!!sheet.creatureSize} />
    <SizeChoice label="Occupant size" value={other} change={setOther} />
  </>;
  return { mover, other, gap, fields };
}

export function usePassage(sheet: CharacterSheet, moving: boolean) {
  const { mover, other, gap, fields } = useSizes(sheet);
  const [enabled, enable] = useState(false);
  const [passage, select] = useState("ordinary");
  const [stop, setStop] = useState(false);
  const active = moving && enabled;
  const free = passage === "ally" || other === "tiny";
  const reason = !active ? "" : !mover || !other ? "Confirm both creature sizes."
    : stop ? "Cannot willingly stop in another creature’s space."
    : passage === "nimbleness" && gap < 1 ? "Halfling Nimbleness requires a larger occupant."
    : passage === "ordinary" && !free && Math.abs(gap) < 2 ? "No ordinary passage through this space." : "";
  const terrain = active && !reason && !free;
  return {
    reason, terrain, reset: () => { enable(false); select("ordinary"); setStop(false); },
    params: active ? { moverSize: mover, occupantSize: other, passage, stopOccupied: stop } : {},
    control: <>
      <label><input type="checkbox" checked={enabled} onChange={e => enable(e.target.checked)} />Cross another creature’s space</label>
      {enabled && <>
        {fields}
        <label>Passage through
          <select value={passage} onChange={e => select(e.target.value)}>
            <option value="ordinary">Other creature · Tiny or 2+ sizes apart</option>
            <option value="ally">Ally</option>
            <option value="incapacitated">Incapacitated non-ally</option>
            <option value="nimbleness">Larger non-ally · Halfling Nimbleness</option>
          </select>
        </label>
        <label><input type="checkbox" checked={stop} onChange={e => setStop(e.target.checked)} />Willingly stop in that space</label>
        <small>Confirm with the DM. Record only the distance inside the space. Resolve departures separately.</small>
        {terrain && <p>Occupancy adds Difficult Terrain once.</p>}
      </>}
    </>
  };
}

export function SharedEnd({ sheet, busy, advance, error }: {
  sheet: CharacterSheet; busy: boolean; advance: (params: URLSearchParams) => Promise<void>; error: string | null;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { mover, other, gap, fields } = useSizes(sheet);
  const ready = !!mover && !!other;
  const falls = mover !== "tiny" && gap >= 0;
  return <>
    <button className="encounter-launch" aria-label="Shared space ruling" title="End turn in shared space"
      disabled={busy} onClick={() => dialog.current?.showModal()}>
      <svg width="22" height="22" viewBox="0 0 24 24" stroke="currentColor" fill="none" strokeWidth="1.8" aria-hidden="true">
        <rect x="3" y="3" width="12" height="12" rx="2"/><rect x="9" y="9" width="12" height="12" rx="2"/>
      </svg>
    </button>
    <dialog ref={dialog} className="shared-end" aria-label="Shared space" onCancel={e => { if (busy) e.preventDefault(); }}>
      <strong>{sheet.name} · End turn in shared space</strong>
      <p>Use for involuntary overlap. Choose the largest other creature sharing this space.</p>
      {fields}
      {ready && <p>{falls ? "Falls Prone unless immune or already Prone." : "Tiny or larger than the occupant. No new Prone condition."}</p>}
      {error && <p role="alert">{error}</p>}
      <button disabled={busy} onClick={() => dialog.current?.close()}>Cancel</button>
      <button disabled={busy || !ready} onClick={() => advance(new URLSearchParams({ moverSize: mover, occupantSize: other }))}>
        {busy ? "…" : "Confirm and end turn"}
      </button>
    </dialog>
  </>;
}
