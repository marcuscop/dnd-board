import { useSightReview } from "./AttackSight";
import { useState } from "react";
import { postJson } from "../api/client";
import type { CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";
import { Targets } from "./Targets";

const effects = {
  fist: ["Clenched Fist", "Melee spell attack within 5 feet of the hand. Use caster distance for close hits."],
  push: ["Forceful Hand", "Huge or smaller within 5 feet. Strength save or push. The hand follows within 5 feet."],
  grasp: ["Grasping Hand", "Huge or smaller within 5 feet. Dexterity save or Grappled."],
  interpose: ["Interposing Hand", "Half Cover for the caster against attacks and effects from or through this space. Difficult Terrain for enemies."],
  crush: ["Crush", "Separate Bonus Action against the held creature. No movement, attack roll or save."],
};
export type HandMode = keyof typeof effects;

export function HandChoice({ mode, select, holding, later = true }: {
  mode: HandMode; select: (mode: HandMode) => void; holding?: boolean; later?: boolean;
}) {
  return <>
    <label>Hand effect
      <select value={mode} onChange={e => select(e.target.value as HandMode)}>
        {(Object.keys(effects) as HandMode[]).filter(key =>
          key === "crush" ? holding : later && (key !== "grasp" || !holding)
        ).map(key => <option value={key} key={key}>{effects[key][0]}</option>)}
      </select>
    </label>
    <p>{effects[mode][1]}</p>
  </>;
}

type Props = MarkContext & { sheet: CharacterSheet; creatures: CharacterSheet[]; review?: boolean; done?: () => void };

export function ArcaneHand({ roomId, playerKey, sheet, creatures, turnId, disabled, reload, review, done }: Props) {
  const state = sheet.activeConcentration!.repeatedAttack!;
  const hand = state.hand!;
  const later = !turnId || turnId !== state.castTurn;
  const [mode, select] = useState<HandMode>(later ? "fist" : "crush");
  const [ids, pick] = useState<string[]>([]);
  const [confirmed, confirm] = useState(false);
  const visibility = useSightReview();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [hp, setHp] = useState(String(hand.current));
  const prepared = sheet.spells.some(s => s.castKey === state.castKey);
  const victim = creatures.find(c => c.id === hand.victim);
  const eligible = hand.victim ? creatures.filter(c => c.id === hand.victim) : creatures;
  const needsTarget = mode !== "crush" && mode !== "interpose";
  const canCommand = prepared && (later || !!victim);
  async function send(action: "strike" | "release" | "end" | "adjust", edit?: { hp?: number; cover?: boolean }) {
    setBusy(true);
    setError("");
    try {
      const path = action === "adjust" ? "hand" : "repeat/" + action;
      const recipients = mode === "crush" ? [hand.victim] : ids;
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/${path}`, {
        playerKey, turnId, startedAt: state.startedAt, revision: state.revision, confirmed, ...edit,
        hand: action === "strike" ? mode : undefined,
        reviewSight: (action === "strike" && mode === "fist" && visibility.requested) || undefined,
        targets: action === "strike" && mode !== "interpose" ? JSON.stringify(recipients) : undefined
      });
      visibility.reset();
      done?.();
    } catch {
      setError("Check your turn, target, hand and available actions.");
    } finally {
      await reload();
      setBusy(false);
    }
  }
  return <fieldset disabled={busy || disabled}>
    <legend>Arcane Hand · Level {state.level} · {state.remaining} caster turns left</legend>
    <p>Large object · AC 20 · HP {hand.current}/{hand.maximum} · Immune to Poison and Psychic damage. Does not occupy its space.</p>
    {hand.interposing && <p>{effects.interpose[1]} {hand.cover ? "Half Cover applied." : "DM checks each path."}</p>}
    {playerKey === "dm" && <>
      <label>Hand HP after damage
        <input type="number" min={0} max={hand.maximum} value={hp} onChange={e => setHp(e.target.value)} />
      </label>
      <button type="button" disabled={!hp || !Number.isInteger(+hp) || +hp < 0 || +hp > hand.maximum || +hp === hand.current}
        onClick={() => send("adjust", { hp: +hp })}>{hp === "0" ? "Destroy hand" : "Update hand HP"}</button>
      {hand.interposing && <label><input type="checkbox" checked={hand.cover}
        onChange={e => send("adjust", { cover: e.target.checked })} />Apply Half Cover until cleared or next command</label>}
    </>}
    {hand.victim && <>
      <p>Holding {victim?.name ?? "a creature"} · Escape DC {hand.escapeDC}. Drag at double cost except Small or Tiny. Release if separated or before targeting another creature.</p>
      <button type="button" onClick={() => send("release")}>Release hold</button>
    </>}
    {!turnId && <small>Track turns and the one-minute duration at the table.</small>}
    {!prepared && <p>Restore the original preparation to command the hand.</p>}
    {canCommand ? <>
      <HandChoice mode={mode} select={m => { select(m); pick([]); confirm(false); }} holding={!!victim} later={later} />
      {mode === "fist" && visibility.control}
      {needsTarget && <Targets creatures={eligible} multi={false} mentions={[]} ids={ids} pick={v => { pick(v); confirm(false); }} />}
      <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
        {mode === "crush" ? "Crush the held creature." : "I confirm movement up to 60 feet before the effect, reach and any size limit."}
      </label>
      <button type="button" disabled={!confirmed || (needsTarget && !eligible.some(c => c.id === ids[0]))}
        onClick={() => send("strike")}>{review || (mode === "fist" && visibility.requested) ? "Send to DM" : "Use Bonus Action"}</button>
    </> : prepared && <p>Command the hand as a Bonus Action on a later turn.</p>}
    <button type="button" onClick={() => send("end")}>End Concentration</button>
    {error && <small role="alert">{error}</small>}
  </fieldset>;
}
