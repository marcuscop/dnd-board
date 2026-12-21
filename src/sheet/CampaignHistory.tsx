import { useRef, useState } from "react";
import { apiUrl, postJson } from "../api/client";
import type { CharacterSheet } from "../types";

type Entry = {
  id: string;
  actor: string;
  summary: string;
  createdAt: number;
  dmOnly: boolean;
};

type Props = {
  roomId: string;
  playerKey: string;
  sheet?: CharacterSheet | null;
  reload: () => Promise<void>;
};

export function CampaignHistory({ roomId, playerKey, sheet, reload }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [entries, setEntries] = useState<Entry[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const path = "/api/rooms/" + encodeURIComponent(roomId);

  async function refresh() {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(apiUrl(path + "/events", { playerKey }));
      if (!response.ok) throw new Error();
      setEntries((await response.json() as Entry[]).reverse());
    } catch {
      setError("Could not load campaign history.");
    } finally {
      setBusy(false);
    }
  }

  async function correct(current: number | "stabilize") {
    if (!sheet) return;
    setBusy(true);
    try {
      const target = path + "/sheet/" + encodeURIComponent(sheet.id);
      if (current === "stabilize") await postJson(target + "/stabilize", { playerKey });
      else await postJson(target + "/hp", { playerKey }, { current });
      await reload();
      await refresh();
    } catch {
      setError("Could not confirm the correction. Check the sheet and finish any pending decisions.");
      setBusy(false);
    }
  }

  return <>
    <button onClick={() => { dialog.current?.showModal(); void refresh(); }}>
      {sheet ? "History & HP" : "Campaign history"}
    </button>
    <dialog ref={dialog} className="campaign-history" aria-label="Campaign history">
      <button className="close-history" onClick={() => dialog.current?.close()}>Close</button>
      <h2>Campaign history</h2>
      {sheet && <form onSubmit={event => {
        event.preventDefault();
        void correct(Number(new FormData(event.currentTarget).get("hp")));
      }}>
        <label>{sheet.name} · HP
          <input key={sheet.id + "-" + sheet.hp.current} name="hp" type="number" required min={0}
            max={sheet.hp.max} defaultValue={sheet.hp.current} /> / {sheet.hp.max}
        </label>
        <button disabled={busy}>Correct HP</button>
      </form>}
      {sheet?.kind === "character" && sheet.hp.current === 0 && !sheet.conditions.includes("dead") && (
        sheet.deathSaves?.stable ? <p>Stable · After 1d4 hours without healing, set HP to 1.</p> :
          <p>After a successful DC 10 Wisdom (Medicine) check or a DM ruling,{" "}
            <button disabled={busy} onClick={() => correct("stabilize")}>Stabilize</button>
          </p>
      )}
      {error && <p role="alert">{error}</p>}
      <button onClick={refresh} disabled={busy}>{busy ? "Updating…" : "Refresh history"}</button>
      {!entries.length && !busy && !error && <p>No events yet.</p>}
      <ol>{entries.map(entry => <li key={entry.id}>
        <small>{new Date(entry.createdAt / 1e6).toLocaleString()} · {entry.actor}{entry.dmOnly && " · DM only"}</small>
        <div>{entry.summary}</div>
      </li>)}</ol>
    </dialog>
  </>;
}
