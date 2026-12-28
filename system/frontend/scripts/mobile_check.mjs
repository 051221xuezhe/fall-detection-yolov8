import puppeteer from 'puppeteer-core'

const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const WIDTH = Number(process.env.WIDTH || 390)
const HEIGHT = Number(process.env.HEIGHT || 844)
const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: 'new',
  args: ['--no-sandbox', '--disable-gpu', '--hide-scrollbars', `--window-size=${WIDTH},${HEIGHT}`]
})
const page = await browser.newPage()
await page.setViewport({ width: WIDTH, height: HEIGHT, deviceScaleFactor: 1 })
const errors = []
page.on('pageerror', (error) => errors.push(`PAGEERROR ${error.message}`))
page.on('console', (message) => {
  if (message.type() === 'error') errors.push(`CONSOLE ${message.text()}`)
})

await page.goto('http://127.0.0.1:8000/#/login', { waitUntil: 'networkidle2', timeout: 60000 })
await page.waitForSelector('.login-btn')
await page.click('.login-btn')
await page.waitForFunction(() => location.hash.includes('/monitor'), { timeout: 20000 })
await new Promise((resolve) => setTimeout(resolve, 2500))

async function checkPage(name) {
  await page.evaluate(() => window.scrollTo(0, 0))
  await new Promise((resolve) => setTimeout(resolve, 600))
  const result = await page.evaluate(() => ({
    innerWidth: window.innerWidth,
    docWidth: document.documentElement.scrollWidth,
    bodyWidth: document.body.scrollWidth,
    horizontalScroll: document.documentElement.scrollWidth > window.innerWidth + 1
  }))
  console.log(name, JSON.stringify(result))
  return result
}

const pages = [
  ['monitor', '/monitor'],
  ['alarms', '/alarms'],
  ['records', '/records'],
  ['stats', '/stats'],
  ['settings', '/settings']
]
const results = []
for (const [name, path] of pages) {
  await page.evaluate((target) => { location.hash = `#${target}` }, path)
  await new Promise((resolve) => setTimeout(resolve, 1800))
  results.push({ name, ...(await checkPage(name)) })
}

// Alarm detail drawer on mobile
await page.evaluate(() => { location.hash = '#/alarms' })
await new Promise((resolve) => setTimeout(resolve, 1200))
const opened = await page.evaluate(() => {
  const media = document.querySelector('.alarm-card-media')
  if (!media) return false
  media.click()
  return true
})
if (opened) {
  await new Promise((resolve) => setTimeout(resolve, 1200))
  const drawer = await page.evaluate(() => {
    const el = document.querySelector('.el-drawer')
    const rect = el?.getBoundingClientRect()
    return {
      exists: Boolean(el),
      width: rect?.width || 0,
      viewport: window.innerWidth,
      overflow: document.documentElement.scrollWidth > window.innerWidth + 1
    }
  })
  console.log('alarmDrawer', JSON.stringify(drawer))
  results.push({ name: 'alarmDrawer', ...drawer, horizontalScroll: drawer.overflow })
  await page.keyboard.press('Escape')
  await new Promise((resolve) => setTimeout(resolve, 500))
}

// Camera dialog on settings
await page.evaluate(() => { location.hash = '#/settings' })
await new Promise((resolve) => setTimeout(resolve, 1500))
const dialogOpened = await page.evaluate(() => {
  const button = [...document.querySelectorAll('button')].find((item) => item.textContent.trim() === '配置')
  if (!button) return false
  button.click()
  return true
})
if (dialogOpened) {
  await new Promise((resolve) => setTimeout(resolve, 900))
  const dialog = await page.evaluate(() => {
    const el = document.querySelector('.el-dialog')
    const rect = el?.getBoundingClientRect()
    return {
      exists: Boolean(el),
      width: rect?.width || 0,
      viewport: window.innerWidth,
      overflow: document.documentElement.scrollWidth > window.innerWidth + 1
    }
  })
  console.log('settingsDialog', JSON.stringify(dialog))
  results.push({ name: 'settingsDialog', ...dialog, horizontalScroll: dialog.overflow })
}

console.log('errors', errors.length)
for (const error of errors.slice(0, 10)) console.log(error)
console.log('FAILED', results.filter((item) => item.horizontalScroll).length)
await browser.close()
