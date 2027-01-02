import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { useRepositoriesStore } from '@/stores/repositories'
import RepositoryDetailView from '../RepositoryDetailView.vue'
import type { RoadmapItemRead } from '@/api/client'

// See ScoreHistoryChart.spec.ts: mocked only because jsdom has no real
// <canvas> 2D context, not a general mocking precedent.
vi.mock('vue-chartjs', () => ({
  Line: { name: 'LineStub', props: ['data', 'options'], template: '<div />' },
}))

async function mountView(path = '/repositories/repo-a-1') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/repositories/:idSlug', component: RepositoryDetailView }],
  })
  router.push(path)
  await router.isReady()
  const wrapper = mount(RepositoryDetailView, { global: { plugins: [router] } })
  await wrapper.vm.$nextTick()
  await wrapper.vm.$nextTick()
  return wrapper
}

describe('RepositoryDetailView', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('shows a not-found state when the route slug has no trailing numeric id', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView('/repositories/not-a-valid-slug')

    expect(wrapper.text()).toContain('repository not found')
    expect(store.fetchReport).not.toHaveBeenCalled()
    expect(store.fetchRoadmap).not.toHaveBeenCalled()
  })

  it('shows the report error state', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.reportError = 'no score found for this repository'
    })
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView()

    expect(wrapper.text()).toContain('no score found for this repository')
  })

  it('renders categories, criteria, and findings from the report', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.report = {
        repository_id: 1,
        repository_name: 'repo-a',
        scoring_run_id: 1,
        commit_sha: 'a',
        audited_at: '2026-01-01',
        scored_at: '2026-01-01',
        risk: [],
        risk_index: 0,
        actionable_risk_index: null,
        global_score: null,
        categories: [
          {
            id: 1,
            name: 'Security',
            order: 1,
            status: 'scored',
            implemented: true,
            value: 5,
            confidence: 'HIGH',
            criteria: [
              {
                id: 1,
                name: 'SAST findings',
                status: 'scored',
                implemented: true,
                value: 4,
                na_reason: null,
                measured_host: null,
                measured_at: null,
                findings_total: 1,
                severity_counts: { HIGH: 1 },
                dismissed_count: 0,
                findings: [
                  {
                    id: 1,
                    severity: 'HIGH',
                    description: 'issue',
                    file: null,
                    line: null,
                    status: 'OPEN',
                    human_verdict: 'UNREVIEWED',
                    verdict_note: null,
                    recommendation: null,
                  },
                ],
              },
            ],
          },
        ],
      }
    })
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView()

    expect(wrapper.text()).toContain('Security')
    expect(wrapper.text()).toContain('SAST findings')
    expect(wrapper.text()).toContain('HIGH (1)')
    expect(wrapper.findComponent({ name: 'FindingCard' }).exists()).toBe(false)
    expect(wrapper.find('#criterion-1').exists()).toBe(true)
    expect(wrapper.findComponent({ name: 'ReportSeveritySummary' }).text()).toContain(
      'HIGH (1 / 1)',
    )

    await wrapper
      .findComponent({ name: 'CriterionFindings' })
      .find('[data-testid="severity-chip"]')
      .trigger('click')

    expect(wrapper.findComponent({ name: 'FindingCard' }).exists()).toBe(true)
  })

  it('marks what is not implemented yet and where a live criterion was measured', async () => {
    const store = useRepositoriesStore()
    const criterion = (id: number, name: string, implemented: boolean) => ({
      id,
      name,
      status: implemented ? ('scored' as const) : ('not_yet_audited' as const),
      implemented,
      value: implemented ? 7 : null,
      na_reason: null,
      measured_host: null,
      measured_at: null,
      findings_total: 0,
      severity_counts: {},
      dismissed_count: 0,
      findings: [],
    })
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.report = {
        repository_id: 1,
        repository_name: 'repo-a',
        scoring_run_id: 1,
        commit_sha: 'a',
        audited_at: '2026-01-01',
        scored_at: '2026-01-01',
        risk: [],
        risk_index: 0,
        actionable_risk_index: null,
        global_score: null,
        categories: [
          {
            id: 1,
            name: 'Testing',
            order: 1,
            status: 'scored',
            implemented: true,
            value: 7,
            confidence: 'HIGH',
            criteria: [
              {
                ...criterion(1, 'Unit tests', true),
                measured_host: 'app.example.com',
                measured_at: '2027-01-02T12:00:00Z',
              },
              criterion(2, 'Test quality', false),
            ],
          },
          {
            id: 2,
            name: 'Technical debt',
            order: 2,
            status: 'not_yet_audited',
            implemented: false,
            value: null,
            confidence: null,
            criteria: [
              criterion(3, 'TODO density', false),
              criterion(4, 'Runtime currency', false),
            ],
          },
        ],
      }
    })
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView()

    const [testing, debt] = wrapper.findAll('.category')
    expect(testing!.find('.category__heading [data-testid="not-implemented"]').exists()).toBe(false)
    expect(testing!.find('#criterion-2 [data-testid="not-implemented"]').exists()).toBe(true)
    expect(testing!.find('#criterion-1 [data-testid="not-implemented"]').exists()).toBe(false)
    expect(debt!.find('.category__heading [data-testid="not-implemented"]').text()).toBe(
      'Not implemented yet',
    )
    const measurements = testing!.findAll('[data-testid="live-measurement"]')
    expect(measurements).toHaveLength(1)
    expect(measurements[0]!.text()).toMatch(/^Measured on app\.example\.com,\s+\S*2027/)
    const planned = debt!.find('[data-testid="planned-criteria"]')
    expect(planned.element.tagName).toBe('DETAILS')
    expect(planned.find('summary').text()).toBe('Planned criteria (2)')
    expect(planned.text()).toContain('TODO density')
    expect(debt!.findAll('.criterion')).toHaveLength(0)
  })

  it('shows the scored date and marks it as latest when there is no scoringRun query', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.report = {
        repository_id: 1,
        repository_name: 'repo-a',
        scoring_run_id: 1,
        commit_sha: 'a',
        audited_at: '2026-01-01',
        scored_at: '2026-03-15',
        risk: [],
        risk_index: 0,
        actionable_risk_index: null,
        global_score: null,
        categories: [],
      }
    })
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView()

    expect(wrapper.text()).toContain(new Date('2026-03-15').toLocaleDateString())
    expect(wrapper.text()).toContain('(latest)')
    expect(wrapper.findComponent({ name: 'PublishReportDialog' }).props('repositoryId')).toBe(1)
  })

  it('shows the weighted risk bar of the displayed run at the top of the report', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.report = {
        repository_id: 1,
        repository_name: 'repo-a',
        scoring_run_id: 1,
        commit_sha: 'a',
        audited_at: '2026-01-01',
        scored_at: '2026-03-15',
        risk: [
          {
            severity: 'HIGH',
            weight: 16,
            count: 2,
            excluded: 0,
            wont_fix: 0,
            blocked: 0,
            weighted: 32,
          },
        ],
        risk_index: 32,
        actionable_risk_index: null,
        global_score: null,
        categories: [],
      }
    })
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView()

    const bar = wrapper.findComponent({ name: 'RiskBar' })
    expect(bar.props('riskIndex')).toBe(32)
    expect(bar.text()).toContain('High 2 x16 = 32')
  })

  it('shows the global score as a badge next to the repository name', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.report = {
        repository_id: 1,
        repository_name: 'repo-a',
        scoring_run_id: 1,
        commit_sha: 'a',
        audited_at: '2026-01-01',
        scored_at: '2026-03-15',
        global_score: 7.42,
        risk: [],
        risk_index: 0,
        actionable_risk_index: null,
        categories: [],
      }
    })
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView()

    const title = wrapper.find('h1')
    expect(title.text()).toContain('repo-a')
    expect(title.find('.score-gauge').text()).toBe('74')
  })

  it('does not mark the date as latest when viewing a historical scoring run', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/repositories/:idSlug', component: RepositoryDetailView }],
    })
    router.push('/repositories/repo-a-1?scoringRun=7')
    await router.isReady()

    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number, scoringRunId?: number) => Promise<void>>(
      async () => {
        store.report = {
          repository_id: 1,
          repository_name: 'repo-a',
          scoring_run_id: 1,
          commit_sha: 'a',
          audited_at: '2026-01-01',
          scored_at: '2026-02-01',
          risk: [],
          risk_index: 0,
          actionable_risk_index: null,
          global_score: null,
          categories: [],
        }
      },
    )
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = mount(RepositoryDetailView, { global: { plugins: [router] } })
    await wrapper.vm.$nextTick()
    await wrapper.vm.$nextTick()

    expect(wrapper.text()).toContain(new Date('2026-02-01').toLocaleDateString())
    expect(wrapper.text()).not.toContain('(latest)')
    // Publishing always sends the latest run, so a historical report must not offer it.
    expect(wrapper.findComponent({ name: 'PublishReportDialog' }).exists()).toBe(false)
  })

  it('refetches the scoring run being viewed after a finding is updated on a historical report', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/repositories/:idSlug', component: RepositoryDetailView }],
    })
    router.push('/repositories/repo-a-1?scoringRun=7')
    await router.isReady()

    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number, scoringRunId?: number) => Promise<void>>(
      async () => {
        store.report = {
          repository_id: 1,
          repository_name: 'repo-a',
          scoring_run_id: 1,
          commit_sha: 'a',
          audited_at: '2026-01-01',
          scored_at: '2026-02-01',
          risk: [],
          risk_index: 0,
          actionable_risk_index: null,
          global_score: null,
          categories: [
            {
              id: 1,
              name: 'Security',
              order: 1,
              status: 'scored',
              implemented: true,
              value: 5,
              confidence: 'HIGH',
              criteria: [
                {
                  id: 10,
                  name: 'Secrets',
                  status: 'scored',
                  implemented: true,
                  value: 5,
                  na_reason: null,
                  measured_host: null,
                  measured_at: null,
                  findings_total: 0,
                  severity_counts: {},
                  dismissed_count: 0,
                  findings: [],
                },
              ],
            },
          ],
        }
      },
    )
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = mount(RepositoryDetailView, { global: { plugins: [router] } })
    await wrapper.vm.$nextTick()
    await wrapper.vm.$nextTick()

    await wrapper.findComponent({ name: 'CriterionFindings' }).vm.$emit('updated')

    expect(store.fetchReport).toHaveBeenLastCalledWith(1, 7)
  })

  it('keeps existing report content visible during a refetch instead of flashing Loading', async () => {
    const store = useRepositoriesStore()
    const reportFixture = {
      repository_id: 1,
      repository_name: 'repo-a',
      scoring_run_id: 1,
      commit_sha: 'a',
      audited_at: '2026-01-01',
      scored_at: '2026-01-01',
      risk: [],
      risk_index: 0,
      actionable_risk_index: null,
      global_score: null,
      categories: [
        {
          id: 1,
          name: 'Security',
          order: 1,
          status: 'scored' as const,
          implemented: true,
          value: 5,
          confidence: 'HIGH' as const,
          criteria: [
            {
              id: 1,
              name: 'SAST findings',
              status: 'scored' as const,
              implemented: true,
              value: 4,
              na_reason: null,
              measured_host: null,
              measured_at: null,
              findings_total: 1,
              severity_counts: { HIGH: 1 },
              dismissed_count: 0,
              findings: [
                {
                  id: 1,
                  severity: 'HIGH' as const,
                  description: 'issue',
                  file: null,
                  line: null,
                  status: 'OPEN' as const,
                  human_verdict: 'UNREVIEWED' as const,
                  verdict_note: null,
                  recommendation: null,
                },
              ],
            },
          ],
        },
      ],
    }
    let fetchCount = 0
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      fetchCount += 1
      if (fetchCount === 1) {
        store.report = reportFixture
      } else {
        store.reportLoading = true
      }
    })
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView()
    expect(wrapper.text()).toContain('Security')

    await wrapper
      .findComponent({ name: 'CriterionFindings' })
      .find('[data-testid="severity-chip"]')
      .trigger('click')
    await wrapper.findComponent({ name: 'FindingCard' }).vm.$emit('updated')
    await wrapper.vm.$nextTick()

    expect(wrapper.text()).toContain('Security')
    expect(wrapper.text()).not.toContain('Loading...')
  })

  it('keeps existing roadmap content visible during a refetch instead of flashing Loading', async () => {
    const store = useRepositoriesStore()
    const roadmapFixture: RoadmapItemRead[] = [
      {
        id: 1,
        improvement_task_id: 1,
        title: 'Fix it',
        description: '...',
        category_name: 'Security',
        criterion_name: 'SAST findings',
        status: 'TODO',
        priority: 1,
        estimated_effort: null,
        estimated_impact: null,
        promoted_at: '2026-01-01',
        done_at: null,
      },
    ]
    let fetchCount = 0
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      fetchCount += 1
      if (fetchCount === 1) {
        store.roadmap = roadmapFixture
      } else {
        store.roadmapLoading = true
      }
    })

    const wrapper = await mountView()
    await wrapper.findAll('button')[1]!.trigger('click')
    expect(wrapper.text()).toContain('Fix it')

    await wrapper.findComponent({ name: 'RoadmapItemRow' }).vm.$emit('updated')
    await wrapper.vm.$nextTick()

    expect(wrapper.text()).toContain('Fix it')
    expect(wrapper.text()).not.toContain('Loading...')
  })

  it('switches to the roadmap tab and renders roadmap items', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.roadmap = [
        {
          id: 1,
          improvement_task_id: 1,
          title: 'Fix it',
          description: '...',
          category_name: 'Security',
          criterion_name: 'SAST findings',
          status: 'TODO',
          priority: 1,
          estimated_effort: null,
          estimated_impact: null,
          promoted_at: '2026-01-01',
          done_at: null,
        },
      ]
    })

    const wrapper = await mountView()
    await wrapper.findAll('button')[1]!.trigger('click')

    expect(wrapper.findComponent({ name: 'RoadmapItemRow' }).exists()).toBe(true)
  })

  it('switches to the trends tab and fetches score history', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()
    store.fetchScoreHistory = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.scoreHistory = [
        {
          scoring_run_id: 1,
          audit_id: 1,
          commit_sha: 'a',
          scored_at: '2026-01-01',
          global_score: 5,
          categories: [],
          risk: [],
          risk_index: 0,
          actionable_risk_index: null,
        },
        {
          scoring_run_id: 2,
          audit_id: 2,
          commit_sha: 'b',
          scored_at: '2026-02-01',
          global_score: 7,
          categories: [],
          risk: [],
          risk_index: 0,
          actionable_risk_index: null,
        },
      ]
    })

    const wrapper = await mountView()
    await wrapper.findAll('button')[2]!.trigger('click')
    await wrapper.vm.$nextTick()

    expect(store.fetchScoreHistory).toHaveBeenCalledWith(1)
    expect(wrapper.findComponent({ name: 'ScoreHistoryChart' }).exists()).toBe(true)
  })

  it('clicking a point in the trends chart switches to the report tab for that scoring run', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number, scoringRunId?: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()
    store.fetchScoreHistory = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.scoreHistory = [
        {
          scoring_run_id: 1,
          audit_id: 1,
          commit_sha: 'a',
          scored_at: '2026-01-01',
          global_score: 5,
          categories: [],
          risk: [],
          risk_index: 0,
          actionable_risk_index: null,
        },
        {
          scoring_run_id: 2,
          audit_id: 2,
          commit_sha: 'b',
          scored_at: '2026-02-01',
          global_score: 7,
          categories: [],
          risk: [],
          risk_index: 0,
          actionable_risk_index: null,
        },
      ]
    })

    const wrapper = await mountView()
    await wrapper.findAll('button')[2]!.trigger('click')
    await wrapper.vm.$nextTick()

    await wrapper.findComponent({ name: 'ScoreHistoryChart' }).vm.$emit('select-point', 2)
    await wrapper.vm.$nextTick()

    expect(store.fetchReport).toHaveBeenLastCalledWith(1, 2)
  })

  it('clicking the Report tab directly resets to the latest report', async () => {
    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number, scoringRunId?: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = await mountView()
    await wrapper.findAll('button')[0]!.trigger('click')

    expect(store.fetchReport).toHaveBeenLastCalledWith(1, undefined)
  })

  it('reflects the viewed scoring run in the URL query when a chart point is clicked', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/repositories/:idSlug', component: RepositoryDetailView }],
    })
    router.push('/repositories/repo-a-1')
    await router.isReady()

    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number, scoringRunId?: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()
    store.fetchScoreHistory = vi.fn<(repositoryId: number) => Promise<void>>(async () => {
      store.scoreHistory = [
        {
          scoring_run_id: 1,
          audit_id: 1,
          commit_sha: 'a',
          scored_at: '2026-01-01',
          global_score: 5,
          categories: [],
          risk: [],
          risk_index: 0,
          actionable_risk_index: null,
        },
        {
          scoring_run_id: 2,
          audit_id: 2,
          commit_sha: 'b',
          scored_at: '2026-02-01',
          global_score: 7,
          categories: [],
          risk: [],
          risk_index: 0,
          actionable_risk_index: null,
        },
      ]
    })

    const wrapper = mount(RepositoryDetailView, { global: { plugins: [router] } })
    await wrapper.vm.$nextTick()
    await wrapper.vm.$nextTick()

    await wrapper.findAll('button')[2]!.trigger('click')
    await wrapper.vm.$nextTick()
    await wrapper.findComponent({ name: 'ScoreHistoryChart' }).vm.$emit('select-point', 2)
    await flushPromises()

    expect(router.currentRoute.value.query.scoringRun).toBe('2')
  })

  it('clears the scoringRun URL query when the Report tab is clicked directly', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/repositories/:idSlug', component: RepositoryDetailView }],
    })
    router.push('/repositories/repo-a-1?scoringRun=2')
    await router.isReady()

    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number, scoringRunId?: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = mount(RepositoryDetailView, { global: { plugins: [router] } })
    await wrapper.vm.$nextTick()
    await wrapper.vm.$nextTick()

    await wrapper.findAll('button')[0]!.trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.query.scoringRun).toBeUndefined()
  })

  it('loads the historical report for a scoringRun present in the URL on mount', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [{ path: '/repositories/:idSlug', component: RepositoryDetailView }],
    })
    router.push('/repositories/repo-a-1?scoringRun=7')
    await router.isReady()

    const store = useRepositoriesStore()
    store.fetchReport = vi.fn<(repositoryId: number, scoringRunId?: number) => Promise<void>>()
    store.fetchRoadmap = vi.fn<(repositoryId: number) => Promise<void>>()

    const wrapper = mount(RepositoryDetailView, { global: { plugins: [router] } })
    await wrapper.vm.$nextTick()
    await wrapper.vm.$nextTick()

    expect(store.fetchReport).toHaveBeenCalledWith(1, 7)
  })
})
