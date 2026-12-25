import { useCardTargets, useCardAssignments } from "./Targets";
import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

type Context = MarkContext & { sheet: CharacterSheet; done?: () => void };

function useCasting({ roomId, playerKey, sheet, turnId, reload, done }: Context) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(action: "hold" | "release", body: object) {
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/${action}`,
        { playerKey, turnId }, body);
      done?.();
      return true;
    } catch {
      setError("Check the turn, actions, casting cost, targets and current Concentration.");
      return false;
    } finally {
      setBusy(false);
      await reload();
    }
  }
  return { busy, submit, error: error && <small role="alert">{error}</small> };
}

export function HoldSpell(props: Context & {
  name: string; castKey: string; slot?: number; canCast: boolean; protection: boolean;
}) {
  const { name, castKey, slot, protection } = props;
  const { busy, submit, error } = useCasting(props);
  return <details open={props.done ? true : undefined}>
    <summary>Ready {name}</summary>
    <p>Spend your action and the selected casting cost now. Holding replaces Concentration.
      Choose targets on release. Losing Concentration or reaching your next turn loses the spell and its cost.</p>
    <form onSubmit={async event => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = new FormData(form);
      if (await submit("hold", { castKey, slot, protection, trigger: data.get("trigger"), confirmed: data.has("confirmed") })) {
        form.reset();
      }
    }}>
      <fieldset disabled={!props.canCast || props.disabled || busy}>
        <label>Spell trigger <input required name="trigger" maxLength={160} /></label>
        <label><input required type="checkbox" name="confirmed" /> I can perceive this trigger, speak and gesture with a free hand.</label>
        <button>Cast and hold {name}</button>
      </fieldset>
      {error}
    </form>
  </details>;
}

export function ReleaseSpell(props: Context & { canReact: boolean }) {
  const { sheet, sheets, canReact } = props;
  const { busy, submit, error } = useCasting(props);
  const [ignored, ignore] = useState(false);
  const [invalid, setInvalid] = useState(0);
  const [confirmed, confirm] = useState(false);
  const held = sheet.heldSpell;
  const [selected, select] = useState<string[]>([]);
  const creatures = sheets.filter(s => s.kind === TokenKind.CHARACTER || s.tradeOpen != null);
  const touch = held && !held.rangeFeet && !held.melee;
  const count = selected.length + invalid;
  function toggle(id: string) {
    if (!touch) return;
    const next = selected.includes(id) ? selected.filter(s => s !== id) : [...(held.limit === 1 ? [] : selected), id];
    select(next);
    confirm(false);
    ignore(false);
  }
  useCardTargets(canReact && !busy && !props.disabled ? creatures : [], selected, toggle, !!touch);
  if (!held) return null;
  const stale = selected.some(id => !creatures.some(c => c.id === id));
  const { id, trigger, limit, level, protection } = held;
  const name = sheet.activeConcentration?.spellName;
  if (held.rangeFeet || held.melee) return <ProjectileRelease key={id} {...props} held={held} />;
  return <fieldset disabled={busy || props.disabled}>
    <legend>Holding {name} · {level ? "Level " + level : "Cantrip"}</legend>
    <p>React immediately after “{trigger}” finishes, before your next turn. Choose up to {limit} targets.</p>
    <form onSubmit={event => {
      event.preventDefault();
      const data = new FormData(event.currentTarget);
      void submit("release", { id, confirmed: data.has("confirmed"), targets: data.getAll("targets"),
        invalid: Number(data.get("invalid")) });
    }} onReset={() => { select([]); setInvalid(0); confirm(false); ignore(true); }}>
      <fieldset disabled={!canReact}>
        {creatures.map(s =>
          <label key={s.id}><input name="targets" type="checkbox" value={s.id} checked={selected.includes(s.id)} onChange={() => toggle(s.id)} /> {s.name}</label>)}
        <label>Invalid targets ruled by the DM <input name="invalid" type="number" min={0} max={limit} defaultValue={0}
          onChange={e => { setInvalid(Number(e.target.value)); confirm(false); ignore(false); }} /></label>
        <label><input required name="confirmed" type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} /> The trigger just finished.
          Each target is {protection ? "willing and " : ""}within touch with a clear path.</label>
        <small>{count} of {limit} selected, including invalid targets.</small>
        {stale && <small role="alert">A target left. Reset the trigger and choose again.</small>}
        <button disabled={stale || !confirmed || count < 1 || count > limit}>Release {name} · Reaction</button>
        <button type="reset">Ignore this trigger</button>
      </fieldset>
      {ignored && <p role="status">Still holding for a new occurrence.</p>}
    </form>
    <button onClick={() => submit("release", { id, abandon: true })}>Stop holding without a refund</button>
    {error}
  </fieldset>;
}

function ProjectileRelease(props: Context & { held: NonNullable<CharacterSheet["heldSpell"]>; canReact: boolean }) {
  const { held, sheets, sheet, canReact } = props;
  const { submit, error, busy } = useCasting(props);
  const [choices, setChoices] = useState<string[]>(() => Array(held.limit).fill(""));
  const [confirmed, confirm] = useState(false);
  const [ignored, ignore] = useState(false);
  const creatures = sheets.filter(s => s.kind === TokenKind.CHARACTER || s.tradeOpen != null);
  const target = !held.darts && creatures.find(s => s.id === choices[0]);
  const needsDM = target && (target.dodging || target.attackNeedsDistance) && props.playerKey !== "dm";
  const assign = (ids: string[]) => { setChoices(ids); confirm(false); ignore(false); };
  useCardAssignments(creatures, choices, assign, busy || props.disabled || !canReact);
  return <fieldset disabled={busy || props.disabled}>
    <legend>Holding {sheet.activeConcentration?.spellName} · {held.level ? "Level " + held.level : "Cantrip"}</legend>
    <p>React immediately after “{held.trigger}” finishes, before your next turn.</p>
    <p>{held.darts ? "Assign every dart before rolling. Darts strike simultaneously. Check Shield and special defenses at the table."
      : held.melee ? "Melee spell attack · confirm reach and visibility with the DM."
      : "Check cover, visibility and nearby enemies with the DM. Resolve object attacks and ignition at the table."}</p>
    <form onSubmit={event => {
      event.preventDefault();
      const data = new FormData(event.currentTarget);
      const ruling = (name: string) => data.has(name) ? data.get(name) === "yes" : undefined;
      void submit("release", { id: held.id, confirmed, invalid: choices.filter(c => c === "@invalid").length,
        targets: choices.filter(c => c !== "@invalid"), withinFiveFeet: ruling("close"), defenderSeesAttacker: ruling("sight") });
    }}>
      <fieldset disabled={!canReact}>
        {choices.map((id, i) => <label key={i}>{held.darts ? "Dart " + (i + 1) : "Attack target"}
          <select required value={id} onChange={e => assign(choices.map((v, j) => i === j ? e.target.value : v))}>
            <option disabled value="">Choose a creature</option>
            <option value="@invalid">Invalid target · no effect (DM ruling)</option>
            {creatures.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </label>)}
        {held.darts && <button type="button" disabled={!choices[0]}
          onClick={() => assign(choices.map(() => choices[0]))}>All darts to first target</button>}
        {needsDM ? <p>Ask the DM to release this attack and rule on distance or sight.</p> : <>
          {target && target.attackNeedsDistance && <label>Within 5 feet?
            <select key={target.id + "-close"} name="close" required defaultValue="" onChange={() => confirm(false)}>
              <option value="" disabled>Choose</option><option value="yes">Yes</option><option value="no">No</option>
            </select></label>}
          {target && target.dodging && <label>Can the defender see the attacker?
            <select key={target.id + "-sight"} name="sight" required defaultValue="" onChange={() => confirm(false)}>
              <option value="" disabled>Choose</option><option value="yes">Yes</option><option value="no">No</option>
            </select></label>}
          <label><input type="checkbox" required checked={confirmed} onChange={e => confirm(e.target.checked)} />
            The trigger just finished. Each eligible target is {held.darts && "visible and "}within {held.melee ? "reach" : `${held.rangeFeet} feet`} with a clear path.</label>
          <button disabled={!confirmed || !choices.every(Boolean)}>Release {sheet.activeConcentration?.spellName} · Reaction</button>
        </>}
        <button type="reset" onClick={() => { assign(choices.map(() => "")); ignore(true); }}>Ignore this trigger</button>
        {ignored && <p role="status">Still holding for a new occurrence.</p>}
      </fieldset>
    </form>
    <button onClick={() => submit("release", { id: held.id, abandon: true })}>Stop holding without a refund</button>
    {error}
  </fieldset>;
}
