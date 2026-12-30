import { useState } from "react";
import { postJson } from "../api/client";
import type { RestTiming } from "../types";

export function formatElapsed(seconds: number) {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  return [hours && hours + " h", minutes && minutes + " min", seconds % 60 && seconds % 60 + " s"]
    .filter(Boolean).join(" ") || "0 s";
}

export function TimeSettings({ timing, roomId, playerKey, reload, isDm, disabled }: {
  timing: RestTiming; roomId: string; playerKey: string; reload: () => Promise<void>;
  isDm: boolean; disabled: boolean;
}) {
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const minutes = Number(input);
  const blocked = disabled || !!timing.stage || !!timing.interruptions;
  return <details className="settings-section">
    <summary>Elapsed time</summary>
    <form className="rest-target" onSubmit={async e => {
      e.preventDefault();
      if (!isDm || busy || blocked || !minutes) return;
      setBusy(true);
      setFailed(false);
      try {
        await postJson(`/api/rooms/${encodeURIComponent(roomId)}/time`, { playerKey }, { minutes, revision: timing.revision });
        setInput("");
      } catch {
        setFailed(true);
      } finally {
        await reload();
        setBusy(false);
      }
    }}>
      <strong>Recorded time · {formatElapsed(timing.trackedSeconds)}</strong>
      <small>Includes completed rounds, travel, recorded rest periods and time added by the DM.</small>
      {isDm && <>
        <small>Only add time outside those periods. This spends fuel and advances tracked durations and Long Rest waits. It grants no recovery.</small>
        <label>Minutes to advance <input type="number" min="1" max="1440" required value={input}
          disabled={blocked || busy} onChange={e => setInput(e.target.value)} /></label>
        <button disabled={blocked || busy || !Number.isInteger(minutes) || minutes < 1 || minutes > 1440}>
          {busy ? "Saving…" : "Advance time"}
        </button>
        {blocked && <small>Finish travel, combat, pending choices or the resumed rest first.</small>}
        {failed && <small role="alert">Check the current time before trying again.</small>}
      </>}
    </form>
  </details>;
}
