import { useRef, useState, type Ref } from "react";

import { sizes } from "./OccupiedSpace";
import { compact, Targets } from "./Targets";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";

type Action = "grapple" | "prone" | "push" | "release" | "escapeAthletics" | "escapeAcrobatics";

export function strikeSize(actor?: CharacterSheet, target?: CharacterSheet) {
  const from = actor?.creatureSize;
  const to = target?.creatureSize;
  const blocked = !!from && !!to && sizes.indexOf(to) > sizes.indexOf(from) + 1;
  const hint = blocked ? "Target too large. Choose a creature at most one size larger."
    : from && to ? "Size allowed." : "Confirm missing sizes with the DM before submitting.";
  return {blocked, hint: target ? (from || "unknown") + " → " + (to || "unknown") + " · " + hint : ""};
}

export function StrikeDC({sheet, choice}: {sheet: CharacterSheet; choice?: Ref<HTMLSelectElement>}) {
  const dc = sheet.strikeDCs;
  if (!dc) return null;
  if (dc.dexterity === undefined) return <small>Strength DC {dc.strength}</small>;
  return <label>Martial Arts · Save DC
    <select ref={choice} name="dcAbility" defaultValue="strength">
      <option value="strength">Strength · DC {dc.strength}</option>
      <option value="dexterity">Dexterity · DC {dc.dexterity}</option>
    </select>
  </label>;
}

export function StrikeCost({choice, bonus}: {choice: Ref<HTMLSelectElement>; bonus?: boolean}) {
  return <label>Unarmed Strike timing
    <select ref={choice} defaultValue={bonus ? "bonus" : "attack"}>
      <option value="attack">Attack action</option>
      <option value="bonus">Bonus Action · Martial Arts</option>
    </select>
  </label>;
}

export const strikes = {grapple: "Grapple", prone: "Shove prone", push: "Push 5 ft"};
type Props = {
  quick?: keyof typeof strikes;
  bonusStrike?: boolean;
  mentions?: string[];
  done?: () => void;
  review?: boolean;
  roomId: string;
  playerKey: string;
  sheet: CharacterSheet;
  sheets: CharacterSheet[];
  turnId?: string;
  disabled: boolean;
  reload: () => Promise<void>;
};

export function UnarmedActions({ roomId, playerKey, sheet, sheets, turnId, disabled, reload, quick, bonusStrike, done, mentions = [], review }: Props) {
  const choice = useRef<HTMLSelectElement>(null);
  const timing = useRef<HTMLSelectElement>(null);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const publicSheet = (s: CharacterSheet) => s.kind === TokenKind.CHARACTER || s.tradeOpen != null;
  const candidates = sheets.filter(other => other.id !== sheet.id && publicSheet(other));
  const others = candidates.map(other => candidates.some(s => s.id !== other.id && s.name === other.name)
    ? {...other, name: other.name + " (" + other.id + ")"} : other);
  const [selected, setSelected] = useState(() => {
    const matches = others.filter(other => mentions.some(m => compact(m) === compact(other.name)));
    return matches.length === 1 ? matches[0].id : "";
  });
  if (!publicSheet(sheet)) return null;
  const target = others.find(other => other.id === selected);
  const {blocked, hint} = strikeSize(sheet, target);
  if (!quick && !others.length && !sheet.grapples?.length) return null;

  async function submit(action: Action, target: string) {
    setBusy(true);
    setFailed(false);
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/unarmed`,
        { playerKey, turnId, bonus: (action in strikes && timing.current?.value === "bonus") || undefined },
        { action, target, dcAbility: action in strikes ? choice.current?.value : undefined });
      done?.();
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
      await reload();
    }
  }

  return (
    <fieldset className="attack-list" disabled={busy || disabled}>
      <legend>Unarmed strike options</legend>
      <small>Confirm reach (normally 5 ft) and size with the DM. The target can be at most one size larger.
        Grappling requires a free hand. The DM handles movement after a push.</small>
      {quick && <Targets multi={false} creatures={others} ids={target ? [target.id] : []}
        mentions={mentions} pick={ids => setSelected(ids[0] ?? "")} />}
      {sheet.bonusStrike && <StrikeCost choice={timing} bonus={bonusStrike} />}
      <StrikeDC sheet={sheet} choice={choice} />
      {hint && <small>{hint}</small>}
      <div className="resolution-prompt-actions inspiration-actions">
        {!quick && <select aria-label="Unarmed strike target" value={target?.id ?? ""} onChange={e => setSelected(e.target.value)}>
          <option value="">Choose target</option>
          {others.map(other => <option key={other.id} value={other.id}>{other.name}</option>)}
        </select>}
        {(Object.keys(strikes) as (keyof typeof strikes)[]).filter(key => !quick || key === quick).map(key =>
          <button key={key} type="button" disabled={!target || blocked} onClick={() => submit(key, selected)}>
            {review ? "Send to DM · " : ""}{strikes[key]}
          </button>)}
      </div>
      {!quick && sheet.grapples?.map(({ sourceId, targetId, dc }) => {
        const holding = sourceId === sheet.id;
        const other = others.find(s => s.id === (holding ? targetId : sourceId));
        return (
          <div className="resolution-prompt-actions inspiration-actions" key={sourceId + "/" + targetId}>
            <span>{holding ? "Holding" : "Grappled by"} {other?.name ?? "another creature"} · Escape DC {dc}</span>
            {holding ? <button type="button" onClick={() => submit("release", targetId)}>Release</button> : <>
              <button type="button" onClick={() => submit("escapeAthletics", sourceId)}>Escape with Athletics</button>
              <button type="button" onClick={() => submit("escapeAcrobatics", sourceId)}>Escape with Acrobatics</button>
            </>}
          </div>
        );
      })}
      {!quick && !!sheet.grapples?.length && <small>Escape takes an action. Release is free. Release if separated beyond reach.
        Select holds in Track movement to drag or carry. Each costs 1 extra foot per foot unless Tiny,
        two or more sizes smaller, or your size or smaller with Fast Wrestler.</small>}
      {failed && <small role="alert">Couldn’t resolve this move. Check the turn, free hands and any existing manual grapple.</small>}
    </fieldset>
  );
}
