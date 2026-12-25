import { createPortal } from "react-dom";
import { useEffect, useRef, useState } from "react";
import { apiUrl, postJson } from "../api/client";
import type { CharacterSheet } from "../types";

type Entry = {
  id: string;
  actor: string;
  summary: string;
  createdAt: number;
  dmOnly: boolean;
};

type Props = { roomId: string; playerKey: string };

export function CampaignHistory({ roomId, playerKey, refreshSlot }: Props & { refreshSlot: HTMLElement | null }) {
  const [entries, setEntries] = useState<Entry[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(true);
  const [revision, refresh] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      setBusy(true);
      setError("");
      try {
        const path = "/api/rooms/" + encodeURIComponent(roomId) + "/events";
        const response = await fetch(apiUrl(path, { playerKey }), { signal: controller.signal });
        if (!response.ok) throw new Error();
        const data: Entry[] = await response.json();
        if (!controller.signal.aborted) setEntries(data.reverse());
      } catch {
        if (!controller.signal.aborted) setError("Could not load campaign history.");
      } finally {
        if (!controller.signal.aborted) setBusy(false);
      }
    }
    void load();
    return () => controller.abort();
  }, [roomId, playerKey, revision]);

  return <div className="history-feed">
      {refreshSlot && createPortal(<button type="button" className="refresh-history" aria-label="Refresh history"
        title={busy ? "Refreshing history…" : "Refresh history"} disabled={busy} aria-busy={busy}
        onClick={() => refresh(n => n + 1)}>
        <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor"
          strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M20.5 10a8.6 8.6 0 1 0-.8 6M21 4v6h-6"/>
        </svg>
      </button>, refreshSlot)}
      {error && <p role="alert">{error}</p>}
      {!entries.length && !busy && !error && <p>No events yet.</p>}
      <ol>{entries.map(entry => <li className="roll-log-row" key={entry.id}>
        <time title={new Date(entry.createdAt / 1e6).toLocaleString()}>{new Date(entry.createdAt / 1e6).toLocaleTimeString()}</time>
        <span><strong>{entry.actor}{entry.dmOnly && " · DM only"}</strong> · {entry.summary}</span>
      </li>)}</ol>
  </div>;
}

export function HitPointCorrection({ roomId, playerKey, sheet, reload }: Props & {
  sheet: CharacterSheet; reload: () => Promise<void>;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const path = "/api/rooms/" + encodeURIComponent(roomId);

  async function correct(current: number | "stabilize") {
    setError("");
    setBusy(true);
    try {
      const target = path + "/sheet/" + encodeURIComponent(sheet.id);
      if (current === "stabilize") await postJson(target + "/stabilize", { playerKey });
      else await postJson(target + "/hp", { playerKey }, { current });
      await reload();
    } catch {
      setError("Could not confirm the correction. Check the sheet and finish any pending decisions.");
    } finally {
      setBusy(false);
    }
  }

  return <>
    <button onClick={() => { setError(""); dialog.current?.showModal(); }}>Manage HP</button>
    <dialog ref={dialog} className="hp-correction" aria-label="Manage HP">
      <button className="close-history" onClick={() => dialog.current?.close()}>Close</button>
      <h2>Manage HP</h2>
      <p role="status">Current HP · {sheet.hp.current} / {sheet.hp.max}</p>
      <form onSubmit={event => {
        event.preventDefault();
        void correct(Number(new FormData(event.currentTarget).get("hp")));
      }}>
        <label>{sheet.name} · HP
          <input key={sheet.id + "-" + sheet.hp.current} name="hp" type="number" required min={0}
            max={sheet.hp.max} defaultValue={sheet.hp.current} /> / {sheet.hp.max}
        </label>
        <button disabled={busy}>Correct HP</button>
      </form>
      {sheet.kind === "character" && sheet.hp.current === 0 && !sheet.conditions.includes("dead") && (
        sheet.deathSaves?.stable ? <p>Stable · After 1d4 hours without healing, set HP to 1.</p> :
          <p>After a successful DC 10 Wisdom (Medicine) check or a DM ruling,{" "}
            <button disabled={busy} onClick={() => correct("stabilize")}>Stabilize</button>
          </p>
      )}
      {error && <p role="alert">{error}</p>}
    </dialog>
  </>;
}
