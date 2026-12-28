import fs from 'fs'
import path from 'path'
import puppeteer from 'puppeteer-core'

const CHROME = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const OUT = path.resolve('../data/screens')
fs.mkdirSync(OUT, { recursive: true })

const browser = await puppeteer.launch({
  executablePath: CHROME,
  headless: 'new',
  args: ['--no-sandbox', '--disable-gpu', '--hide-scrollbars', '--window-size=1440,1000']
})
const page = await browser.newPage()
await page.setViewport({ width: 1440, height: 1000, deviceScaleFactor: 1 })

const problems = []
page.on('console', (message) => {
  if (message.type() === 'error') problems.push(`CONSOLE ${message.text()}`)
})
page.on('pageerror', (error) => problems.push(`PAGEERROR ${error.message}`))
page.on('requestfailed', (request) => problems.push(`REQFAIL ${request.url()} ${request.failure()?.errorText}`))

await page.goto('http://127.0.0.1:8000/#/login', { waitUntil: 'networkidle2', timeout: 60000 })
await page.waitForSelector('.login-btn')
await page.screenshot({ path: path.join(OUT, '00-login.png') })
await page.click('.login-btn')
await page.waitForFunction(() => location.hash.includes('/monitor'), { timeout: 20000 })
await new Promise((resolve) => setTimeout(resolve, 4000))
await page.screenshot({ path: path.join(OUT, '01-monitor.png') })

async function go(label, file, wait = 1800, fullPage = true) {
  await page.evaluate((text) => {
    const target = [...document.querySelectorAll('.nav-item')].find((el) => el.textContent.includes(text))
    target?.click()
  }, label)
  await new Promise((resolve) => setTimeout(resolve, wait))
  await page.screenshot({ path: path.join(OUT, file), fullPage })
}

await go('告警中心', '02-alarms.png', 1800, true)

// open the first alarm detail if there is one
const opened = await page.evaluate(() => {
  const card = document.querySelector('.alarm-card')
  if (!card) return false
  card.querySelector('.alarm-card-media')?.click()
  return true
})
if (opened) {
  await new Promise((resolve) => setTimeout(resolve, 1200))
  await page.screenshot({ path: path.join(OUT, '03-alarm-detail.png') })
  await page.keyboard.press('Escape')
  await new Promise((resolve) => setTimeout(resolve, 500))
}

await go('历史记录', '04-records.png', 1600, true)
await go('统计分析', '05-stats.png', 2200, true)
await go('系统设置', '06-settings.png', 1800, true)

// mobile viewport for responsive check
await page.setViewport({ width: 420, height: 900, deviceScaleFactor: 1 })
await go('实时监控', '07-mobile-monitor.png', 2000, false)

await browser.close()
fs.writeFileSync(path.join(OUT, 'console.txt'), problems.join('\n'), 'utf8')
console.log(`screens written to ${OUT}`)
console.log(`problems: ${problems.length}`)
for (const item of problems.slice(0, 20)) console.log(item)
