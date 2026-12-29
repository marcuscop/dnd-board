export function rangeError([, maximum]: number[], value: string) {
  const feet = Number(value);
  if (!value || !Number.isInteger(feet) || feet < 0) return "Enter a distance in whole feet";
  if (feet > maximum) return `Beyond maximum range of ${maximum} ft`;
}

export function UnderwaterRange({ bounds, value, change }: {
  bounds: number[]; value: string; change: (value: string) => void;
}) {
  const [normal, maximum] = bounds;
  return <div>
    <label>Underwater distance (ft)
      <input required type="number" min={0} max={maximum} value={value} onChange={e => change(e.target.value)} />
    </label>
    <small>Normal {normal} ft · Maximum {maximum} ft</small>
    {value && <strong>{rangeError(bounds, value) || (Number(value) > normal
      ? "Automatic miss · still spends the attack" : "Disadvantage")}</strong>}
  </div>;
}
