/** Round lines for the side of a chart: from zero to at least the highest value, in 2 to 5 steps. */
export function ticks(highest: number): number[] {
  if (highest <= 0) return [0];
  const rough = highest / 4;
  const size = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((nice) => nice * size).find((nice) => nice >= rough)!;
  return Array.from({ length: Math.ceil(highest / step) + 1 }, (_, index) => index * step);
}
