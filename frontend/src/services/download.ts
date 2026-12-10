import { AxiosError } from 'axios'

import { api, toApiError } from './api'

/** Fetch an authenticated file (PDF) and hand it to the browser as a download. */
export async function downloadFile(url: string, filename: string): Promise<void> {
  let blob: Blob
  try {
    blob = (await api.get<Blob>(url, { responseType: 'blob' })).data
  } catch (error) {
    // With responseType=blob the JSON error envelope also arrives as a Blob — decode it first.
    if (error instanceof AxiosError && error.response?.data instanceof Blob) {
      try {
        error.response.data = JSON.parse(await error.response.data.text())
      } catch {
        /* not JSON: keep the generic HTTP error */
      }
    }
    throw toApiError(error)
  }
  const objectUrl = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = objectUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  setTimeout(() => URL.revokeObjectURL(objectUrl), 10_000)
}
