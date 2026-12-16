import { describe, expect, it } from 'vitest'
import { mount } from '@vue/test-utils'
import RiskBar from '../RiskBar.vue'
import type { SeverityRiskPoint } from '@/api/client'

const WEIGHTS = { CRITICAL: 64, HIGH: 16, MEDIUM: 4, LOW: 1 } as const

type Counts = Partial<Record<keyof typeof WEIGHTS, number>>

function risk(counts: Counts, wontFix: Counts = {}, blocked: Counts = {}): SeverityRiskPoint[] {
  return (Object.keys(WEIGHTS) as (keyof typeof WEIGHTS)[]).map((severity) => ({
    severity,
    weight: WEIGHTS[severity],
    count: counts[severity] ?? 0,
    excluded: wontFix[severity] ?? 0,
    wont_fix: wontFix[severity] ?? 0,
    blocked: blocked[severity] ?? 0,
    weighted: (counts[severity] ?? 0) * WEIGHTS[severity],
  }))
}

function mountBar(counts: Counts, wontFix: Counts = {}) {
  const entries = risk(counts, wontFix)
  const riskIndex = entries.reduce((sum, entry) => sum + entry.weighted, 0)
  return mount(RiskBar, { props: { risk: entries, riskIndex, actionableRiskIndex: riskIndex } })
}

function mountWithBlocked(counts: Counts, blocked: Counts, known = true) {
  const entries = risk(counts, {}, blocked)
  const riskIndex = entries.reduce((sum, entry) => sum + entry.weighted, 0)
  const blockedRisk = entries.reduce((sum, entry) => sum + entry.blocked * entry.weight, 0)
  const actionableRiskIndex = known ? riskIndex - blockedRisk : null
  return mount(RiskBar, { props: { risk: entries, riskIndex, actionableRiskIndex } })
}

describe('RiskBar', () => {
  it('shows the total weighted risk', () => {
    const wrapper = mountBar({ CRITICAL: 1, HIGH: 2, LOW: 4 })

    expect(wrapper.find('[data-testid="risk-total"]').text()).toBe('100')
  })

  it('draws one segment per severity with risk, sized by its share of the total', () => {
    const wrapper = mountBar({ CRITICAL: 1, HIGH: 2, LOW: 4 })

    const segments = wrapper.findAll('[data-testid="risk-segment"]')
    expect(segments.map((s) => s.classes())).toEqual([
      expect.arrayContaining(['risk-bar__segment--critical']),
      expect.arrayContaining(['risk-bar__segment--high']),
      expect.arrayContaining(['risk-bar__segment--low']),
    ])
    expect(segments.map((s) => s.attributes('style'))).toEqual([
      'flex-grow: 64;',
      'flex-grow: 32;',
      'flex-grow: 4;',
    ])
  })

  it('labels each severity with its count, weight and weighted value, skipping empty ones', () => {
    const wrapper = mountBar({ CRITICAL: 1, HIGH: 2, LOW: 4 })

    const labels = wrapper.findAll('[data-testid="risk-legend-item"]').map((item) => item.text())
    expect(labels).toEqual(['Critical 1 x64 = 64', 'High 2 x16 = 32', 'Low 4 x1 = 4'])
  })

  it('fills the bar with the neutral blue and says so when there is no open risk', () => {
    const wrapper = mountBar({})

    expect(wrapper.find('[data-testid="risk-total"]').text()).toBe('0')
    expect(wrapper.findAll('[data-testid="risk-segment"]')).toHaveLength(0)
    expect(wrapper.find('.risk-bar__track').classes()).toContain('risk-bar__track--clear')
    expect(wrapper.text()).toContain('No open finding')
  })

  it('hides the drawn bar from assistive technology, the legend carries the numbers', () => {
    const wrapper = mountBar({ HIGH: 1 })

    expect(wrapper.find('.risk-bar__track').attributes('aria-hidden')).toBe('true')
  })

  it("notes won't-fix findings left out of the risk next to their severity", () => {
    const wrapper = mountBar({ HIGH: 4 }, { HIGH: 44, LOW: 2 })

    const labels = wrapper.findAll('[data-testid="risk-legend-item"]').map((item) => item.text())
    expect(labels).toEqual([
      "High 4 x16 = 64 (+44 won't fix, not counted)",
      "Low 0 x1 = 0 (+2 won't fix, not counted)",
    ])
    expect(wrapper.findAll('[data-testid="risk-segment"]')).toHaveLength(1)
  })

  it("keeps the won't-fix note when every finding is accepted and the risk is 0", () => {
    const wrapper = mountBar({}, { HIGH: 3 })

    expect(wrapper.find('.risk-bar__track').classes()).toContain('risk-bar__track--clear')
    expect(wrapper.text()).toContain('No open finding')
    expect(wrapper.find('[data-testid="risk-legend-item"]').text()).toBe(
      "High 0 x16 = 0 (+3 won't fix, not counted)",
    )
  })

  describe('findings with no upstream fix', () => {
    it('splits a severity segment into a fixable part and a hatched blocked part', () => {
      const wrapper = mountWithBlocked({ CRITICAL: 1, HIGH: 3 }, { HIGH: 2 })

      const high = wrapper.findAll('[data-testid="risk-segment"]')[1]!
      const parts = high.findAll('[data-testid="risk-segment-part"]')
      expect(parts.map((p) => p.attributes('style'))).toEqual(['flex-grow: 16;', 'flex-grow: 32;'])
      expect(parts[1]!.classes()).toContain('risk-bar__part--blocked')
      const critical = wrapper.findAll('[data-testid="risk-segment"]')[0]!
      expect(critical.findAll('[data-testid="risk-segment-part"]')).toHaveLength(1)
    })

    it('shows what is fixable now and what waits for a fix, apart from the legend', () => {
      const wrapper = mountWithBlocked({ CRITICAL: 1, HIGH: 3 }, { HIGH: 2 })

      const split = wrapper.find('[data-testid="risk-fix-split"]')
      expect(split.find('[data-testid="risk-fixable"]').text()).toMatch(/^Fixable now\s*80$/)
      expect(split.find('[data-testid="risk-blocked"]').text()).toMatch(/^No upstream fix\s*32$/)
    })

    it('hides the split when every finding is fixable', () => {
      const wrapper = mountWithBlocked({ HIGH: 3 }, {})

      expect(wrapper.find('[data-testid="risk-fix-split"]').exists()).toBe(false)
    })

    it('hides the split when the audit predates fix tracking', () => {
      const wrapper = mountWithBlocked({ HIGH: 3 }, { HIGH: 2 }, false)

      expect(wrapper.find('[data-testid="risk-fix-split"]').exists()).toBe(false)
      const parts = wrapper.findAll('[data-testid="risk-segment-part"]')
      expect(parts).toHaveLength(1)
    })
  })
})
