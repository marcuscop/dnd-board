import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

export function IcePosition({ sheet, roomId, playerKey, turnId, disabled, reload }: MarkContext & { sheet: CharacterSheet }) {
  const [busy, setBusy] = useState(false);
  const [error, show] = useState(false);
  const present = !!sheet.ice?.present;
  if (playerKey !== "dm") return present ? <p>On Slippery Ice · DC 10 Dexterity save at turn start</p> : null;

  async function report() {
    show(false);
    setBusy(true);
    try {
      await postJson("/api/rooms/" + encodeURIComponent(roomId) + "/sheet/" + encodeURIComponent(sheet.id) + "/ice",
        { playerKey, turnId, present: !present, revision: sheet.ice?.revision ?? "initial" });
    } catch {
      show(true);
    } finally {
      setBusy(false);
      await reload();
    }
  }

  return <details>
    <summary>Slippery Ice · {present ? "on ice" : "off ice"}</summary>
    <p>Use Move or Crawl for ordinary travel. Report placement or displacement here without spending movement.
      Save at turn start and on first entry each turn (DC 10 Dexterity or Prone).</p>
    <button type="button" disabled={disabled || busy || (!present && sheet.conditions.includes("dead"))} onClick={report}>
      {present ? "Leave ice" : turnId ? "Report entry onto ice" : "Place on ice"}
    </button>
    {error && <small role="alert">Check the current turn, position and pending decisions.</small>}
  </details>;
}
