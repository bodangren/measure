// Throwaway helper for Task 1.5 (run 12526): the page height of the real-data preview
// at 390 px, and viewport-slice screenshots when the full-page capture fails.
const { chromium } = require('/home/daniebo/.nvm/versions/node/v24.19.0/lib/node_modules/@playwright/test')
const URL = 'file:///home/daniebo/.local/share/measure-board-private/preview-next-ready/preview.html?theme=light&debug=1'
const OUT = '/home/daniebo/.local/share/measure-board-private/shots-next-ready'
const run = async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 390, height: 900 } })
  await page.goto(URL)
  await page.waitForSelector('section.repo')
  const h = await page.evaluate(() => ({ scrollHeight: document.documentElement.scrollHeight, scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }))
  console.log('390', JSON.stringify(h))
  for (const [i, y] of [0, 900, 1800, 2700].entries()) {
    await page.evaluate((top) => window.scrollTo(0, top), y)
    try {
      await page.screenshot({ path: `${OUT}/real-390-light-open-slice${i}.png` })
      console.log('slice', i, 'ok')
    } catch (e) {
      console.log('slice', i, 'FAILED', String(e).split('\n')[0])
    }
  }
  try {
    await page.evaluate(() => window.scrollTo(0, 0))
    await page.screenshot({ path: `${OUT}/real-390-light-open.png`, fullPage: true, animations: 'disabled' })
    console.log('full ok')
  } catch (e) {
    console.log('full FAILED', String(e).split('\n')[0])
  }
  await browser.close()
}
run().catch((e) => {
  console.error(e)
  process.exit(1)
})
