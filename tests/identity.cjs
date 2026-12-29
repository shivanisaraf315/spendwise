// Disposable Auth emulator only. Never forward test registrations to Firebase.
const {chromium} = require('playwright')
const {randomUUID} = require('node:crypto')
const assert = require('node:assert/strict')
const base = 'http://localhost:5173'
const emulator = 'http://127.0.0.1:9099'
const email = randomUUID()+'@example.com'
const password = randomUUID().replaceAll('-','').slice(0,8).replace(/[0-9]/g,'x')
let stage = 'startup'
async function code(type) {
  const res = await fetch(emulator+'/emulator/v1/projects/demo-spendwise/oobCodes')
  const data = await res.json()
  return data.oobCodes.filter(item => item.email === email && item.requestType === type).at(-1).oobCode
}
async function run(){
  const browser = await chromium.launch({channel:'chrome'})
  try {
    const page = await browser.newPage({viewport:{width:375,height:812}})
    page.setDefaultTimeout(12000)
    await page.route('**/*', async route => {
      const url = new URL(route.request().url())
      if (![base,emulator,'http://127.0.0.1:8001'].includes(url.origin)) return route.abort()
      if (url.pathname.endsWith('/identity/firebase.ts')) {
        const response = await route.fetch()
        const source = await response.text()
        const match = source.match(/from "([^"]*firebase_auth[^"]*)"/)
        if (!match) return route.abort()
        const body = source.replace('initializeApp(config.firebase)',"initializeApp({apiKey:'demo-only',projectId:'demo-spendwise',appId:'demo'})")
          .replaceAll('config.api',"'http://127.0.0.1:8001/api/v1'")
        if (!body.includes('demo-spendwise')) return route.abort()
        return route.fulfill({response,body:body+'\nimport {connectAuthEmulator} from "'+match[1]+'"; connectAuthEmulator(auth,"'+emulator+'",{disableWarnings:true});'})
      }
      return route.continue()
    })
    const btn = name => page.getByRole('button',{name,exact:true})
    const wait = path => page.waitForURL(base+path)
    async function credentials(secret){
      await page.getByLabel('Email address').fill(email)
      await page.locator('#password').fill(secret)
    }
    stage = 'protected redirect'
    await page.goto(base+'/profile')
    await wait('/login')
    await page.getByText('Create an account').click()
    stage = 'registration'
    await credentials(password)
    await btn('Create account').click()
    await wait('/verify')
    await page.reload()
    await btn('Resend email').click()
    await page.getByText('Verification email sent.').waitFor()
    stage = 'verify'
    const verify = await code('VERIFY_EMAIL')
    await page.goto(base+'/auth/action?mode=verifyEmail&oobCode='+encodeURIComponent(verify))
    await btn('Confirm email').click()
    await wait('/onboarding')
    console.log('Protected redirect, registration, tab reload, resend, verification passed')
    stage = 'draft'
    await page.getByLabel(/Liquid savings/).fill('123456.78')
    await page.getByLabel(/Monthly income/).fill('0')
    await page.getByLabel(/Display name/).fill('Draft')
    await page.getByText('₹1,23,456.78',{exact:true}).waitFor()
    await btn('Save draft').click()
    await page.getByText(/Draft saved/).waitFor()
    await page.reload()
    assert.equal(await page.getByLabel(/Liquid savings/).inputValue(),'123456.78')
    assert.equal(await page.getByLabel(/Monthly income/).inputValue(),'0.00')
    stage = 'draft sign-out and restore'
    await btn('Sign out').click()
    await wait('/login')
    await credentials(password)
    await btn('Sign in').click()
    await wait('/onboarding')
    assert.equal(await page.getByLabel(/Liquid savings/).inputValue(),'123456.78')
    assert.equal(await page.getByLabel(/Display name/).inputValue(),'Draft')
    await btn('Continue to dashboard').click()
    await wait('/dashboard')
    stage = 'profile'
    await page.getByRole('link',{name:'Profile', exact:true}).click()
    stage = 'edit'
    // Simulate a visible autofill value without an input event.
    await page.getByLabel(/Display name/).evaluate(node => {
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(node,'Synthetic')
    })
    await btn('Save profile').click()
    stage = 'save'
    await page.getByText('Profile saved.').waitFor()
    await page.getByLabel(/Monthly essentials/).fill('345.67')
    await btn('Save profile').click()
    await page.getByText('Profile saved.').waitFor()
    stage = 'restore'
    await page.reload()
    assert.equal(await page.getByLabel(/Display name/).inputValue(),'Synthetic')
    assert.equal(await page.getByLabel(/Monthly essentials/).inputValue(),'345.67')
    stage = 'logout'
    await btn('Sign out').click()
    await wait('/login')
    console.log('Draft restoration, completion, editing and logout passed')
    stage = 'duplicate'
    await page.goto(base+'/register')
    await credentials(password)
    await btn('Create account').click()
    await page.getByRole('alert').waitFor()
    stage = 'reset'
    await page.goto(base+'/forgot-password')
    await page.getByLabel('Email address').fill(email)
    await btn('Send reset link').click()
    await page.getByText(/If an account exists/).waitFor()
    const reset = await code('PASSWORD_RESET')
    const next = randomUUID().replaceAll('-','').slice(0,8).replace(/[a-f]/g,'5')
    await page.goto(base+'/auth/action?mode=resetPassword&oobCode='+encodeURIComponent(reset))
    await page.locator('#password').fill(next)
    await btn('Reset password').click()
    await wait('/login?reset=1')
    stage = 'login'
    await credentials(password)
    await btn('Sign in').click()
    await page.getByRole('alert').waitFor()
    await credentials(next)
    await btn('Sign in').click()
    await wait('/dashboard')
    await page.reload()
    await page.getByText('Welcome, Synthetic').waitFor()
    await page.getByRole('link',{name:'Profile',exact:true}).click()
    assert.equal(await page.getByLabel(/Display name/).inputValue(),'Synthetic')
    assert.equal(await page.getByLabel(/Liquid savings/).inputValue(),'123456.78')
    assert.equal(await page.getByLabel(/Monthly essentials/).inputValue(),'345.67')
    assert.equal(await page.getByLabel(/Monthly income/).inputValue(),'0.00')
    console.log('Duplicate, reset, invalid password, login and session restoration passed')
  } finally {await browser.close()}
}
run().catch(err=>{console.error('Failed stage',stage,err.name);process.exitCode=1})
