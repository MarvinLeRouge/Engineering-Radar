// radar-dashboard/src/utils/score.ts
// Scores are computed, stored and published on 0 to 10; people read them out of 100.

/** A 0 to 10 score on the 0 to 100 display scale, unrounded (chart data). */
export function toHundred(value: number | null): number | null {
  return value === null ? null : value * 10
}

/** A 0 to 10 score shown out of 100, rounded half up like the backend badge. */
export function formatScore(value: number): string {
  return String(Math.round(value * 10))
}
