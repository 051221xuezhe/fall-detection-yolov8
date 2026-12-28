import puppeteer from 'puppeteer-core'

const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: 'new',
  args: ['--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--window-size=1440,1000']
})
const page = await browser.newPage()
await page.setViewport({ width: 1440, height: 1000 })
const errors = []
page.on('pageerror', (error) => errors.push(`PAGEERROR ${error.message}`))
page.on('console', (message) => {
  if (message.type() === 'error') errors.push(`CONSOLE ${message.text()}`)
})

const result = { steps: [], errors }
const log = (name, ok, detail = '') => {
  result.steps.push({ name, ok, detail })
  console.log(`${ok ? 'PASS' : 'FAIL'} ${name} ${detail}`)
}

async function clickText(text) {
  return page.evaluate((label) => {
    const button = [...document.querySelectorAll('button')].find(
      (item) => item.textContent.trim().includes(label) && item.offsetParent !== null
    )
    if (!button) return false
    button.click()
    return true
  }, text)
}

await page.goto('http://127.0.0.1:8000/#/login', { waitUntil: 'networkidle2', timeout: 60000 })
await page.click('.login-btn')
await page.waitForFunction(() => location.hash.includes('/monitor'), { timeout: 20000 })
await new Promise((resolve) => setTimeout(resolve, 3000))
log('login + monitor', true)

const videoOk = await page.evaluate(() => {
  const image = document.querySelector('.video-shell img')
  return Boolean(image && image.complete && image.naturalWidth > 0)
})
log('mjpeg stream renders', videoOk)

await page.evaluate(() => {
  const target = [...document.querySelectorAll('.nav-item')].find((el) => el.textContent.includes('告警中心'))
  target?.click()
})
await new Promise((resolve) => setTimeout(resolve, 1500))

const before = await page.evaluate(() => Number(document.querySelector('.summary-pill.danger strong')?.textContent || 0))
const hasCard = await page.evaluate(() => Boolean(document.querySelector('.alarm-card')))
log('alarm list loaded', hasCard, `pending=${before}`)

if (hasCard) {
  log('click ack', await clickText('接单'))
  await new Promise((resolve) => setTimeout(resolve, 1200))
  const hasArrive = await page.evaluate(() =>
    [...document.querySelectorAll('.alarm-card button')].some((b) => b.textContent.includes('到场'))
  )
  log('status -> accepted', hasArrive)

  log('click arrive', await clickText('到场'))
  await new Promise((resolve) => setTimeout(resolve, 1200))
  const hasClose = await page.evaluate(() =>
    [...document.querySelectorAll('.alarm-card button')].some((b) => b.textContent.includes('完成处置'))
  )
  log('status -> arrived', hasClose)

  log('open close dialog', await clickText('完成处置'))
  await new Promise((resolve) => setTimeout(resolve, 800))
  log('submit close', await clickText('确认关闭'))
  await new Promise((resolve) => setTimeout(resolve, 1500))

  const after = await page.evaluate(() => Number(document.querySelector('.summary-pill.danger strong')?.textContent || 0))
  log('pending decreased', after < before, `${before} -> ${after}`)
}

await page.evaluate(() => {
  const target = [...document.querySelectorAll('.nav-item')].find((el) => el.textContent.includes('历史记录'))
  target?.click()
})
await new Promise((resolve) => setTimeout(resolve, 1500))
const recordClosed = await page.evaluate(() => document.body.innerText.includes('已关闭'))
log('record shows closed alarm', recordClosed)

await browser.close()
result.ok = result.steps.every((step) => step.ok) && errors.length === 0
console.log(JSON.stringify(result, null, 2))
if (!result.ok) process.exitCode = 1
