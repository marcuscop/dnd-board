import { useState } from "react";
import { postJson } from "../api/client";
import type { RestTiming } from "../types";

export function MarchPanel({ timing, name, roomId, playerKey, canRoll, reload }: {
  timing: RestTiming; name: string; roomId: string; playerKey: string; canRoll: boolean; reload: () => Promise<void>;
}) {
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const id = timing.marchSaves[0];
  async function resolve() {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/journey/${encodeURIComponent(id)}/save`,
        { playerKey, revision: timing.revision });
    } catch {
      setFailed(true);
    } finally {
      await reload();
      setBusy(false);
    }
  }

  return <section className="sheet-panel resolution-prompt-panel" aria-live="polite">
    <h2>{name} · Extended travel</h2>
    <strong>Constitution save · DC {timing.marchDC}</strong>
    <p>Failure adds 1 Exhaustion. Saves remaining · {timing.marchSaves.length}</p>
    {canRoll ? <button disabled={busy} onClick={resolve}>{busy ? "Resolving…" : "Resolve travel save"}</button>
      : <p>Waiting for {name} or the DM.</p>}
    {failed && <p role="alert">Couldn’t resolve the save. Check the current choice and try again.</p>}
  </section>;
}
