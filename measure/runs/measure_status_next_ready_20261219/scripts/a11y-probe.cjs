// Throwaway helper for Task 1.5 (run 12526): the accessibility snapshot of the
// monorepo section header and the heading name that a screen reader reads.
// Usage: node a11y-probe.cjs <invented|real> <out-file>
const fs = require('node:fs')
const { chromium } = require('/home/daniebo/.nvm/versions/node/v24.19.0/lib/node_modules/@playwright/test')
const [, , which, outFile] = process.argv
const PAGES = {
  invented: 'file:///home/daniebo/Desktop/measure/extensions/measure-status/preview/preview.html?theme=light',
  real: 'file:///home/daniebo/.local/share/measure-board-private/preview-next-ready/preview.html?theme=light',
}
const run = async () => {
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 390, height: 900 } })
  await page.goto(PAGES[which])
  await page.waitForSelector('section.repo')
  const section = page.locator('section.repo[data-repo="reading-advantage-monorepo"]')
  const head = section.locator('h2.repo-head')
  const snap = await head.ariaSnapshot()
  const info = await page.evaluate(() => {
    const h2 = document.querySelector('section.repo[data-repo="reading-advantage-monorepo"] h2.repo-head')
    const span = h2.querySelector('.next-ready')
    return {
      h2Children: [...h2.children].map((c) => `${c.tagName.toLowerCase()}.${c.className}`),
      spanTag: span.tagName,
      spanTabIndex: span.tabIndex,
      spanRole: span.getAttribute('role'),
      spanAriaHidden: span.getAttribute('aria-hidden'),
      toggleAriaExpanded: h2.querySelector('.repo-toggle').getAttribute('aria-expanded'),
    }
  })
  const text = `ARIA snapshot of the monorepo section header (${which}, 390 px):\n${snap}\n\nDOM facts:\n${JSON.stringify(info, null, 2)}\n`
  fs.writeFileSync(outFile, text)
  console.log(text.length, 'bytes written')
  await browser.close()
}
run().catch((e) => {
  console.error(e)
  process.exit(1)
})
