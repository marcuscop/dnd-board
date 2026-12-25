import { useState } from "react";
import { postJson } from "../api/client";
import { TokenKind, type CharacterSheet, type EncounterState } from "../types";
import type { MarkContext } from "./MarkControl";
import { useCardTargets } from "./Targets";

type Props = MarkContext & {
  sheet: CharacterSheet;
  encounter: EncounterState;
  review: boolean;
  done?: () => void;
};

const sizes = ["tiny", "small", "medium", "large", "huge", "gargantuan"];
function prone(s: CharacterSheet) {
  return s.conditions.includes("prone") && !s.suppressedConditions.includes("prone");
}

export function RidingControl({ sheet, sheets, encounter, roomId, playerKey, disabled, review, done, reload }: Props) {
  const [target, setTarget] = useState("");
  const [action, setAction] = useState("dismount");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const states = encounter.participantStates;
  const link = states.find(s => s.participantId === sheet.id)?.mountId;
  const candidates = sheets.filter(s => s.id !== sheet.id && s.kind === TokenKind.CHARACTER &&
    states.some(p => p.participantId === s.id) && !s.conditions.includes("dead") &&
    s.creatureSize !== "tiny" && sheet.creatureSize !== "gargantuan" &&
    (!s.creatureSize || !sheet.creatureSize || sizes.indexOf(s.creatureSize) > sizes.indexOf(sheet.creatureSize)));
  const mount = link ? sheets.find(s => s.id === link) : candidates.find(s => s.id === target);
  const choice = link ? action : "mount";
  const moving = choice === "mount" || choice === "dismount";
  const cost = Math.floor(sheet.speed / 2);
  const left = sheet.speed + sheet.dashes.reduce((n, dash) => n + dash.feet, 0) - sheet.movementSpent;
  const reason = encounter.status !== "active" ? "Wait for the turn to start."
    : moving && encounter.currentParticipantId !== sheet.id ? "Mount or dismount on your turn."
    : moving && (prone(sheet) || sheet.speed <= 0 || sheet.conditions.includes("dead")) ? "You must be able to move and stand."
    : moving && left < cost ? "Not enough movement left."
    : !link && !candidates.length ? "No eligible character in this encounter."
    : choice === "riderProne" && !prone(sheet) ? "The rider must have been knocked Prone."
    : choice === "mountProne" && mount && !prone(mount) ? "The mount must have been knocked Prone." : "";
  useCardTargets(candidates, [target], id => setTarget(target === id ? "" : id),
    !!done && !link && !busy && !disabled && !reason);

  async function submit() {
    if (!mount || busy || disabled || reason) return;
    setBusy(true);
    setError("");
    try {
      await postJson(`/api/rooms/${encodeURIComponent(roomId)}/sheet/${encodeURIComponent(sheet.id)}/ride`,
        { playerKey, turnId: encounter.turnId }, { action: choice, mount: mount.id, spent: sheet.movementSpent, confirmed: true });
      done?.();
    } catch {
      setError("Check the current turn, mount, movement and conditions.");
    } finally {
      await reload();
      setBusy(false);
    }
  }
  const form = <form onSubmit={e => {
    e.preventDefault();
    e.currentTarget.reset();
    void submit();
  }}>
    <fieldset disabled={disabled || busy}>
      <legend>{link ? "Riding " + (mount?.name ?? "…") : "Mount a creature"} · independent</legend>
      {link ? <label>Riding action <select value={action} onChange={e => setAction(e.target.value)}>
        <option value="dismount">Dismount</option>
        <option value="forced">Mount about to move against its will</option>
        <option value="riderProne">Rider knocked Prone</option>
        <option value="mountProne">Mount knocked Prone</option>
        {playerKey === "dm" && <option value="clear">Correct · end ride without payment</option>}
      </select></label> : <label>Independent mount <select required value={mount?.id ?? ""} onChange={e => setTarget(e.target.value)}>
        <option value="">Choose a creature</option>
        {candidates.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
      </select></label>}
      {moving ? <p>Cost {cost} ft · half your Speed. The mount keeps its own turn and actions. Check departures before moving.</p>
        : choice !== "clear" && <p>DC 10 Dexterity save. Failure ends the ride and lands you Prone in an unoccupied space within 5 ft of the mount.</p>}
      {reason && <small>{reason}</small>}
      <label><input type="checkbox" required key={choice + "/" + mount?.id} disabled={!!reason || !mount} />
        {choice === "mount" ? "Within 5 ft, willing, suitable anatomy and at least one size larger. Exotic Saddle for flying or aquatic mounts."
          : choice === "clear" ? "Remove this riding link only." : choice === "dismount" ? "Confirm dismount and placement."
          : "Confirm this trigger and resolve it once."}</label>
      <button type="submit" disabled={!!reason || !mount}>{review ? "Send to DM" : choice === "mount" ? "Mount"
        : choice === "dismount" ? "Dismount" : choice === "clear" ? "End ride" : "Roll to stay mounted"}</button>
      {error && <p role="alert">{error}</p>}
    </fieldset>
  </form>;
  return done ? form : <details><summary>{link ? "Riding " + mount?.name + " · independent" : "Mount a creature"}</summary>{form}</details>;
}
