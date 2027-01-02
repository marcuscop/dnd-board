import { ObjectRuling, objectStrike } from "./Improvised";
import { AttackSight, sightRuling } from "./AttackSight";
import { StrikeDC, strikeSize } from "./UnarmedActions";
import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";

type Props = {
  path: string;
  playerKey: string;
  turnId?: string;
  facts: Record<string, string>;
  actors: CharacterSheet[];
  mover: CharacterSheet;
  participants: EncounterState["participantStates"];
  reload: () => Promise<void>;
  finish: () => void;
};

export function OpportunityAttack({ path, playerKey, turnId, facts, actors, mover, participants, reload, finish }: Props) {
  const [id, setId] = useState("");
  const [choice, setChoice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const actor = actors.find(s => s.id === id && !s.opportunityBlocked);
  const attacks = actor?.attacks.filter(a => a.opportunityEligible) ?? [];
  const weapon = attacks.find(a => "attack-" + a.id === choice);
  const reaction = (s: CharacterSheet) => participants.find(p => p.participantId === s.id)
    ?.resources.find(r => r.resource === "reaction")?.current;
  const controls = ["grapple", "prone", "push"];
  const size = strikeSize(actor, mover);
  const object = choice === "improvised";
  const control = controls.includes(choice) ? choice : undefined;
  const reach = (weapon?.reachFeet ?? 5) > 5;
  if (mover.kind !== TokenKind.CHARACTER && mover.tradeOpen == null) return <p>Resolve private creatures at the table.</p>;
  return (
    <form onSubmit={async event => {
      event.preventDefault();
      const data = new FormData(event.currentTarget);
      setBusy(true);
      setError("");
      try {
        await postJson(path + "/opportunity", { playerKey, turnId }, {
          attacker: id, attackId: weapon?.id, weaponOption: data.get("weaponOption"), control, departure: facts.departure,
          visible: facts.visible === "true", leaves: facts.leaves === "true",
          confirmed: data.has("confirmed"), withinFiveFeet: !reach || data.get("close") === "yes",
          sizeAllowed: data.has("size"), dcAbility: control ? data.get("dcAbility") : undefined,
          ...sightRuling(data), ...objectStrike(data)
        });
        finish();
      } catch (e) {
        let detail = "Could not resolve the attack. Check the current turn and Reaction.";
        if (e instanceof Error) {
          try {
            const body = JSON.parse(e.message);
            if (typeof body.detail === "string") detail = body.detail;
          } catch { /* Keep the fallback for a connection error. */ }
        }
        setError(detail);
      } finally {
        setBusy(false);
        await reload();
      }
    }}>
      <fieldset disabled={busy}>
        <legend>Opportunity Attack against {mover.name}</legend>
        <label>Reactor <select required value={id} onChange={e => { setId(e.target.value); setChoice(""); setError(""); }}>
          <option value="">Choose attacker</option>
          {actors.filter(s => s.id !== mover.id && reaction(s) !== undefined &&
            (s.kind === TokenKind.CHARACTER || s.tradeOpen != null)).map(s =>
            <option key={s.id} value={s.id} disabled={!reaction(s) || s.opportunityBlocked}>{s.name} · {s.opportunityBlocked ? "No Opportunity Attacks" : `Reaction ${reaction(s)}`}</option>)}
        </select></label>
        {actor && <label> Attack <select required value={choice} onChange={e => { setChoice(e.target.value); setError(""); }}>
          <option value="">Choose one</option>
          {attacks.map(a => <option key={a.id} value={"attack-" + a.id}>{a.name} · {a.reachFeet ?? 5} ft</option>)}
          {playerKey === "dm" && <option value="improvised">Improvised weapon</option>}
          <option value="grapple">Grapple · free hand · 5 ft</option>
          <option value="prone">Shove Prone · 5 ft</option>
          <option value="push">Shove away · 5 ft</option>
        </select></label>}
        {(weapon || control || object) && <div key={id + choice}>
          {weapon?.opportunityOptions?.length ? <label> Melee option <select name="weaponOption">
            {weapon.opportunityOptions.map(option => <option key={option.id} value={option.id}>{option.label}</option>)}
          </select></label> : null}
          {control && actor && <><small>{size.hint}</small><StrikeDC sheet={actor} /></>}
          {control && !size.blocked && <label><input name="size" type="checkbox" required /> Target is at most one size larger.</label>}
          {reach && <label> Within 5 feet? <select required name="close" defaultValue="">
            <option value="">Choose</option><option value="yes">Yes</option><option value="no">No</option>
          </select></label>}
          {object && <ObjectRuling opportunity underwater={!!actor?.underwater} />}
          {(weapon || object) && <AttackSight target={mover.name} dodge={!!mover.dodging} opportunity />}
          <p><label><input name="confirmed" type="checkbox" required /> {actor?.name} chooses to react and sees {mover.name} leaving this attack’s reach.
            Check cover, Charmed and any special restrictions.</label></p>
          <button type="submit" disabled={!actor || (!!control && size.blocked)}>Spend Reaction and attack</button>
        </div>}
        <button type="button" onClick={finish}>Pass without spending</button>
        {error && <p role="alert">{error}</p>}
      </fieldset>
    </form>
  );
}
