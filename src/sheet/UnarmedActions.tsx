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

export function flurryKey(sheet: CharacterSheet) {
  const f = sheet.flurry;
  return f && f.key + "/" + f.strike;
}

export function flurryLabel(f: NonNullable<CharacterSheet["flurry"]>) {
  return "Flurry of Blows · " + f.strike + "/" + f.total +
    (f.strike === 1 ? " · Bonus Action · 1 Focus (" + f.focus + " left)" : " · Paid");
}

export function strikeParams(timing: string) {
  return { bonus: timing === "bonus" || undefined,
    flurryStrike: timing === "bonus" || timing === "attack" ? undefined : timing };
}

export function StrikeCost({sheet, timing, change, bonus, flurry}: {
  sheet: CharacterSheet; timing: string; change: (value: string) => void; bonus?: boolean; flurry?: boolean;
}) {
  const f = flurry && sheet.flurry;
  return <label>Unarmed Strike timing
    <select value={timing} onChange={event => change(event.target.value)}>
      <option value="attack">Attack action</option>
      {bonus && <option value="bonus">Bonus Action · Martial Arts</option>}
      {f && <option value={flurryKey(sheet)} disabled={f.strike === 1 && !f.focus}>{flurryLabel(f)}</option>}
    </select>
  </label>;
}

export const strikes = {grapple: "Grapple", prone: "Shove prone", push: "Push 5 ft"};
type Props = {
  quick?: keyof typeof strikes;
  bonusStrike?: boolean;
  flurryStrike?: string;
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

export function UnarmedActions({ roomId, playerKey, sheet, sheets, turnId, disabled, reload, quick, bonusStrike, flurryStrike, done, mentions = [], review }: Props) {
  const choice = useRef<HTMLSelectElement>(null);
  const [timing, change] = useState(flurryStrike ?? (bonusStrike ? "bonus" : "attack"));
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
  const current = flurryKey(sheet);
  const paid = sheet.flurry && sheet.flurry.strike > 1;
  const selectedStrike = strikeParams(timing).flurryStrike;
  const unavailable = !!selectedStrike && (selectedStrike !== current || (!paid && !sheet.flurry?.focus));
  if (!quick && !others.length && !sheet.grapples?.length && !paid) return null;

  async function submit(action: Action | "end", target: string) {
    setBusy(true);
    setFailed(false);
    try {
      const base = `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}`;
      if (action === "end") await postJson(base + "/flurry/end", { playerKey, turnId, flurryStrike: current });
      else await postJson(base + "/unarmed",
        { playerKey, turnId, ...(action in strikes ? strikeParams(timing) : {}) },
        { action, target, dcAbility: action in strikes ? choice.current?.value : undefined });
      change("attack");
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
      {(sheet.bonusStrike || sheet.flurry) && <StrikeCost sheet={sheet} timing={timing} change={change}
        bonus={sheet.bonusStrike} flurry={!!sheet.flurry} />}
      {paid && !quick && <button type="button" onClick={() => submit("end", "")}>
        End Flurry early · forfeit remaining strikes
      </button>}
      <StrikeDC sheet={sheet} choice={choice} />
      {hint && <small>{hint}</small>}
      {unavailable && <small role="alert">Check Focus and the current Flurry strike.</small>}
      <div className="resolution-prompt-actions inspiration-actions">
        {!quick && <select aria-label="Unarmed strike target" value={target?.id ?? ""} onChange={e => setSelected(e.target.value)}>
          <option value="">Choose target</option>
          {others.map(other => <option key={other.id} value={other.id}>{other.name}</option>)}
        </select>}
        {(Object.keys(strikes) as (keyof typeof strikes)[]).filter(key => !quick || key === quick).map(key =>
          <button key={key} type="button" disabled={!target || blocked || unavailable} onClick={() => submit(key, selected)}>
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
