import { useSightReview } from "./AttackSight";
import { ArcaneHand } from "./ArcaneHand";
import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { compact, Targets } from "./Targets";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter?: EncounterState | null;
  loadingTurn: boolean;
  review?: boolean;
  mentions?: string[];
  done?: () => void;
  placement?: { spell: CharacterSheet["spells"][number]; castKey: string; slot?: number };
};

export function RepeatedAttack({ sheet, sheets, playerKey, roomId, turnId, encounter, loadingTurn, disabled, reload,
  review, mentions = [], done, placement }: Props) {
  const active = sheet.activeConcentration;
  const state = active?.repeatedAttack;
  const weapon = !!state?.moveFeet;
  const inOrder = encounter?.participants.some(p => p.participantId === sheet.id);
  const creatures = sheets.filter(s => s.kind === TokenKind.CHARACTER || s.tradeOpen != null);
  const [ids, pick] = useState<string[]>(() => {
    const hits = creatures.filter(s => mentions.some(m => compact(s.name) === compact(m)));
    return hits.length === 1 ? [hits[0].id] : [];
  });
  const [move, setMove] = useState(false);
  const [confirmed, confirm] = useState(false);
  const visibility = useSightReview();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function setSight(targetSheetId: string, visible: boolean, expire = false) {
    if (!state) return;
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/fey-sight`,
        { playerKey, startedAt: state.startedAt, revision: state.revision, targetSheetId, visible, expire });
    } catch {
      setError("Check the current fear effect.");
    } finally {
      await reload();
      setBusy(false);
    }
  }
  async function submit(action: "place" | "move" | "strike" | "end") {
    setBusy(true);
    setError("");
    try {
      const params = placement ? { castKey: placement.castKey, spellSlotLevel: placement.slot }
        : { startedAt: state?.startedAt, revision: state?.revision,
            reviewSight: (action === "strike" && visibility.requested) || undefined,
            targets: action === "strike" ? JSON.stringify(ids) : undefined };
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/repeat/${action}`,
        { playerKey, turnId, confirmed, ...params });
      confirm(false);
      visibility.reset();
      done?.();
    } catch (e) {
      let message = "Check the turn, preparation and current spell.";
      if (e instanceof Error) {
        try { message = JSON.parse(e.message).detail || message; } catch { /* Network failure */ }
      }
      setError(message);
    } finally {
      await reload();
      setBusy(false);
    }
  }
  if (!placement && !state) return null;
  if (loadingTurn && !placement) return <small role="status">Loading the current turn…</small>;
  if (!placement && state?.hand) return <ArcaneHand key={[state.startedAt, state.revision, turnId].join("/")}
    {...{ sheet, sheets, creatures, playerKey, roomId, turnId, reload, disabled: disabled || loadingTurn, review, done }} />;
  const prepared = sheet.spells.some(s => s.castKey === state?.castKey);
  const later = weapon && !!turnId && turnId === state?.castTurn;
  const action = placement ? "place" : move ? "move" : "strike";
  return <fieldset disabled={loadingTurn || disabled || busy}>
    <legend>{placement ? "Cast without attacking" : active?.spellName + " · Concentration"}</legend>
    {placement ? <p>{placement.spell.castingTimeLabel} · {placement.spell.repeatedAttack?.opening ||
      "Choose the force’s appearance and place it within 60 feet."} Track its position at the table.</p>
      : state && <>
        <strong>Level {state.level} · {state.remaining} caster turns left · No new slot</strong>
        <p>{state.relocation ? "Bonus Action on a later turn · " + state.relocation + " Use the caster’s distance for close hits."
          : weapon ? "Bonus Action on a later turn · Move the force up to 20 feet. Use the caster’s distance for close hits."
          : "Magic action · Regain half the Necrotic damage dealt, rounded down."}</p>
        {!inOrder && <p>Track turns and duration at the table.</p>}
        {!prepared && <p>Restore the original preparation to attack again.</p>}
        {Object.entries(state.feyFear ?? {}).map(([id, visible]) => <div key={id}><label>
          <input type="checkbox" disabled={playerKey !== "dm"} checked={visible}
            onChange={e => setSight(id, e.target.checked)} />
          {creatures.find(c => c.id === id)?.name ?? "Target"} has line of sight to caster or Fey.
          Fear ends at the start of the caster’s next turn. Check each source before moving closer.
        </label>
          {playerKey === "dm" && !inOrder && <button type="button" onClick={() => setSight(id, visible, true)}>
            End fear for {creatures.find(c => c.id === id)?.name ?? "target"}
          </button>}
        </div>)}
        {weapon && !state.relocation && prepared && !later && <label><input type="checkbox" checked={move}
          onChange={e => { setMove(e.target.checked); confirm(false); pick([]); }} /> Move without attacking</label>}
      </>}
    {(placement || (prepared && !later)) && <>
      {action === "strike" && visibility.control}
      {action === "strike" && <Targets multi={false} creatures={creatures} ids={ids} mentions={mentions}
        pick={values => { pick(values); confirm(false); }} />}
      <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
        {placement ? "I confirm placement and components." : move ? "Move up to 20 feet." :
          state?.relocation ? "I confirm the destination and target within 5 feet after relocation." :
          weapon ? "Target within 5 feet of the force after moving up to 20 feet." : "Target within reach (normally 5 feet)."}
      </label>
      <button type="button" disabled={!confirmed || (action === "strike" && !creatures.some(c => c.id === ids[0]))}
        onClick={() => submit(action)}>
        {review || (action === "strike" && visibility.requested) ? "Send to DM" : placement ? "Place " + placement.spell.nameLabel : move ? "Move force" : "Repeat attack"}
      </button>
    </>}
    {!placement && <button type="button" onClick={() => submit("end")}>End Concentration</button>}
    {error && <small role="alert">{error}</small>}
  </fieldset>;
}
