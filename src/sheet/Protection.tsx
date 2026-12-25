import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet } from "../types";
import type { MarkContext } from "./MarkControl";

type Context = MarkContext & { sheet: CharacterSheet };

function useProtection({ roomId, sheet, playerKey, turnId, reload }: Context) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(action: string, params: Record<string, string | number | boolean | undefined>, targets?: string[]) {
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/protection/${action}`,
        { playerKey, turnId, ...params }, targets);
      return true;
    } catch {
      setError("Could not save this action. Check the turn, targets and available resources, then retry.");
      return false;
    } finally {
      setBusy(false);
      await reload();
    }
  }
  return { busy, submit, error: error && <small role="alert">{error}</small> };
}

export function ProtectionCast(props: Context & {
  name: string; limit: number; castKey: () => string; slot?: number; canCast: boolean;
}) {
  const { name, limit, sheets, canCast, slot, castKey } = props;
  const [targets, select] = useState<string[]>([]);
  const [invalid, setInvalid] = useState(0);
  const [confirmed, confirm] = useState(false);
  const { busy, submit, error } = useProtection(props);
  const count = targets.length + invalid;
  const creatures = sheets.filter(s => s.kind === TokenKind.CHARACTER || s.tradeOpen != null);
  return (
    <fieldset className="attack-list" disabled={busy || props.disabled}>
      <legend>Choose up to {limit} willing {limit === 1 ? "creature" : "creatures"}</legend>
      {creatures.map(s => <label key={s.id}>
        <input type="checkbox" checked={targets.includes(s.id)} disabled={count >= limit && !targets.includes(s.id)}
          onChange={e => {
            select(e.target.checked ? [...targets, s.id] : targets.filter(id => id !== s.id));
            confirm(false);
          }} />{s.name}
      </label>)}
      <details open={invalid > 0 || undefined}>
        <summary>Invalid targets ruled by the DM</summary>
        <label>Additional failed targets (still spend the cast)
          <input type="number" min={0} max={limit - targets.length} value={invalid}
            onChange={e => { setInvalid(Number(e.target.value)); confirm(false); }} />
        </label>
      </details>
      <label><input type="checkbox" checked={confirmed} onChange={e => confirm(e.target.checked)} />
        I can speak at normal volume and can gesture with a hand. Each selected creature is willing and within touch with a clear path.
      </label>
      <small>Casting ends current concentration. Temporary HP begins on each recipient’s next turn.</small>
      <button disabled={!canCast || !confirmed || count < 1 || count > limit || invalid < 0 || !Number.isInteger(invalid)}
        onClick={async () => {
          if (await submit("cast", { castKey: castKey(), spellSlotLevel: slot, confirmed, invalidCount: invalid }, targets)) {
            select([]); confirm(false); setInvalid(0);
          }
        }}>Cast {name}</button>
      {error}
    </fieldset>
  );
}

export function ProtectionStatus(props: Context) {
  const { sheet, sheets } = props;
  const active = sheet.activeConcentration;
  const grant = active?.protection;
  const { busy, submit, error } = useProtection(props);
  return <>
    {sheet.protections?.map(label => <p key={label}>{label}</p>)}
    {grant && <fieldset disabled={busy || props.disabled}>
      <legend>{active.spellName} · Level {grant.level}</legend>
      <p>{grant.targets.map(id => sheets.find(s => s.id === id)?.name ?? "Unknown creature").join(", ")}</p>
      <p>Expires at the start of caster turn {grant.remaining} from now. Track elapsed time outside initiative (1 minute).</p>
      <button onClick={() => submit("end", { startedAt: grant.startedAt })}>End {active.spellName}</button>
      {error}
    </fieldset>}
  </>;
}

export function TemporaryChoice(props: Context) {
  const { busy, submit, error } = useProtection(props);
  const { sheet } = props;
  return <fieldset disabled={busy || props.disabled}>
    <legend>{sheet.name} · Choose temporary HP</legend>
    <button onClick={() => submit("choose", { replace: false })}>Keep {sheet.hp.temporary} temporary HP</button>
    <button onClick={() => submit("choose", { replace: true })}>Replace with {sheet.temporaryOffer} temporary HP</button>
    {error}
  </fieldset>;
}
