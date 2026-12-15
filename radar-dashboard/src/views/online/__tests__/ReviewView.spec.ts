import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import * as online from '@/api/online'
import { ApiError } from '@/api/client'
import type { Detail, ReviewDecision, ReviewRequest } from '@/api/online'
import ReviewView from '../ReviewView.vue'

vi.mock('@/api/online', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/online')>()
  return {
    ...actual,
    lookupReview: vi.fn<(token: string) => Promise<ReviewRequest>>(),
    decideReview: vi.fn<(token: string, decision: ReviewDecision) => Promise<Detail>>(),
  }
})

const request: ReviewRequest = {
  display_name: 'Ada',
  email: 'ada@example.com',
  slug: 'ada',
  message: 'I publish <b>Summit-Stats</b>.',
  created_at: '2026-12-15T10:00:00Z',
}

async function mountView(path = '/review?token=review-token') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/review', component: ReviewView }],
  })
  router.push(path)
  await router.isReady()
  const wrapper = mount(ReviewView, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

describe('ReviewView', () => {
  beforeEach(() => {
    vi.mocked(online.lookupReview).mockReset()
    vi.mocked(online.decideReview).mockReset()
    vi.spyOn(window.history, 'replaceState')
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('shows the request as text and drops the token from the URL', async () => {
    vi.mocked(online.lookupReview).mockResolvedValue(request)

    const wrapper = await mountView()

    expect(online.lookupReview).toHaveBeenCalledWith('review-token')
    expect(online.decideReview).not.toHaveBeenCalled()
    expect(window.history.replaceState).toHaveBeenCalledWith(window.history.state, '', '/review')
    const text = wrapper.text()
    for (const detail of ['Ada', 'ada@example.com', 'ada']) {
      expect(text).toContain(detail)
    }
    expect(text).toContain('I publish <b>Summit-Stats</b>.')
    expect(wrapper.find('b').exists()).toBe(false)
  })

  it('says when there is no message', async () => {
    vi.mocked(online.lookupReview).mockResolvedValue({ ...request, message: null })

    const wrapper = await mountView()

    expect(wrapper.text()).toContain('(none)')
  })

  it.each([
    ['accept', 'Accept'],
    ['refuse', 'Refuse'],
  ] as const)('sends the %s decision and shows the answer', async (decision, label) => {
    vi.mocked(online.lookupReview).mockResolvedValue(request)
    vi.mocked(online.decideReview).mockResolvedValue({ detail: `Done: ${decision}` })
    const wrapper = await mountView()

    const button = wrapper.findAll('button').find((candidate) => candidate.text() === label)!
    await button.trigger('click')
    await flushPromises()

    expect(online.decideReview).toHaveBeenCalledWith('review-token', decision)
    expect(wrapper.find('[role="status"]').text()).toBe(`Done: ${decision}`)
    expect(wrapper.findAll('button')).toHaveLength(0)
  })

  it('shows a failed decision and keeps the buttons', async () => {
    vi.mocked(online.lookupReview).mockResolvedValue(request)
    vi.mocked(online.decideReview).mockRejectedValue(new ApiError(503, 'try again later'))
    const wrapper = await mountView()

    await wrapper.findAll('button')[0]!.trigger('click')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('try again later')
    expect(wrapper.findAll('button')).toHaveLength(2)
  })

  it('shows the error of a used or expired link', async () => {
    vi.mocked(online.lookupReview).mockRejectedValue(
      new ApiError(400, 'This link is invalid, expired or already used.'),
    )

    const wrapper = await mountView()

    expect(wrapper.find('[role="alert"]').text()).toContain('already used')
    expect(wrapper.findAll('button')).toHaveLength(0)
  })

  it('says the link is incomplete when it has no token', async () => {
    const wrapper = await mountView('/review')

    expect(online.lookupReview).not.toHaveBeenCalled()
    expect(wrapper.find('[role="alert"]').text()).toContain('incomplete')
  })
})
