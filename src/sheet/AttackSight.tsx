import { useState } from "react";
import type { CharacterSheet } from "../types";

export function useSightReview() {
  const [requested, request] = useState(false);
  return { requested, reset: () => request(false), control:
    <label><input type="checkbox" checked={requested} onChange={e => request(e.target.checked)} />
      Request DM sight ruling, cover and nearby enemy review</label> };
}

export function CoverChoice({name = "cover", target, change}: {name?: string; target?: string; change?: () => void}) {
  return <label>Cover{target && " for " + target}
    <select name={name} defaultValue="" onChange={change}>
      <option value="">Use sheet</option>
      <option value="clear">None from this direction</option>
      <option value="half">Half · +2 AC and Dex saves</option>
      <option value="threeQuarters">Three-Quarters · +5 AC and Dex saves</option>
      <option value="total">Total · blocked</option>
    </select>
  </label>;
}

export function CoverGuide() {
  return <small>From the effect’s origin, use only the strongest obstacle. An intervening creature or an object
    covering at least half grants Half Cover. At least three quarters grants Three-Quarters Cover.
    Total Cover blocks targeting. Remove blocked recipients or decline.</small>;
}

export function AttackSight({ dodge, required, opportunity, target, change, enemies }: {
  enemies?: CharacterSheet[];
  dodge: boolean; required?: boolean; opportunity?: boolean; target?: string; change?: () => void;
}) {
  return <>
    {enemies && <details>
      <summary>Ranged attacks · nearby enemies</summary>
      <small>Choose one enemy within 5 feet of the attacker who can see them and isn’t Incapacitated.
        Count the defender or another enemy. Check special senses and their range.
        This gives Disadvantage even on ranged spell attacks and throws.</small>
      <label>Nearby enemy <select name="nearbyEnemy" defaultValue="" onChange={change}>
        <option value="">None or attack exempt</option>
        {enemies.map(s => <option key={s.id} value={s.id}>{s.name}</option>)}
        <option value="@table">Enemy without a sheet</option>
      </select></label>
    </details>}
    <CoverGuide />
    <CoverChoice change={change} />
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
    nearbyEnemy: data.get("nearbyEnemy") ? String(data.get("nearbyEnemy")) : undefined,
    cover: data.get("cover") ? String(data.get("cover")) : undefined,
    targetSight: data.get("targetSight") ? String(data.get("targetSight")) : undefined,
    defenderSeesAttacker: data.get("sight") ? data.get("sight") === "yes" : undefined,
  };
}
