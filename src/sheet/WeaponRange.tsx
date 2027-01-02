export function rangeError([, maximum]: number[], value: string) {
  const feet = Number(value);
  if (!value || !Number.isInteger(feet) || feet < 0) return "Enter a distance in whole feet";
  if (feet > maximum) return `Beyond maximum range of ${maximum} ft`;
}

export function WeaponRange({ underwater, bounds, value, change }: {
  underwater: boolean; bounds: number[]; value: string; change: (value: string) => void;
}) {
  const [normal, maximum] = bounds;
  return <div>
    <label>{underwater ? "Underwater" : "Target"} distance (ft)
      <input required type="number" min={0} max={maximum} value={value} onChange={e => change(e.target.value)} />
    </label>
    <small>Normal {normal} ft · Maximum {maximum} ft</small>
    {value && <strong>{rangeError(bounds, value) || (Number(value) > normal
      ? underwater ? "Automatic miss · still spends the attack" : "Long range · Disadvantage"
      : underwater ? "Disadvantage" : "Normal range")}</strong>}
  </div>;
}

export function MeleeReach({limit, value, change}: {
  limit: number; value: string; change: (value: string) => void;
}) {
  return <label>Reach {limit} ft · Target distance (ft)
    <input type="number" min={0} max={limit} placeholder="Confirm at table" value={value}
      onChange={e => change(e.target.value)} />
    {value && Number(value) > limit && <strong>Beyond reach</strong>}
  </label>;
}
