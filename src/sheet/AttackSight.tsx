import { useState } from "react";

export function useSightReview() {
  const [requested, request] = useState(false);
  return { requested, reset: () => request(false), control:
    <label><input type="checkbox" checked={requested} onChange={e => request(e.target.checked)} />
      Request DM sight ruling</label> };
}

export function AttackSight({ dodge, required, opportunity, target, change }: {
  dodge: boolean; required?: boolean; opportunity?: boolean; target?: string; change?: () => void;
}) {
  return <>
    <small>Check each observer’s senses, range and cover. Blindsight works through darkness within range unless blocked by Total Cover.
      A known location alone gives no sight. Confirm eligibility before attacking.</small>
    {!opportunity && <label>Attacker’s view of target
      <select name="targetSight" required={required} defaultValue="" onChange={change}>
        <option value="">{required ? "Choose" : "Use conditions"}</option>
        <option value="seen">Visible</option>
        <option value="unseen">Unseen at location · Disadvantage</option>
        <option value="absent">Wrong location · Miss</option>
      </select>
    </label>}
    <label>{target ? "Can " + target + " see the attacker?" : "Defender sees attacker?"}
      <select name="sight" required={dodge || required} defaultValue="" onChange={change}>
        <option value="">{dodge || required ? "Choose" : "Use conditions"}</option>
        <option value="yes">{dodge ? "Yes · Dodge" : "Yes"}</option>
        <option value="no">No · Unseen attacker</option>
      </select>
    </label>
  </>;
}

export function sightRuling(data: FormData) {
  return {
    targetSight: data.get("targetSight") ? String(data.get("targetSight")) : undefined,
    defenderSeesAttacker: data.get("sight") ? data.get("sight") === "yes" : undefined,
  };
}
