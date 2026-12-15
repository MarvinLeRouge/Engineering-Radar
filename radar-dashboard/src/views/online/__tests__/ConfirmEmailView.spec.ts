import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import * as online from '@/api/online'
import { ApiError } from '@/api/client'
import type { Detail } from '@/api/online'
import ConfirmEmailView from '../ConfirmEmailView.vue'

vi.mock('@/api/online', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/online')>()
  return { ...actual, confirmRegistration: vi.fn<(token: string) => Promise<Detail>>() }
})

async function mountView(path = '/confirm-email?token=secret-token') {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [{ path: '/confirm-email', component: ConfirmEmailView }],
  })
  router.push(path)
  await router.isReady()
  const wrapper = mount(ConfirmEmailView, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

describe('ConfirmEmailView', () => {
  beforeEach(() => {
    vi.mocked(online.confirmRegistration).mockReset()
    vi.spyOn(window.history, 'replaceState')
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('confirms nothing until the button is pressed, and drops the token from the URL', async () => {
    const wrapper = await mountView()

    expect(online.confirmRegistration).not.toHaveBeenCalled()
    expect(window.history.replaceState).toHaveBeenCalledWith(
      window.history.state,
      '',
      '/confirm-email',
    )
    expect(wrapper.find('button').text()).toBe('Confirm my address')
  })

  it('confirms with the token on click and shows the answer', async () => {
    vi.mocked(online.confirmRegistration).mockResolvedValue({ detail: 'Confirmed.' })
    const wrapper = await mountView()

    await wrapper.find('button').trigger('click')
    await flushPromises()

    expect(online.confirmRegistration).toHaveBeenCalledWith('secret-token')
    expect(wrapper.find('[role="status"]').text()).toBe('Confirmed.')
    expect(wrapper.find('button').exists()).toBe(false)
  })

  it('shows the error of a used or expired link', async () => {
    vi.mocked(online.confirmRegistration).mockRejectedValue(
      new ApiError(400, 'This link is invalid, expired or already used.'),
    )
    const wrapper = await mountView()

    await wrapper.find('button').trigger('click')
    await flushPromises()

    expect(wrapper.find('[role="alert"]').text()).toContain('already used')
  })

  it('says the link is incomplete when it has no token', async () => {
    const wrapper = await mountView('/confirm-email')

    expect(wrapper.find('button').exists()).toBe(false)
    expect(wrapper.find('[role="alert"]').text()).toContain('incomplete')
  })
})
