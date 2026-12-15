import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import * as online from '@/api/online'
import { ApiError } from '@/api/client'
import type { Detail, RegistrationRequest } from '@/api/online'
import RegisterView from '../RegisterView.vue'

vi.mock('@/api/online', async (importOriginal) => {
  const actual = await importOriginal<typeof import('@/api/online')>()
  return {
    ...actual,
    requestRegistration: vi.fn<(registration: RegistrationRequest) => Promise<Detail>>(),
  }
})

async function fillAndSubmit(message = '') {
  const wrapper = mount(RegisterView)
  await wrapper.find('input[name="email"]').setValue('ada@example.com')
  await wrapper.find('input[name="display_name"]').setValue('Ada')
  await wrapper.find('input[name="slug"]').setValue('ada')
  await wrapper.find('textarea[name="message"]').setValue(message)
  await wrapper.find('form').trigger('submit')
  await flushPromises()
  return wrapper
}

describe('RegisterView', () => {
  beforeEach(() => {
    vi.mocked(online.requestRegistration).mockReset()
  })

  it('sends the request and shows the answer instead of the form', async () => {
    vi.mocked(online.requestRegistration).mockResolvedValue({ detail: 'Check your email.' })

    const wrapper = await fillAndSubmit('I publish Summit-Stats.')

    expect(online.requestRegistration).toHaveBeenCalledWith({
      email: 'ada@example.com',
      display_name: 'Ada',
      slug: 'ada',
      message: 'I publish Summit-Stats.',
      website: '',
    })
    expect(wrapper.find('[role="status"]').text()).toBe('Check your email.')
    expect(wrapper.find('form').exists()).toBe(false)
  })

  it('sends an empty message as null', async () => {
    vi.mocked(online.requestRegistration).mockResolvedValue({ detail: 'ok' })

    await fillAndSubmit('   ')

    expect(vi.mocked(online.requestRegistration).mock.calls[0]![0].message).toBeNull()
  })

  it('hides the honeypot field from people and assistive technologies', () => {
    const wrapper = mount(RegisterView)
    const trap = wrapper.find('input[name="website"]')

    expect(trap.attributes('tabindex')).toBe('-1')
    expect(trap.attributes('autocomplete')).toBe('off')
    expect(trap.element.closest('[aria-hidden="true"]')).not.toBeNull()
  })

  it('shows the privacy note', () => {
    expect(mount(RegisterView).text()).toContain('Privacy')
  })

  it('shows a refused request and keeps the form', async () => {
    vi.mocked(online.requestRegistration).mockRejectedValue(new ApiError(409, 'This slug is taken'))

    const wrapper = await fillAndSubmit()

    expect(wrapper.find('[role="alert"]').text()).toContain('This slug is taken')
    expect(wrapper.find('form').exists()).toBe(true)
  })

  it('shows a generic error for a non-API failure', async () => {
    vi.mocked(online.requestRegistration).mockRejectedValue('offline')

    const wrapper = await fillAndSubmit()

    expect(wrapper.find('[role="alert"]').text()).toContain('unexpected error')
  })
})
