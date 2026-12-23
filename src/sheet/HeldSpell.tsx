import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

type Context = MarkContext & { sheet: CharacterSheet };

function useCasting({ roomId, playerKey, sheet, turnId, reload }: Context) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(action: "hold" | "release", body: object) {
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/${action}`,
        { playerKey, turnId }, body);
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
  return <details>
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
  const [count, setCount] = useState(0);
  const [confirmed, confirm] = useState(false);
  const held = sheet.heldSpell;
  if (!held) return null;
  const { id, trigger, limit, level, protection } = held;
  const name = sheet.activeConcentration?.spellName;
  return <fieldset disabled={busy || props.disabled}>
    <legend>Holding {name} · Level {level}</legend>
    <p>React immediately after “{trigger}” finishes, before your next turn. Choose up to {limit} targets.</p>
    <form onSubmit={event => {
      event.preventDefault();
      const data = new FormData(event.currentTarget);
      void submit("release", { id, confirmed: data.has("confirmed"), targets: data.getAll("targets"),
        invalid: Number(data.get("invalid")) });
    }} onReset={() => { setCount(0); confirm(false); ignore(true); }}
      onChange={event => {
        ignore(false);
        const data = new FormData(event.currentTarget);
        setCount(data.getAll("targets").length + Number(data.get("invalid")));
        if (event.target.name !== "confirmed") confirm(false);
      }}>
      <fieldset disabled={!canReact}>
        {sheets.filter(s => s.kind === TokenKind.CHARACTER || s.tradeOpen != null).map(s =>
          <label key={s.id}><input name="targets" type="checkbox" value={s.id} /> {s.name}</label>)}
        <label>Invalid targets ruled by the DM <input name="invalid" type="number" min={0} max={limit} defaultValue={0} /></label>
        <label><input required name="confirmed" type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} /> The trigger just finished.
          Each target is {protection ? "willing and " : ""}within touch with a clear path.</label>
        <small>{count} of {limit} selected, including invalid targets.</small>
        <button disabled={!confirmed || count < 1 || count > limit}>Release {name} · Reaction</button>
        <button type="reset">Ignore this trigger</button>
      </fieldset>
      {ignored && <p role="status">Still holding for a new occurrence.</p>}
    </form>
    <button onClick={() => submit("release", { id, abandon: true })}>Stop holding without a refund</button>
    {error}
  </fieldset>;
}
