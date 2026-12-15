import { useRoute } from 'vue-router'

/**
 * Read the `token` of an emailed link once, then drop it from the address bar and the
 * history (replaceState keeps the path only). index.html sets `no-referrer`, so the token
 * never leaves in a Referer header either. Call it from a page's setup.
 */
export function useEmailedToken(): string {
  const route = useRoute()
  const token = typeof route.query.token === 'string' ? route.query.token : ''
  window.history.replaceState(window.history.state, '', route.path)
  return token
}
