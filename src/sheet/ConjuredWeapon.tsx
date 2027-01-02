import { useSightReview } from "./AttackSight";
import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";
import { compact, Targets } from "./Targets";

type Props = MarkContext & {
  sheet: CharacterSheet;
  loadingTurn: boolean;
  spell?: CharacterSheet["spells"][number];
  canCast?: boolean;
  slot?: number;
  castKey?: string;
  review?: boolean;
  reviewCast?: boolean;
  mentions?: string[];
  done?: () => void;
};

export function missingPreparation(sheet: CharacterSheet) {
  const state = sheet.activeConcentration?.conjuredWeapon;
  return state && !sheet.spells.some(s => s.conjuredWeapon && s.castKey === state.castKey);
}

export function ConjuredWeapon({ roomId, playerKey, sheet, sheets, turnId, reload, disabled, loadingTurn,
  spell, canCast, slot, castKey, review, reviewCast, mentions, done }: Props) {
  const state = sheet.activeConcentration?.conjuredWeapon;
  const active = !spell || state?.castKey === spell.castKey ? state : undefined;
  const creatures = sheets.filter(s => s.kind === TokenKind.CHARACTER || s.tradeOpen != null);
  const [ids, pick] = useState<string[]>(() => {
    const hits = creatures.filter(s => mentions?.some(m => compact(s.name) === compact(m)));
    return hits.length === 1 ? [hits[0].id] : [];
  });
  const [hand, confirm] = useState(false);
  const [close, reach] = useState(false);
  const visibility = useSightReview();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const rule = spell?.conjuredWeapon;
  if (!rule && !active) return null;
  async function submit(action: "cast" | "strike" | "release" | "evoke" | "end") {
    setBusy(true);
    setError("");
    try {
      const params = action === "cast" ? { castKey, spellSlotLevel: slot, confirmed: hand }
        : { startedAt: active?.startedAt, revision: active?.revision,
            confirmed: action === "strike" ? close : hand,
            reviewSight: (action === "strike" && visibility.requested) || undefined,
            targets: action === "strike" ? JSON.stringify(ids) : undefined };
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/conjured/${action}`,
        { playerKey, turnId, ...params });
      confirm(false);
      reach(false);
      visibility.reset();
      done?.();
    } catch (e) {
      let text = "Check turn, hand and available actions.";
      if (e instanceof Error) {
        try { text = JSON.parse(e.message).detail || text; } catch { /* Network failure */ }
      }
      setError(text);
    } finally {
      setBusy(false);
      await reload();
    }
  }
  return <fieldset disabled={loadingTurn || disabled || busy}>
    <legend>{spell?.nameLabel ?? sheet.activeConcentration?.spellName} · Concentration</legend>
    {loadingTurn && <p>Loading the current turn…</p>}
    {active && <>
      <strong>Level {active.level} · {active.present ? "In hand" : "Released"} · {active.remaining} caster turns left</strong>
      <p>Track elapsed time outside initiative. Letting go removes the light and keeps Concentration.</p>
      {active.present && <>
        {rule && <>
          <p>{rule.light} Make one melee spell attack.</p>
          {visibility.control}
          <Targets multi={false} creatures={creatures} ids={ids} mentions={mentions ?? []}
            pick={values => { pick(values); reach(false); }} />
          <label><input type="checkbox" checked={close} onChange={e => reach(e.target.checked)} />
            Target within reach (normally 5 feet). Check visibility and cover with the DM.</label>
          <button type="button" disabled={!close || !creatures.some(c => c.id === ids[0])} onClick={() => submit("strike")}>
            {review || visibility.requested ? "Send strike to DM" : "Strike"} · Magic action</button>
        </>}
        <button type="button" onClick={() => submit("release")}>Let go</button>
      </>}
      <button type="button" onClick={() => submit("end")}>End Concentration</button>
    </>}
    {!rule && <p>Restore the original preparation to use this spell again.</p>}
    {!active && rule && <p>{rule.requirement} {rule.light} Evoke now, choose a target when attacking.</p>}
    {rule && !active?.present && <>
      <label><input type="checkbox" checked={hand} onChange={e => confirm(e.target.checked)} />
        {active ? "I have a free hand." : "I confirm the components and a free hand."}</label>
      <button type="button" disabled={!hand || (!active && !canCast)} onClick={() => submit(active ? "evoke" : "cast")}>
        {reviewCast ? "Send to DM · " : ""}{active ? "Evoke again" : "Evoke"} · Bonus Action</button>
    </>}
    {error && <small role="alert">{error}</small>}
  </fieldset>;
}
