import { config } from './config'

type Database = 'connected' | 'not_configured' | 'unavailable'

export function parseHealth(code: number, data: unknown): Database {
  if (data && typeof data === 'object' && 'database' in data && 'status' in data) {
    const { status, database } = data
    if (code === 200 && status === 'ok' &&
        (database === 'connected' || database === 'not_configured')) return database
    if (code === 503 && status === 'degraded' && database === 'unavailable') return database
  }
  throw new Error('Unexpected health response.')
}

export async function getHealth({ signal }: { signal: AbortSignal }) {
  const response = await fetch(config.api + '/health', {
    cache: 'no-store', signal: AbortSignal.any([signal, AbortSignal.timeout(8000)]),
  }).catch(() => { throw new Error('Cannot reach the API. Check the server and network.') })
  if (![200, 503].includes(response.status)) throw new Error('API returned HTTP ' + response.status)
  return parseHealth(response.status, await response.json().catch(() => null))
}
