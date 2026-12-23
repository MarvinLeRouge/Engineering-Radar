// radar-dashboard/src/utils/__tests__/score.spec.ts
import { describe, expect, it } from 'vitest'

import { formatScore, toHundred } from '../score'

describe('score display out of 100', () => {
  it.each([
    [8.9, '89'],
    [8.45, '85'],
    [7.44, '74'],
    [10, '100'],
    [0, '0'],
  ])('shows %s as %s, rounded half up like the badge', (value, shown) => {
    expect(formatScore(value)).toBe(shown)
  })

  it('scales a 0 to 10 score to 0 to 100 without rounding, for the chart', () => {
    expect(toHundred(6.6)).toBeCloseTo(66)
    expect(toHundred(null)).toBeNull()
  })
})
