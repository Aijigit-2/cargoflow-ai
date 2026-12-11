/**
 * Session state outside React so the axios client can read it.
 * The access token lives only in memory; the refresh token is an httpOnly cookie the JS never sees.
 */
let accessToken: string | null = null
const ORG_KEY = 'cargoflow.organization'

export const session = {
  getAccessToken: () => accessToken,
  setAccessToken: (token: string | null) => {
    accessToken = token
  },
  getOrganization: () => localStorage.getItem(ORG_KEY),
  setOrganization: (slug: string | null) => {
    if (slug) localStorage.setItem(ORG_KEY, slug)
    else localStorage.removeItem(ORG_KEY)
  },
}
