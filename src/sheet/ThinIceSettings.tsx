import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet, ThinIce } from "../types";
import { characterLabel } from "./sheetUtils";

type Props = {
  state: ThinIce; sheets: CharacterSheet[]; roomId: string; playerKey: string;
  reload: () => Promise<void>; disabled: boolean;
};

export function ThinIceSettings({ state, sheets, roomId, playerKey, reload, disabled }: Props) {
  const [selected, select] = useState("");
  const [name, setName] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, show] = useState("");
  const square = state.squares.find(s => s.name === selected) ?? state.squares[0];

  async function send(action: "create" | "load" | "retire", data = {}) {
    if (busy || disabled) return;
    const location = action === "create" ? name.trim().replace(/\s+/g, " ") : square.name;
    setBusy(true);
    try {
      const result = await postJson<{summary: string}>("/api/rooms/" + encodeURIComponent(roomId) + "/thin-ice",
        {playerKey}, {revision: state.revision, action, name: location, ...data});
      show(location + " · " + result.summary);
      if (action === "create") { select(location); setName(""); }
    } catch {
      show("Check the square name, current loads and pending decisions. Remove occupants before retiring intact ice.");
    } finally {
      try { await reload(); } finally { setBusy(false); }
    }
  }

  return <details className="settings-section">
    <summary>Thin Ice</summary>
    <fieldset className="thin-ice" disabled={disabled || busy}>
      <small>Each 10-foot square has a hidden tolerance of 3d10 × 10 lb. Only the DM sees loads and limits.</small>
      <label>New square <input maxLength={64} value={name} placeholder="West bank" onChange={e => setName(e.target.value)} /></label>
      <button type="button" disabled={!name.trim()} onClick={() => send("create")}>Roll tolerance</button>
      {square && <>
        <label>Ice square <select value={square.name} onChange={e => { select(e.target.value); show(""); }}>
          {state.squares.map(s => <option key={s.name} value={s.name}>{s.name}{s.broken ? " · broken" : ""}</option>)}
        </select></label>
        <strong>{square.total} / {square.tolerance} lb · {square.broken ? "broken" : "holding"}</strong>
        <small>({square.dice.join(" + ")}) × 10 lb</small>
        {!square.broken && <LoadEditor key={JSON.stringify([state.revision, square.name])}
          square={square} sheets={sheets} state={state} submit={data => send("load", data)} />}
        {(square.broken || !Object.keys(square.occupants).length) &&
          <button type="button" onClick={() => send("retire")}>Retire square</button>}
      </>}
      {message && <small role="status">{message}</small>}
    </fieldset>
  </details>;
}

function LoadEditor({ square, state, sheets, submit }: Pick<Props, "sheets" | "state"> & {
  square: ThinIce["squares"][number]; submit: (data: object) => void;
}) {
  const [loads, setLoads] = useState<Record<string, string>>(() =>
    Object.fromEntries(Object.entries(square.occupants).map(([id, pounds]) => [id, String(pounds)])));
  const [other, setOther] = useState(String(square.other));
  const occupants = Object.entries(loads).filter(([id]) => sheets.some(s => s.id === id)).map(([id, pounds]) => ({id, pounds: Number(pounds)}));
  const invalid = [other, ...Object.values(loads)].some(v => !v || Number(v) < 0 || Number(v) > 1e9 || !Number.isFinite(Number(v)));
  const total = occupants.reduce((sum, item) => sum + item.pounds, Number(other));
  return <>
    <small>Include carried gear. Check everyone on this square. Update after each change. Excess weight drops everyone into Frigid Water.</small>
    {sheets.map(s => {
      const here = Object.hasOwn(loads, s.id);
      const elsewhere = state.squares.find(a => a !== square && !a.broken && Object.hasOwn(a.occupants, s.id));
      return <div key={s.id}>
        <label><input type="checkbox" disabled={!!elsewhere} checked={here} onChange={e => {
          const next = {...loads};
          if (e.target.checked) next[s.id] = ""; else delete next[s.id];
          setLoads(next);
        }} />{characterLabel(s, sheets)}{elsewhere && " · " + elsewhere.name}</label>
        {here && <label>{s.name} load (lb) <input type="number" min={0} step="any" value={loads[s.id]}
          onChange={e => setLoads({...loads, [s.id]: e.target.value})} /></label>}
      </div>;
    })}
    <label>Other weight (lb) <input type="number" min={0} step="any" value={other} onChange={e => setOther(e.target.value)} /></label>
    <button type="button" disabled={invalid} onClick={() => submit({occupants, other: Number(other)})}>
      Apply load{!invalid && " · " + Number(total.toPrecision(12)) + " lb"}
    </button>
  </>;
}
