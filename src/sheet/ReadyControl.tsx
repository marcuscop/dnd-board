import { ObjectRuling, objectStrike } from "./Improvised";
import { AttackSight, sightRuling } from "./AttackSight";
import { StrikeDC, strikeSize } from "./UnarmedActions";
import { WeaponRange } from "./WeaponRange";
import { useCardTargets } from "./Targets";
import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";

const responses = { attack: "Attack", move: "Move up to Speed", dodge: "Dodge", dash: "Dash", disengage: "Disengage" };

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter: EncounterState;
  review: boolean;
  pendingProposal?: boolean;
  quick?: "declare" | "respond";
  done?: () => void;
};

export function canTakeAction(encounter: EncounterState, id: string) {
  const actor = encounter.participantStates.find(p => p.participantId === id);
  return encounter.currentParticipantId === id && encounter.status === "active" &&
    !!actor && (actor.resources.some(r => r.resource === "action" && r.current > 0) ||
      actor.allowances.some(g => g.resource === "action" && g.amount > 0 &&
        (!g.allowedCategories.length || g.allowedCategories.includes("other"))));
}

export function ReadyControl(props: Props) {
  const { roomId, playerKey, turnId, sheet, disabled, reload, quick, encounter, pendingProposal, review } = props;
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [trigger, selectTrigger] = useState("");
  const plans = sheet.readied.filter(plan => !quick || plan.response === "attack");
  const chooseTrigger = quick === "respond" && plans.length > 1;
  const selected = plans.some(p => p.id === trigger) ? trigger : "";
  const canDeclare = !pendingProposal && canTakeAction(encounter, sheet.id);
  const participant = encounter.participantStates.find(p => p.participantId === sheet.id);
  const canReact = encounter.status === "active" && participant?.resources.some(r => r.resource === "reaction" && r.current > 0);

  async function submit(data: object, form: HTMLFormElement) {
    setBusy(true);
    try {
      const result = await postJson<{ outcome?: string; proposal?: object }>(
        `/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/ready`,
        { playerKey, turnId }, data);
      form.reset();
      setMessage(result.proposal ? "Sent to the DM for review." : result.outcome ?? "Resolving the attack.");
      props.done?.();
    } catch (error) {
      let message = "Could not apply Ready. Check the turn, conditions and resources.";
      if (error instanceof Error) {
        try {
          const { detail } = JSON.parse(error.message);
          if (typeof detail === "string") message = detail;
        } catch { /* Keep the fallback for a connection error. */ }
      }
      setMessage(message);
    } finally {
      await reload();
      setBusy(false);
    }
  }
  const declaration = <>
    <p>Spend one action now. React immediately after the trigger finishes, before your next turn starts.
      For Attack, choose your weapon or Unarmed Strike and target when you react. Search “Use readied Attack” in Quick action.</p>
    <form onSubmit={event => {
      event.preventDefault();
      const form = event.currentTarget;
      const data = new FormData(form);
      void submit({ trigger: data.get("trigger"), response: quick ? "attack" : data.get("response"), perceivable: data.has("perceivable") }, form);
    }}>
      <fieldset className="roll-action-buttons" disabled={disabled || busy || !canDeclare}>
        <label>Trigger <input data-initial name="trigger" required maxLength={160} placeholder="The gate opens" /></label>
        {!quick && <label>Response <select name="response" required defaultValue="">
          <option value="" disabled>Choose</option>
          {Object.entries(responses).map(([key, text]) => <option key={key} value={key}>{text}</option>)}
        </select></label>}
        <label><input type="checkbox" name="perceivable" required /> I can perceive this trigger.</label>
        <button>{review ? "Send to DM" : "Spend action to Ready"}</button>
      </fieldset>
      {quick && !canDeclare && <small>Requires an available action on your turn.</small>}
    </form>
  </>;
  return (
    <section aria-label="Ready action">
      {quick ? <h3>{quick === "declare" ? "Ready Attack" : "Use readied Attack"}</h3> :
        <details>
          <summary>Ready an action or movement</summary>
          {declaration}
          <small>Ready supported spells in the Spells section. Resolve other responses at the table.</small>
        </details>}
      {quick === "declare" && declaration}
      {quick === "respond" && !canReact && <small>No Reaction available.</small>}
      {chooseTrigger && <label>Readied trigger
        <select value={selected} onChange={e => selectTrigger(e.target.value)} disabled={busy}>
          <option value="">Choose a trigger before targeting</option>
          {plans.map((p, i) => <option value={p.id} key={p.id}>{i + 1} · {p.trigger}</option>)}
        </select>
      </label>}
      {quick !== "declare" && plans.filter(plan => !chooseTrigger || plan.id === selected).map(plan => {
        const ignore = () => setMessage("Ignored this occurrence. You can react to a new occurrence before your next turn.");
        const blocked = disabled || busy || !canReact;
        if (plan.response === "attack") return <AttackResponse key={plan.id} {...props} plan={plan}
          disabled={blocked} submit={submit} ignore={ignore} />;
        const mountedMove = plan.response === "move" && !!participant?.mountId;
        const crawl = plan.response === "move" && sheet.conditions.includes("prone") && !sheet.suppressedConditions.includes("prone");
        return <form key={plan.id} onSubmit={event => {
          event.preventDefault();
          const form = event.currentTarget;
          const data = new FormData(form);
          void submit({ id: plan.id, finished: data.has("finished"), mode: data.get("mode") }, form);
        }} onReset={ignore}>
          <fieldset className="roll-action-buttons" disabled={blocked}>
            <legend>{crawl ? "Crawl" : responses[plan.response]} when {plan.trigger} · expires at your next turn</legend>
            {crawl && <small>Up to {Math.floor(sheet.speed / 2)} ft on ordinary ground or {Math.floor(sheet.speed / 3)} ft in Difficult Terrain.
              Apply any dragging cost separately.</small>}
            {!crawl && (plan.response === "move" || plan.response === "dash") &&
              <label>Response speed <select name="mode">
                <option value="speed">Speed · {sheet.speed} ft</option>
                {sheet.specialSpeeds.map(rate => <option key={rate.mode} value={rate.mode}>{rate.mode} · {rate.feet} ft</option>)}
              </select></label>}
            {plan.response === "move" && <small>Check Opportunity Attacks before leaving reach. Track distance and terrain at the table.</small>}
            <label><input type="checkbox" required name="finished" /> This trigger just finished.</label>
            {mountedMove && <small>Dismount before using a readied Move.</small>}
            <button disabled={mountedMove || (crawl && sheet.speed <= 0)}>Spend Reaction</button>
            <button type="reset">Ignore this occurrence</button>
          </fieldset>
        </form>;
      })}
      {message && <p role="status">{message}</p>}
    </section>
  );
}

function AttackResponse({ sheet, sheets, playerKey, encounter, disabled, plan, submit, ignore }: Props & {
  plan: CharacterSheet["readied"][number];
  submit: (data: object, form: HTMLFormElement) => Promise<void>;
  ignore: () => void;
}) {
  const [targetId, setTarget] = useState("");
  const [choice, setChoice] = useState("");
  const [option, setOption] = useState("");
  const targets = sheets.filter(s => s.id !== sheet.id && (s.kind === TokenKind.CHARACTER || s.tradeOpen != null)
    && encounter.participantStates.some(p => p.participantId === s.id));
  useCardTargets(disabled ? [] : targets, [targetId], id => {
    setTarget(id === targetId ? "" : id);
    setOption(""); setFeet("");
  });
  const target = targets.find(s => s.id === targetId);
  const attacks = sheet.attacks.filter(a => a.readyEligible);
  const weapon = attacks.find(a => "attack-" + a.id === choice);
  const [feet, setFeet] = useState("");
  const bounds = weapon?.weaponRanges?.[option || weapon?.readyOptions?.[0]?.id || ""];
  const size = strikeSize(sheet, target);
  const object = choice === "improvised";
  const control = ["grapple", "prone", "push"].includes(choice) ? choice : undefined;
  const needsDm = playerKey !== "dm" && weapon && (target?.dodging || target?.attackNeedsDistance);
  const checkDistance = weapon && (weapon.attackRange === "ranged" || weapon.attackType === "thrownWeapon" ||
    weapon.properties?.includes("reach") || weapon.properties?.includes("thrown") || target?.attackNeedsDistance);

  return <form onReset={() => { setTarget(""); setChoice(""); setOption(""); setFeet(""); ignore(); }} onSubmit={event => {
    event.preventDefault();
    if (!target || (!weapon && !control && !object) || needsDm) return;
    const form = event.currentTarget;
    const data = new FormData(form);
    void submit({ id: plan.id, finished: data.has("finished"), attack: {
      target: target.id, attackId: weapon?.id, control, weaponOption: data.get("weaponOption"),
      confirmed: data.has("confirmed"), distanceFeet: bounds ? Number(feet) : undefined,
      withinFiveFeet: bounds ? Number(feet) <= 5 : !checkDistance || data.get("close") === "yes",
      ...sightRuling(data), ...objectStrike(data),
      sizeAllowed: data.has("size"), dcAbility: control ? data.get("dcAbility") : undefined,
    } }, form);
  }}>
    <fieldset disabled={disabled} className="roll-action-buttons">
      <legend>Attack when {plan.trigger} · expires at your next turn</legend>
      <label>Target <select data-initial required value={target?.id ?? ""} onChange={e => { setTarget(e.target.value); setOption(""); setFeet(""); }}>
        <option value="">Choose a creature</option>
        {targets.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select></label>
      <label>Attack <select required value={weapon || control || object ? choice : ""} onChange={e => { setChoice(e.target.value); setOption(""); setFeet(""); }}>
        <option value="">Choose an attack</option>
        {attacks.map(a => <option key={a.id} value={"attack-" + a.id}>{a.name} · {a.attackRangeLabel}</option>)}
        {playerKey === "dm" && <option value="improvised">Improvised weapon</option>}
          <option value="grapple">Grapple · free hand · 5 ft</option>
        <option value="prone">Shove prone · 5 ft</option>
        <option value="push">Shove away · 5 ft</option>
      </select></label>
      {needsDm ? <p>Ask the DM to resolve this attack from your sheet and confirm distance or sight.</p>
        : target && (weapon || control || object) && <div key={[target.id, choice, target.dodging, target.attackNeedsDistance].join("/")}>
          {weapon?.readyOptions?.length ? <label>Weapon option <select name="weaponOption" onChange={e => { setOption(e.target.value); setFeet(""); }}>
            {weapon.readyOptions.map(o => <option key={o.id} value={o.id}>{o.label}</option>)}
          </select></label> : null}
          <div key={option} className="roll-action-buttons">
            {control && sheet && <><small>{size.hint}</small><StrikeDC sheet={sheet} /></>}
            {control && !size.blocked && <label><input type="checkbox" name="size" required /> Target is at most one size larger.</label>}
            {weapon?.ammunition && <small>{weapon.ammunition}</small>}
            {bounds && <WeaponRange underwater={sheet.underwater} bounds={bounds} value={feet} change={setFeet} />}
            {!bounds && weapon?.reachFeet && <small>Reach {weapon.reachFeet} ft</small>}
            {!bounds && checkDistance && <label>Within 5 feet? <select required name="close" defaultValue="">
              <option value="">Choose</option><option value="yes">Yes</option><option value="no" disabled={weapon?.reachFeet === 5}>No</option>
            </select></label>}
            {object && <ObjectRuling underwater={sheet.underwater} />}
            {(weapon || object) && playerKey === "dm" && <AttackSight target={target.name} dodge={!!target.dodging}
              enemies={object || weapon?.attackRange === "ranged" || weapon?.attackType === "thrownWeapon" || weapon?.properties?.includes("thrown")
                ? sheets.filter(s => s.id !== sheet.id) : undefined} />}
            <small>Check cover, charm, ammunition and equipment. Ask the DM to apply modifiers for sight, long range or nearby enemies.
              {encounter.currentParticipantId === sheet.id ? " Use regular attacks for any Extra Attack on your turn." : " One attack off turn."}</small>
            <label><input type="checkbox" required name="confirmed" /> Target is eligible and within reach or range.</label>
            <label><input type="checkbox" required name="finished" /> This trigger just finished.</label>
            <button className="quick-submit" disabled={!!control && size.blocked}>Spend Reaction and attack</button>
          </div>
        </div>}
      <button type="reset">Ignore this occurrence</button>
    </fieldset>
  </form>;
}
