import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";

type Props = {
  sheet: CharacterSheet;
  playerKey: string;
  roomId: string;
  reload: () => Promise<void>;
  done?: () => void;
};

export function RecoverAmmunition({sheet, roomId, playerKey, reload, done}: Props) {
  const used = Object.entries(sheet.ammunitionSpent ?? {});
  const limit = Math.floor(used.reduce((sum, [, n]) => sum + n, 0) / 2);
  const [amounts, setAmounts] = useState<Record<string, number>>(() =>
    Object.fromEntries(used.map(([key]) => [key, used.length === 1 ? limit : 0])));
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  if (playerKey !== "dm" || !sheet.ammunitionFight || !used.length) return null;
  const total = Object.values(amounts).reduce((sum, n) => sum + n, 0);
  return <form onSubmit={async e => {
    e.preventDefault();
    setBusy(true);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/inventory`,
        {playerKey}, {action:"recover", minute:true, recovered:amounts, revision:sheet.ammunitionFight});
      await reload();
      done?.();
    } catch {
      setError("Could not recover ammunition. Check the fight and quantities before retrying.");
    } finally {
      setBusy(false);
    }
  }}>
    <strong>Recover ammunition</strong>
    <p>Recover up to {limit} pieces. Exclude destroyed pieces. The rest are lost.</p>
    {used.map(([key, n]) => <label key={key}>{n} {key} fired · recover
      <input type="number" min={0} max={Math.min(n, limit)} required value={amounts[key] ?? 0}
        onChange={e => setAmounts({...amounts, [key]:Number(e.target.value)})} />
    </label>)}
    <label><input type="checkbox" required /> Spent 1 minute searching after the fight</label>
    <button disabled={busy || total > limit} type="submit">Recover {total} of {limit}</button>
    {error && <small role="alert">{error}</small>}
  </form>;
}
