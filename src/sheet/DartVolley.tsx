import { useCardAssignments } from "./Targets";
import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";
import "./DartVolley.css";

type Props = MarkContext & {
  sheet: CharacterSheet;
  spell: CharacterSheet["spells"][number];
  castKey: string;
  slot?: number;
  count: number;
  initial?: string[];
  review: boolean;
  done?: () => void;
};

export function ManualDartHint() {
  return <small>For individual cards, agree on all assignments and reactions with the DM before rolling any dart.</small>;
}

export function DartVolley({ sheet, sheets, spell, castKey, count, slot, roomId, playerKey, turnId,
  reload, disabled, initial, review, done }: Props) {
  const [targets, setTargets] = useState(() => Array.from({ length: count }, (_, i) => initial?.[i] ?? ""));
  const [confirmed, confirm] = useState(false);
  const [intent, setIntent] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const creatures = sheets.filter(s => (s.kind === TokenKind.CHARACTER || s.tradeOpen != null) && !s.conditions.includes("dead"));
  const eligible = (id: string) => id === "@invalid" || creatures.some(s => s.id === id);
  const stale = targets.some(id => id && !eligible(id));
  const ready = !busy && !disabled && !stale && targets.length === count && targets.every(Boolean) && confirmed;

  function assign(ids: string[]) {
    setTargets(ids);
    confirm(false);
    setError("");
  }

  useCardAssignments(creatures, targets, assign, disabled || busy);

  async function submit() {
    if (!ready) return;
    setBusy(true);
    setError("");
    const ids = targets.filter(id => id !== "@invalid");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/volley`,
        { playerKey, turnId }, {
          castKey, slot, targets: ids, invalid: count - ids.length, confirmed, intent: intent.trim() || undefined
        });
      assign(targets.map(() => ""));
      setIntent("");
      done?.();
    } catch (e) {
      let message = "Check the turn, targets and casting cost.";
      if (e instanceof Error) {
        try {
          const { detail } = JSON.parse(e.message);
          if (typeof detail === "string") message = detail;
        } catch { /* Network failure */ }
      }
      setError(message);
      confirm(false);
    } finally {
      setBusy(false);
      await reload();
    }
  }

  return <form className="dart-volley" onSubmit={e => { e.preventDefault(); void submit(); }}>
    <fieldset disabled={busy || disabled}>
      <legend>Assign all {count} darts</legend>
      <small>Darts strike simultaneously. Choose their order now. Confirm special sight and defenses with the DM.
        If Charmed, exclude your charmer. Invalid darts are spent without effect.</small>
      {!turnId && <small>Outside initiative, resolve reactions and apply active defenses at the table before casting.</small>}
      <div className="dart-assignments">
        {targets.map((id, i) => <label key={i}>Dart {i + 1}
          <select data-initial={i === 0 ? "" : undefined} value={id} required
            onChange={e => assign(targets.map((v, j) => i === j ? e.target.value : v))}>
            <option disabled value="">Choose a creature</option>
            {id && !eligible(id) && <option disabled value={id}>Target unavailable</option>}
            {creatures.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
            <option value="@invalid">Invalid target · no effect (DM ruling)</option>
          </select>
        </label>)}
      </div>
      <button type="button" disabled={!eligible(targets[0])}
        onClick={() => assign(targets.map(() => targets[0]))}>All darts to first target</button>
      <label><input type="checkbox" checked={confirmed} disabled={stale || !targets.every(Boolean)}
        onChange={e => confirm(e.target.checked)} />
        I can speak and gesture. I can see each valid target within {spell.targeting.distanceFeet} feet with a clear path.</label>
      {review && <label>Intent (optional)
        <input value={intent} onChange={e => setIntent(e.target.value)} maxLength={160} />
      </label>}
      {(stale || error) && <small role="alert">{stale ? "Choose a replacement for each unavailable target." : error}</small>}
      <button type="submit" className="quick-submit" disabled={!ready}>
        {busy ? "Sending…" : review ? "Send to DM" : "Cast " + spell.nameLabel}
      </button>
    </fieldset>
  </form>;
}
