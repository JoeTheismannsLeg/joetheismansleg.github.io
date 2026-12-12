const minute = 60_000;
const hour = 60 * minute;
const day = 24 * hour;
const units = [
  ['year', 365 * day], ['month', 30 * day], ['week', 7 * day],
  ['day', day], ['hour', hour], ['minute', minute],
] as const;
const relative = new Intl.RelativeTimeFormat('en', {numeric: 'always'});

export function formatBuildAge(builtAt: string, now: number) {
  const elapsed = now - Date.parse(builtAt);
  if (!Number.isFinite(elapsed)) return null;
  const magnitude = Math.abs(elapsed);
  const unit = units.find(([, duration]) => magnitude >= duration);
  if (!unit) return elapsed < 0 ? 'in less than a minute' : 'less than a minute ago';
  return relative.format(-Math.trunc(elapsed / unit[1]), unit[0]);
}
