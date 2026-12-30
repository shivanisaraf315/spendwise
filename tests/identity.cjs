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
      // Firebase uses Google's public iframe helper even for its local OAuth popup.
      if (url.origin === 'https://apis.google.com' && route.request().resourceType() === 'script'
          && route.request().method() === 'GET') return route.continue()
      if (![base,emulator,'http://127.0.0.1:8001'].includes(url.origin)) return route.abort()
      if (url.pathname.endsWith('/identity/firebase.ts')) {
        const response = await route.fetch()
        const source = await response.text()
        const match = source.match(/from "([^"]*firebase_auth[^"]*)"/)
        if (!match) return route.abort()
        const body = source.replace('initializeApp(config.firebase)',"initializeApp({apiKey:'demo-only',projectId:'demo-spendwise',authDomain:'demo-spendwise.firebaseapp.com',appId:'demo'})")
          .replaceAll('config.api',"'http://127.0.0.1:8001/api/v1'")
        if (!body.includes('demo-spendwise')) return route.abort()
        return route.fulfill({response,body:body+'\nimport {connectAuthEmulator} from "'+match[1]+'"; connectAuthEmulator(auth,"'+emulator+'",{disableWarnings:true});'})
      }
      return route.continue()
    })
    const btn = name => page.getByRole('button',{name,exact:true})
    const avatar = page.getByRole('button',{name:/^Account menu for /})
    const menu = page.getByRole('group',{name:'Account options'})
    async function account(action) {
      await avatar.click()
      await menu.getByText(action, {exact:true}).click()
    }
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
    await account('Sign out')
    await wait('/login')
    await credentials(password)
    await btn('Sign in').click()
    await wait('/onboarding')
    assert.equal(await page.getByLabel(/Liquid savings/).inputValue(),'123456.78')
    assert.equal(await page.getByLabel(/Display name/).inputValue(),'Draft')
    await btn('Continue to dashboard').click()
    await wait('/dashboard')
    stage = 'financial core'
    page.on('response', response=>{
      if(response.url().includes('/api/v1/') && response.status()>=400)
        console.log('API failure',response.status())
    })
    await page.goto(base+'/accounts')
    const dialog = page.getByRole('dialog')
    const field = label => dialog.getByLabel(label,{exact:true})
    const checkLayout = async (path) => {
      for (const width of [375,768,1440]) {
        await page.setViewportSize({width,height:812})
        for (let mode=0; mode<2; mode++) {
          assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
          const add = btn('Add transaction').first()
          assert(await add.isVisible())
          const menu = width<768 ? page.locator('dialog[aria-label="Navigation"]') : page.locator('aside')
          if(width<768) await btn('Open navigation').click()
          const active = menu.locator('nav a[aria-current="page"]')
          assert.equal(await active.count(),1)
          assert.equal(await active.getAttribute('href'),path)
          const colors = await menu.locator('nav a').evaluateAll(links=>links.map(a=>getComputedStyle(a).backgroundColor))
          assert.equal(colors.filter(color=>color!=='rgba(0, 0, 0, 0)').length,1)
          if(width<768) await btn('Close navigation').click()
          const theme = page.getByRole('button',{name:/Use (light|dark) theme/})
          const previous = await theme.getAttribute('aria-label')
          await theme.click()
          assert.notEqual(await theme.getAttribute('aria-label'),previous)
        }
      }
      await page.setViewportSize({width:375,height:812})
    }
    const save = async () => {
      await btn('Save').click()
      await dialog.waitFor({state:'hidden'})
    }
    await btn('Add account').click()
    stage = 'account form'
    await field('Name').fill('Synthetic cash')
    await field('Opening balance (₹)').fill('150.00')
    await field('Balance at close of day').fill('2025-01-01')
    await save()
    stage = 'account balance'
    await page.getByText('₹150.00',{exact:true}).waitFor()
    await page.getByText('Account created.').waitFor()
    await btn('Edit').click()
    assert.equal(await field('Name').inputValue(),'Synthetic cash')
    assert.equal(await field('Opening balance (₹)').inputValue(),'150.00')
    assert.equal(await field('Balance at close of day').inputValue(),'2025-01-01')
    assert.equal(await dialog.getByRole('combobox',{name:'Type'}).inputValue(),'bank')
    await field('Name').fill('Synthetic bank')
    await save()
    await page.getByText('Synthetic bank').waitFor()
    await page.getByText('Account updated.').waitFor()
    await btn('Add transaction').click()
    assert.equal(await dialog.locator('select').nth(1).locator('option:checked').innerText(),'Synthetic bank')
    await btn('Cancel').click()
    stage = 'wallet'
    await btn('Add account').click()
    await dialog.getByRole('combobox',{name:'Type'}).selectOption('wallet')
    await field('Name').fill('Synthetic wallet')
    await field('Opening balance (₹)').fill('0')
    await field('Balance at close of day').fill('2025-01-01')
    await save()
    await page.getByText('Synthetic wallet').waitFor()
    stage = 'accounts layout'
    await checkLayout('/accounts')
    await page.goto(base+'/transactions')
    await btn('Add transaction').waitFor()
    stage = 'transactions layout'
    await checkLayout('/transactions')
    stage = 'transfer'
    await btn('Add transaction').click()
    await dialog.getByRole('combobox',{name:'Type'}).selectOption('transfer')
    await dialog.getByRole('combobox',{name:'From'}).selectOption({label:'Synthetic bank'})
    await dialog.getByRole('combobox',{name:'To',exact:true}).selectOption({label:'Synthetic wallet'})
    await field('Amount (₹)').fill('10')
    await save()
    await page.locator('article').getByText(/Synthetic wallet/).waitFor()
    await page.getByText('Transfer recorded.').waitFor()
    await btn('Delete').click()
    await btn('Confirm').click()
    await page.getByText('No transactions to show.').waitFor()
    await page.getByText('Transfer deleted.').waitFor()
    stage = 'custom category'
    await page.locator('summary').getByText('Categories').click()
    await btn('Add category').click()
    await field('Name').fill('Synthetic category')
    await dialog.getByRole('combobox',{name:'Spending class'}).selectOption('essential')
    await save()
    await page.getByText(/Synthetic category · expense/).waitFor()
    stage = 'expense'
    await btn('Add transaction').click()
    await dialog.getByRole('combobox',{name:'Account'}).selectOption({label:'Synthetic bank'})
    await dialog.getByRole('combobox',{name:'Category'}).selectOption({label:'Synthetic category'})
    await field('Amount (₹)').fill('20.25')
    await field('Description').fill('Synthetic purchase')
    await save()
    await btn('Refund').click()
    stage = 'refund'
    await field('Amount (₹)').fill('5')
    await save()
    await page.reload()
    stage = 'reload totals'
    await page.getByText('₹15.25',{exact:true}).waitFor()
    stage = 'temporary income'
    await btn('Add transaction').click()
    await dialog.getByRole('combobox',{name:'Type'}).selectOption('income')
    await dialog.getByRole('combobox',{name:'Account'}).selectOption({label:'Synthetic bank'})
    await field('Amount (₹)').fill('35.25')
    await field('Description').fill('Temporary income')
    await save()
    const income = page.locator('article').filter({hasText:'Temporary income'})
    await income.getByText('Edit').click()
    await field('Amount (₹)').fill('40.25')
    await save()
    await income.getByText(/40.25/).waitFor()
    await income.getByText('Delete').click()
    await btn('Confirm').click()
    await income.waitFor({state:'detached'})
    for(const width of [375,768,1440,375]){
      await page.setViewportSize({width,height:812})
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    }
    stage = 'CSV mapping'
    await page.goto(base+'/imports')
    const [sample] = await Promise.all([page.waitForEvent('download'),btn('Synthetic sample CSV').click()])
    assert.equal(sample.suggestedFilename(),'spendwise-synthetic.csv')
    await page.getByRole('combobox',{name:'Destination account'}).selectOption({label:'Synthetic wallet'})
    const csvDate = new Intl.DateTimeFormat('sv-SE',{timeZone:'Asia/Kolkata'}).format(new Date())
    const history = [22000,31000,19800,27500,24400].flatMap((amount,i)=>{
      const [year,month]=csvDate.split('-').map(Number)
      const date=new Date(Date.UTC(year,month-2-i,15)).toISOString().slice(0,10)
      return [date+',Synthetic rent,-'+amount+',Housing',date+',Synthetic salary,'+(61000-800*i)+',Salary']
    })
    const csvData = ['Date,Description,Amount,Category',csvDate+',Synthetic salary,62000,Salary',
      csvDate+',Synthetic groceries,-3420,Food',csvDate+',Synthetic commute,-1250,Transport',
      csvDate+',Synthetic rent,-16500,Housing',csvDate+',Synthetic purchase,invalid,Shopping',
      csvDate+',Synthetic rent,-16500,Housing',...history].join('\n')
    const upload = () => page.locator('input[type=file]').setInputFiles({name:'synthetic.csv',mimeType:'text/csv',buffer:Buffer.from(csvData)})
    await upload()
    await page.getByRole('combobox',{name:'Amount convention'}).selectOption('signed')
    await btn('Preview transactions').click()
    stage = 'CSV review'
    await page.getByText('Possible duplicate',{exact:true}).waitFor()
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
    assert(await page.getByLabel('Include row 6').isDisabled())
    await page.getByLabel('amount row 6').fill('-2100')
    await btn('Recheck rows').click()
    await page.getByText(/16 rows · 0 invalid/).waitFor()
    await page.getByLabel('Include row 2').check()
    for (const number of [9,11,13,15,17]) await page.getByLabel('Include row '+number,{exact:true}).check()
    await btn('Continue to confirmation').click()
    await btn('Confirm import of 15').click()
    await page.getByText(/Imported 15 of 16/).waitFor()
    await upload()
    await page.getByText(/Already imported/).waitFor()
    stage='retry skipped duplicate'
    await btn('Retry skipped rows').click()
    await page.getByRole('combobox',{name:'Amount convention'}).selectOption('signed')
    await btn('Preview transactions').click()
    await page.getByText(/1 row · 0 invalid/).waitFor()
    assert(await page.getByLabel('Include row 7').isEnabled())
    assert.equal(await page.locator('input[type=checkbox]').count(),1)
    stage = 'dashboard figures'
    await page.goto(base+'/dashboard')
    await page.locator('.metrics').getByText('₹23,285.25',{exact:true}).waitFor()
    await page.getByText('Net expenses rose by ₹1,285.25 versus the prior period.',{exact:true}).waitFor()
    await page.getByText('Economic surplus fell by ₹285.25 versus the prior period.',{exact:true}).waitFor()
    assert.equal(await page.getByText('Service status',{exact:true}).filter({visible:true}).count(),0)
    const capture = async (name,width) => {
      await page.setViewportSize({width,height:900})
      await page.locator('.chart .main-svg').first().waitFor({timeout:30000})
      await page.waitForTimeout(600)
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
      if(process.env.CAPTURE_PHASE4)await page.screenshot({path:'../.cache/'+name+'.png',fullPage:true,animations:'disabled'})
    }
    stage='dashboard chart'
    await capture('dashboard-mobile',375)
    await capture('dashboard-desktop',1440)
    await page.getByRole('button',{name:/Use (light|dark) theme/}).click()
    await capture('dashboard-alt',1440)
    await page.getByText('Explore analytics →').click()
    stage = 'analytics filters'
    await page.getByRole('combobox',{name:'Period'}).selectOption('six')
    await page.locator('.metrics').getByText('₹1,47,985.25',{exact:true}).waitFor()
    await page.locator('.insights .item').filter({hasText:/essential/i}).getByText('₹15.25',{exact:true}).waitFor()
    await capture('analytics-desktop',1440)
    await capture('analytics-tablet',768)
    await capture('analytics-mobile',375)
    assert.equal(await page.locator('.chart .js-plotly-plot').count(),6)
    await page.getByRole('combobox',{name:'Category'}).selectOption({label:'Food · expense'})
    await page.locator('.metrics article').filter({hasText:'Net expenses'}).getByText('₹3,420.00',{exact:true}).waitFor()
    assert.equal(await page.locator('.metrics').getByText('₹3,420.00',{exact:true}).count(),3)
    await page.locator('.chart').first().locator('summary').click()
    await page.locator('.chart').first().getByRole('link',{name:'₹3,420.00',exact:true}).click()
    await page.locator('article').getByText('Synthetic groceries').waitFor()
    assert(page.url().includes('category='))
    stage='split statement and unknown categories'
    await page.goto(base+'/imports')
    await page.getByRole('combobox',{name:'Destination account'}).selectOption({label:'Synthetic wallet'})
    const split=['Date,Description,Debit,Credit,Category',csvDate+',Synthetic tea,32,,Food',csvDate+',Synthetic library,55,,Books',csvDate+',Synthetic paperback,100,,Books',csvDate+',Synthetic stationery,invalid,,Shopping'].join('\n')
    await page.locator('input[type=file]').setInputFiles({name:'split.csv',mimeType:'text/csv',buffer:Buffer.from(split)})
    await btn('Preview transactions').click()
    await page.getByText(/4 rows · 3 invalid/).waitFor()
    const csvShot=async(name,width)=>{
      await page.setViewportSize({width,height:920})
      await page.evaluate(()=>window.scrollTo(0,0))
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
      if(process.env.CAPTURE_PHASE4)await page.screenshot({path:'../.cache/'+name+'.png',fullPage:true,animations:'disabled'})
    }
    await csvShot('import-mobile',375)
    await csvShot('import-review',1440)
    await page.getByLabel('category row 3').fill('Reading')
    await btn('Apply to all 2 “Books” rows').click()
    await btn('Create expense category “Reading” now').first().click()
    await page.getByText(/4 rows · 1 invalid/).waitFor()
    await btn('Continue to confirmation').click()
    await csvShot('import-confirm',1440)
    await btn('Confirm import of 3').click()
    await page.getByText(/Imported 3 of 4/).waitFor()
    await btn('Retry skipped rows').click()
    await btn('Preview transactions').click()
    await page.getByLabel('debit row 5').fill('45')
    await btn('Recheck rows').click()
    await page.getByText(/1 row · 0 invalid/).waitFor()
    await btn('Continue to confirmation').click()
    await btn('Confirm import of 1').click()
    await page.getByText(/Imported 1 of 1/).waitFor()
    stage='retry persistence'
    await page.getByText('4 of 4 imported',{exact:true}).waitFor()
    await page.reload()
    await page.getByText('4 of 4 imported',{exact:true}).waitFor()
    await page.getByRole('button',{name:/Use (light|dark) theme/}).click()
    await csvShot('import-upload',768)
    await page.getByRole('button',{name:/Use (light|dark) theme/}).click()
    await page.setViewportSize({width:375,height:900})
    console.log('CSV correction, confirmation, duplicate retry, financial dashboard, themes, chart data and drill-down passed')
    await page.goto(base+'/dashboard')
    stage = 'profile'
    await page.getByRole('heading',{name:/Good .+, Draft/}).waitFor()
    await avatar.focus()
    await avatar.press('ArrowDown')
    stage = 'account keyboard'
    await menu.getByText(email,{exact:true}).waitFor()
    await menu.getByText('Email verified').waitFor()
    assert.equal(await avatar.innerText(),'D')
    assert(await menu.getByText('My Profile').evaluate(el => el === document.activeElement))
    await page.keyboard.press('End')
    await page.waitForSelector('#account-options button:focus')
    assert(await btn('Sign out').evaluate(el => el === document.activeElement))
    await page.keyboard.press('Escape')
    assert(await avatar.evaluate(el => el === document.activeElement))
    stage = 'profile navigation'
    await account('My Profile')
    assert.equal(await page.getByText('Sign-in methods').count(),0)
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
    stage = 'account menu'
    assert.equal(await avatar.innerText(),'S')
    for (const width of [320,820,1440]) {
      await page.setViewportSize({width,height:800})
      await avatar.click()
      const box = await menu.boundingBox()
      assert(box && box.x >= 0 && box.x + box.width <= width)
      await page.mouse.click(1,1)
      await menu.waitFor({state:'hidden'})
    }
    await account('Settings')
    await btn('Dark').click()
    assert.equal(await btn('Dark').getAttribute('aria-pressed'),'true')
    await account('Account & Security')
    await btn('Link Google account').waitFor()
    await btn('Send password reset email').click()
    await page.getByText(/Password reset email requested/).waitFor()
    assert(await code('PASSWORD_RESET'))
    console.log('Account menu, verification badge, keyboard, responsive layout, theme and security reset passed')
    stage = 'logout'
    await account('Sign out')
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
    await page.getByRole('heading',{name:/Good .+, Synthetic/}).waitFor()
    await page.goto(base+'/accounts')
    await page.getByText('₹134.75',{exact:true}).waitFor()
    await page.locator('article').filter({hasText:'Synthetic wallet'}).getByText('Archive').click()
    await btn('Confirm').click()
    await page.getByText(/wallet · Archived/).waitFor()
    console.log('Ledger CRUD, transfer, custom category, refund, archive and session restoration passed')
    await page.goto(base+'/dashboard')
    await page.getByRole('heading',{name:/Good .+, Synthetic/}).waitFor()
    await account('My Profile')
    assert.equal(await page.getByLabel(/Display name/).inputValue(),'Synthetic')
    assert.equal(await page.getByLabel(/Liquid savings/).inputValue(),'123456.78')
    assert.equal(await page.getByLabel(/Monthly essentials/).inputValue(),'345.67')
    assert.equal(await page.getByLabel(/Monthly income/).inputValue(),'0.00')
    console.log('Duplicate, reset, invalid password, login and session restoration passed')
    stage = 'Google provider linking'
    await account('Account & Security')
    await page.getByRole('heading',{name:'Sign-in methods'}).waitFor()
    stage = 'Google popup'
    const [popup] = await Promise.all([page.context().waitForEvent('page',{timeout:12000}), btn('Link Google account').click()])
    stage = 'Google emulator hostname'
    await popup.waitForURL(url => url.origin === emulator)
    stage = 'Google emulator account'
    await popup.getByText('Add new account').click()
    stage = 'Google emulator generate'
    await popup.getByText('Auto-generate user information').click()
    stage = 'Google emulator sign-in'
    await popup.locator('#sign-in').click()
    stage = 'Google link acknowledgement'
    await page.getByText('Google sign-in linked.').waitFor()
    stage = 'Google link after reload'
    await page.reload()
    await page.getByText('Connected',{exact:true}).nth(1).waitFor()
    assert.equal(await btn('Link Google account').count(),0)
    console.log('Emulated Google linking and connected providers after reload passed')
  } finally {await browser.close()}
}
run().catch(err=>{console.error('Failed stage',stage,err.name,err.stack.split('\n').find(line=>line.includes('identity.cjs:')));process.exitCode=1})
