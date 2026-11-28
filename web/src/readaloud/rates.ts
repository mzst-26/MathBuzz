// Speed steps shared by the Read Aloud controls and the settings (lib/voice clamps to 0.6 to 1.6)
export const RATES = [0.7, 0.8, 0.9, 1, 1.15, 1.3, 1.5];

/** The next step slower (-1) or faster (+1) than rate; the same rate at the ends. */
export function stepRate(rate: number, dir: -1 | 1): number {
  if (dir < 0) return [...RATES].reverse().find((r) => r < rate - 0.001) ?? RATES[0];
  return RATES.find((r) => r > rate + 0.001) ?? RATES[RATES.length - 1];
}

/** Compact label, e.g. "0.8x", "1x", "1.15x". */
export function rateLabel(rate: number): string {
  return `${Number(rate.toFixed(2))}x`;
}
