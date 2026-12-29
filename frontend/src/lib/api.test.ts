import { expect, test } from 'vitest'
import { parseHealth } from './api'

test('distinguishes missing database from connectivity', () => {
  for (const database of ['connected', 'not_configured']) {
    expect(parseHealth(200, {status: 'ok', database})).toBe(database)
  }
  expect(parseHealth(503, {status:'degraded', database:'unavailable'})).toBe('unavailable')
})

test('rejects invalid data and inconsistent HTTP status', () => {
  for (const data of [null, {}, 'html', {status:'ok', database:'unavailable'}]) {
    expect(() => parseHealth(200, data)).toThrow()
  }
  expect(() => parseHealth(503, {status:'ok', database:'connected'})).toThrow()
})
