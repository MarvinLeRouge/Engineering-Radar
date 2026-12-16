import { beforeEach, describe, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import * as client from '@/api/client'
import { useRepositoriesStore } from '../repositories'

vi.mock('@/api/client')

describe('repositories store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    vi.clearAllMocks()
  })

  it('fetchList populates list on success', async () => {
    const repos = [
      { id: 1, name: 'repo', path: '/tmp/repo', global_score: 7, audit_status: 'scored' as const },
    ]
    vi.mocked(client.listRepositories).mockResolvedValueOnce(repos)
    const store = useRepositoriesStore()

    await store.fetchList()

    expect(store.list).toEqual(repos)
    expect(store.listLoading).toBe(false)
    expect(store.listError).toBeNull()
  })

  it('fetchList sets listError and clears loading on failure', async () => {
    vi.mocked(client.listRepositories).mockRejectedValueOnce(new Error('network down'))
    const store = useRepositoriesStore()

    await store.fetchList()

    expect(store.listError).toBe('network down')
    expect(store.listLoading).toBe(false)
    expect(store.list).toEqual([])
  })

  it('falls back to a generic error message when the rejection is not an Error', async () => {
    vi.mocked(client.listRepositories).mockRejectedValueOnce('boom')
    const store = useRepositoriesStore()

    await store.fetchList()

    expect(store.listError).toBe('unexpected error')
    expect(store.listLoading).toBe(false)
  })

  it('fetchReport populates report on success', async () => {
    const report = {
      repository_id: 1,
      repository_name: 'repo',
      scoring_run_id: 1,
      commit_sha: 'a',
      audited_at: '2026-01-01',
      scored_at: '2026-01-01',
      categories: [],
      risk: [],
      risk_index: 0,
      actionable_risk_index: null,
      global_score: null,
    }
    vi.mocked(client.getRepositoryReport).mockResolvedValueOnce(report)
    const store = useRepositoriesStore()

    await store.fetchReport(1)

    expect(store.report).toEqual(report)
    expect(store.reportError).toBeNull()
  })

  it('fetchReport sets reportError on failure', async () => {
    vi.mocked(client.getRepositoryReport).mockRejectedValueOnce(new Error('not found'))
    const store = useRepositoriesStore()

    await store.fetchReport(999)

    expect(store.reportError).toBe('not found')
    expect(store.report).toBeNull()
  })

  it('fetchReport forwards an optional scoringRunId to the client', async () => {
    const report = {
      repository_id: 1,
      repository_name: 'repo',
      scoring_run_id: 1,
      commit_sha: 'a',
      audited_at: '2026-01-01',
      scored_at: '2026-01-01',
      risk: [],
      risk_index: 0,
      actionable_risk_index: null,
      global_score: null,
      categories: [],
    }
    vi.mocked(client.getRepositoryReport).mockResolvedValueOnce(report)
    const store = useRepositoriesStore()

    await store.fetchReport(1, 42)

    expect(client.getRepositoryReport).toHaveBeenCalledWith(1, 42)
  })

  it('fetchScoreHistory populates scoreHistory on success', async () => {
    const points = [
      {
        scoring_run_id: 1,
        audit_id: 1,
        commit_sha: 'a',
        scored_at: '2026-01-01',
        global_score: 7,
        categories: [],
        risk: [],
        risk_index: 0,
        actionable_risk_index: null,
      },
    ]
    vi.mocked(client.getScoreHistory).mockResolvedValueOnce(points)
    const store = useRepositoriesStore()

    await store.fetchScoreHistory(1)

    expect(store.scoreHistory).toEqual(points)
    expect(store.scoreHistoryError).toBeNull()
  })

  it('fetchScoreHistory sets scoreHistoryError on failure', async () => {
    vi.mocked(client.getScoreHistory).mockRejectedValueOnce(new Error('boom'))
    const store = useRepositoriesStore()

    await store.fetchScoreHistory(1)

    expect(store.scoreHistoryError).toBe('boom')
    expect(store.scoreHistory).toEqual([])
  })

  it('fetchRoadmap populates roadmap on success', async () => {
    const items = [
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
    vi.mocked(client.getRepositoryRoadmap).mockResolvedValueOnce(items)
    const store = useRepositoriesStore()

    await store.fetchRoadmap(1)

    expect(store.roadmap).toEqual(items)
    expect(store.roadmapError).toBeNull()
  })

  it('fetchRoadmap sets roadmapError on failure', async () => {
    vi.mocked(client.getRepositoryRoadmap).mockRejectedValueOnce(new Error('boom'))
    const store = useRepositoriesStore()

    await store.fetchRoadmap(1)

    expect(store.roadmapError).toBe('boom')
    expect(store.roadmap).toEqual([])
  })
})
