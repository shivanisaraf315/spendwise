import { expect, test } from 'vitest'
import {accountLabel, amountValid, formatAmount, message, passwordValid, dateForZone, matchesSave, type Profile} from './model'

test('account uses saved name, provider name or email and derives initials', () => {
  expect(accountLabel('  Ali M Khan ', 'Other', 'x@example.com')).toEqual({name:'Ali M Khan', initials:'AK'})
  expect(accountLabel('', 'Riya', 'x@example.com')).toEqual({name:'Riya', initials:'R'})
  expect(accountLabel(' ', null, 'sample@example.com')).toEqual({name:'sample', initials:'S'})
})

test('only a matching committed revision can display save success', () => {
  const input: Profile = {
    display_name: 'Test', timezone: 'Asia/Kolkata', theme: 'light', currency: 'INR',
    as_of: '2026-01-01', income: '0', savings: '123.4', essential: null,
    discretionary: null, debt: null, reserve: null, completed: true, revision: 3,
  }
  const saved = {...input, income:'0.00', savings:'123.40', revision:4}
  expect(matchesSave(input, saved)).toBe(true)
  for (const changes of [{revision:3}, {income:null}, {savings:'123.41'}, {display_name:''}, {completed:false}]) {
    expect(matchesSave(input, {...saved,...changes})).toBe(false)
  }
})

test('missing and zero are distinct and large INR amounts stay exact', () => {
  expect(formatAmount(null)).toBe('Unknown')
  expect(formatAmount('0')).toBe('₹0.00')
  expect(formatAmount('12345678901234.56')).toBe('₹1,23,45,67,89,01,234.56')
  for (const input of ['-1','1.233','2e3','NaN']) expect(amountValid(input)).toBe(false)
})

test('date uses profile timezone and ISO storage', () => {
  expect(dateForZone('Asia/Kolkata')).toMatch(/^\d{4}-\d{2}-\d{2}$/)
})

test('password limits and duplicate registration recovery', () => {
  expect(passwordValid('a'.repeat(7))).toBe(false)
  for (const character of ['a', 'A', '1', '!']) {
    expect(passwordValid(character.repeat(8))).toBe(true)
    expect(passwordValid(character.repeat(128))).toBe(true)
  }
  expect(passwordValid('a'.repeat(129))).toBe(false)
  expect(message({code:'auth/email-already-in-use'})).toContain('already registered')
  expect(message({code:'auth/account-exists-with-different-credential'})).toContain('link Google')
  expect(message({code:'auth/user-token-expired'})).toContain('expired')
  expect(message(new Error('private'))).not.toContain('private')
})
