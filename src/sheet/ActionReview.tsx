import { ObjectRuling } from "./Improvised";
import { InfluenceReview, influenceRuling } from "./Influence";
import { AttackSight, CoverChoice, CoverGuide, sightRuling } from "./AttackSight";
import { MeleeReach, WeaponRange, rangeError } from "./WeaponRange";
import { useState } from "react";
import { postJson } from "../api/client";
import type { ActionPolicy, CharacterSheet, Proposal } from "../types";
import "./ActionReview.css";

type Props = {
  settings?: boolean;
  roomId: string;
  playerKey: string;
  isDm: boolean;
  sheets: CharacterSheet[];
  lastReview: string | null;
  policy: ActionPolicy;
  proposals: Proposal[];
  reload: () => Promise<void>;
};

const labels = {
  automatic: "Automatic",
  adjudication: "Review targeted actions",
  approval: "Review all supported actions"
};

export function ActionReview({ settings, roomId, playerKey, isDm, sheets, lastReview, policy, proposals, reload }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function send(path: string, body?: unknown, policy?: string) {
    setBusy(true);
    setError("");
    try {
      await postJson("/api/rooms/" + roomId + "/" + path, { playerKey, policy }, body);
      await reload();
    } catch (e) {
      const message = e instanceof Error ? e.message : "Could not update actions";
      try { setError(String(JSON.parse(message).detail)); } catch { setError(message); }
    } finally {
      setBusy(false);
    }
  }
  if (!settings && !lastReview && (isDm || policy === "automatic") && !proposals.length && !error) return null;
  return <section className="action-review" aria-label="Action review">
    {settings && isDm ? <>
      <label>Player action review <select disabled={busy} value={policy}
        onChange={e => send("action-policy", undefined, e.target.value)}>
        {Object.entries(labels).map(([value, name]) => <option key={value} value={value}>{name}</option>)}
      </select></label>
      <p>Applies to new player declarations, including sheet attacks and spells. All supported actions also includes checks and saves.
        Prompted responses, free dice and DM actions stay direct. Declared group Reactions use targeted review. Influence and improvised weapons always need a ruling. Distance and sight may also require review.</p>
    </> : !isDm && <small>DM settings · {labels[policy]}</small>}
    {lastReview && <div role="status">Last review · {lastReview}</div>}
    {proposals.map(p => <Review key={p.id} proposal={p} sheets={sheets} dm={isDm} busy={busy}
      decide={(decision, body) => send("proposals/" + p.id + "/" + decision, body)} />)}
    {error && <p role="alert">{error}</p>}
  </section>;
}

function Review({ proposal: p, sheets, dm, busy, decide }: {
  proposal: Proposal; sheets: CharacterSheet[]; dm: boolean; busy: boolean;
  decide: (decision: string, body?: unknown) => void;
}) {
  const [targets, select] = useState(p.targets);
  const [close, setClose] = useState("");
  const [sightReady, ready] = useState(false);
  const find = (id: string) => sheets.find(s => s.id === id);
  const target = find(targets[0]);
  const [feet, setFeet] = useState(String(p.distanceFeet ?? ""));
  const distance = !p.improvised && !p.ranges && !feet && p.attack && target?.attackNeedsDistance;
  const sight = p.attack && target;
  const multi = p.mode === "area" || p.mode === "group";
  const editable = p.mode === "single" || multi;
  return <article aria-label="Pending action">
    <strong>{find(p.actor)?.name} · {p.label}</strong>
    {p.ranges && <p>{p.underwater ? "Underwater" : "Weapon range"} · proposed distance {p.distanceFeet} ft</p>}
    {p.intent && <p>{p.intent}</p>}
    {editable && <p>Proposed targets · {p.targets.map(id => find(id)?.name ?? id).join(", ") || "Choose later by dragging"}</p>}
    {dm ? <form onChange={e => ready(e.currentTarget.checkValidity())} onSubmit={e => {
      e.preventDefault();
      const data = new FormData(e.currentTarget);
      const cover = Object.fromEntries(targets.flatMap(id => {
        const degree = data.get(sight ? "cover" : "cover-" + id);
        return degree ? [[id, degree]] : [];
      }));
      decide("approve", {targets, ...influenceRuling(data), distanceFeet: p.improvised ? Number(data.get("objectFeet")) : p.ranges || feet ? Number(feet) : undefined,
        improvised: data.get("objectRuling") ?? undefined,
        withinFiveFeet: distance ? close === "Yes" : undefined, ...sightRuling(data), cover});
    }}><fieldset disabled={busy}>
      <legend>DM review</legend>
      {p.influence && <InfluenceReview details={p.influence} actor={find(p.actor)} />}
      {editable && <small>Check range, clear path, required sight and cover at the table.
        {p.mode === "area" && " For an unseen point behind a barrier, use the near side as origin. Include allies. Exclude locations if Total Cover blocks every straight line from the origin."}</small>}
      {p.maximum && <small>Recipients · {targets.length}/{p.maximum}. Approve only after confirming the trigger and selected recipients.</small>}
      {editable && <div>{sheets.filter(s => p.eligible.includes(s.id) && (!p.improvised || s.id !== p.actor)).map(s => <button type="button" key={s.id} aria-pressed={targets.includes(s.id)}
        disabled={!!p.maximum && targets.length >= p.maximum && !targets.includes(s.id)}
        onClick={() => {
          select(targets.includes(s.id) ? targets.filter(t => t !== s.id) : multi ? [...targets, s.id] : [s.id]);
          setClose(""); ready(false); setFeet("");
        }}>{s.name}</button>)}</div>}
      {editable && !sight && targets.length > 0 && <>
        <CoverGuide />
        {targets.map(id => <CoverChoice key={id} name={"cover-" + id} target={find(id)?.name ?? id} />)}
      </>}
      {p.improvised && target && <ObjectRuling key={"object-" + target.id} proposed={p.improvised.mode} underwater={!!p.underwater} />}
      {p.reachFeet && target && <MeleeReach limit={p.reachFeet} value={feet} change={value => { setFeet(value); setClose(""); }} />}
      {p.ranges && <WeaponRange underwater={!!p.underwater} bounds={p.ranges} value={feet} change={setFeet} />}
      {distance && <small>Measure from the attacker, including the caster of a remote spell.
        Prone grants Advantage within 5 feet and Disadvantage farther away.</small>}
      {distance && <label>Within five feet? <select value={close} onChange={e => setClose(e.target.value)}>
        <option value="">Choose</option><option>Yes</option><option disabled={p.reachFeet === 5}>No</option>
      </select></label>}
      {sight && <AttackSight key={target.id} enemies={sheets.filter(s => s.id !== p.actor)} dodge={!!target.dodging} required={p.reviewSight} />}
      <button type="submit" disabled={!!((p.ranges && rangeError(p.ranges, feet)) || (p.targets.length && !targets.length)
        || (p.reachFeet && ((p.distanceFeet != null && !feet) || (feet && rangeError([p.reachFeet, p.reachFeet], feet))))
        || (p.improvised && !sightReady) || (distance && !close) || (sight && (target.dodging || p.reviewSight) && !sightReady))}>Approve</button>
      <button type="button" onClick={() => decide("decline")}>Decline</button>
    </fieldset></form> : <div>Awaiting DM review <button disabled={busy} onClick={() => decide("withdraw")}>Withdraw</button></div>}
  </article>;
}
