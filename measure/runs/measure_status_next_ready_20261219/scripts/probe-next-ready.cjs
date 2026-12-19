// Throwaway browser probe for Task 1.5 (UX browser review, run 12526).
// Usage: node probe-next-ready.cjs <invented|real|states> <theme> <out-dir> [expected-line-file]
// It loads the page at 390, 980, and 1280 px and checks the `Next ready:` line.
// It prints one JSON object. It saves the closed-section screenshots and the header clips.
const fs = require('node:fs')
const path = require('node:path')
const { chromium } = require('/home/daniebo/.nvm/versions/node/v24.19.0/lib/node_modules/@playwright/test')

// Usage: node probe-next-ready.cjs <invented|real|states> <theme> <out-dir> <json-out> [expected-line-file]
const [, , which, theme = 'light', outDir, jsonOut, expectedFile] = process.argv
const PAGES = {
  invented: 'file:///home/daniebo/Desktop/measure/extensions/measure-status/preview/preview.html',
  real: 'file:///home/daniebo/.local/share/measure-board-private/preview-next-ready/preview.html',
  states: 'file:///home/daniebo/.local/share/measure-board-private/preview-next-ready/states.html',
}
const WIDTHS = [390, 980, 1280]
const expected = expectedFile ? fs.readFileSync(expectedFile, 'utf8').replace(/\n$/, '') : null

const lum = (rgb) => {
  const f = (c) => {
    const s = c / 255
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4)
  }
  return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2])
}
const ratio = (a, b) => {
  const la = lum(a)
  const lb = lum(b)
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05)
}

const inspect = () => {
  const parse = (c) => {
    const m = c.match(/rgba?\(([^)]+)\)/)
    if (!m) return null
    const p = m[1].split(',').map((x) => parseFloat(x))
    return { rgb: p.slice(0, 3), alpha: p.length > 3 ? p[3] : 1 }
  }
  const bgOf = (el) => {
    for (let e = el; e; e = e.parentElement) {
      const c = parse(getComputedStyle(e).backgroundColor)
      if (c && c.alpha > 0.99) return c.rgb
    }
    return [255, 255, 255]
  }
  const doc = document.documentElement
  const out = {
    innerWidth: window.innerWidth,
    docScrollWidth: doc.scrollWidth,
    bodyScrollWidth: document.body.scrollWidth,
    sections: [],
  }
  for (const section of document.querySelectorAll('section.repo')) {
    const toggle = section.querySelector('.repo-toggle')
    const next = section.querySelector('.next-ready')
    const h2 = section.querySelector('h2.repo-head')
    const sRect = section.getBoundingClientRect()
    const row = {
      repo: section.getAttribute('data-repo'),
      expanded: toggle ? toggle.getAttribute('aria-expanded') : null,
      boardHidden: section.querySelector('.board') ? section.querySelector('.board').hasAttribute('hidden') : null,
      hasLine: next !== null,
      lineText: next ? next.textContent : null,
      sectionRight: sRect.right,
      sectionLeft: sRect.left,
    }
    if (next) {
      const r = next.getBoundingClientRect()
      const t = toggle.getBoundingClientRect()
      const cs = getComputedStyle(next)
      const lh = parseFloat(cs.lineHeight) || parseFloat(cs.fontSize) * 1.2
      const color = parse(cs.color)
      const bg = bgOf(next)
      row.line = {
        tag: next.tagName,
        top: r.top,
        bottom: r.bottom,
        left: r.left,
        right: r.right,
        width: r.width,
        height: r.height,
        toggleBottom: t.bottom,
        toggleRight: t.right,
        h2Bottom: h2.getBoundingClientRect().bottom,
        scrollWidth: next.scrollWidth,
        clientWidth: next.clientWidth,
        lines: Math.round((r.height - parseFloat(cs.paddingTop) - parseFloat(cs.paddingBottom)) / lh),
        fontSize: cs.fontSize,
        color: cs.color,
        bg: 'rgb(' + bg.join(',') + ')',
        colorRgb: color.rgb,
        bgRgb: bg,
        overflowWrap: cs.overflowWrap,
        focusableInside: next.querySelectorAll('a,button,input,textarea,select,[tabindex]').length,
        ownTabindex: next.getAttribute('tabindex'),
        role: next.getAttribute('role'),
        insideSectionRight: r.right <= sRect.right + 0.5,
        insideSectionLeft: r.left >= sRect.left - 0.5,
        belowToggle: r.top >= t.bottom - 0.5,
      }
    }
    out.sections.push(row)
  }
  return out
}

const run = async () => {
  const browser = await chromium.launch()
  const results = { which, theme, widths: {} }
  for (const width of WIDTHS) {
    const ctx = await browser.newContext({ viewport: { width, height: 900 } })
    const page = await ctx.newPage()
    const query = which === 'states' ? `?theme=${theme}` : `?theme=${theme}&debug=1`
    await page.goto(PAGES[which] + query)
    await page.waitForSelector('section.repo')
    const entry = { initial: await page.evaluate(inspect) }
    // Default state: sections open as the page sets them. Record the debug line.
    entry.debugLine = await page.evaluate(() => (document.querySelector('#debug') || {}).textContent || null)
    // Contrast of the line colour on its background.
    for (const s of entry.initial.sections) {
      if (s.line) {
        s.line.contrast = Math.round(ratio(s.line.colorRgb, s.line.bgRgb) * 100) / 100
        delete s.line.colorRgb
        delete s.line.bgRgb
      }
    }
    // Focus order: Tab through the first 12 stops. The line must never take focus.
    await page.mouse.click(1, 1)
    const stops = []
    for (let i = 0; i < 12; i += 1) {
      await page.keyboard.press('Tab')
      stops.push(
        await page.evaluate(() => {
          const a = document.activeElement
          if (!a || a === document.body) return 'body'
          const section = a.closest('section.repo')
          return `${a.tagName.toLowerCase()}.${(a.className || '').toString().split(' ')[0]}${a.closest('.next-ready') ? ' IN-NEXT-READY' : ''}${section ? ' @' + section.getAttribute('data-repo').slice(0, 20) : ''}`
        }),
      )
    }
    entry.tabStops = stops
    // Close every open section by clicking its toggle, then inspect and screenshot.
    const closed = await page.evaluate(() => {
      const toggles = [...document.querySelectorAll('.repo-toggle[aria-expanded="true"]')]
      return toggles.length
    })
    entry.openSectionsBeforeClose = closed
    for (let i = 0; i < closed + 2; i += 1) {
      const t = await page.$('.repo-toggle[aria-expanded="true"]')
      if (!t) break
      await t.click()
    }
    entry.closed = await page.evaluate(inspect)
    for (const s of entry.closed.sections) if (s.line) { delete s.line.colorRgb; delete s.line.bgRgb }
    if (outDir) {
      fs.mkdirSync(outDir, { recursive: true })
      await page.screenshot({ path: path.join(outDir, `${which}-${width}-${theme}-closed.png`), fullPage: true })
      const first = await page.$('section.repo')
      if (first) await first.screenshot({ path: path.join(outDir, `${which}-${width}-${theme}-header-closed.png`) })
    }
    // Re-open the first section with a line and clip its header for a close look.
    const monorepo = await page.$('section.repo[data-repo="reading-advantage-monorepo"] .repo-toggle')
    if (monorepo) {
      await monorepo.click()
      entry.reopened = await page.evaluate(inspect)
      for (const s of entry.reopened.sections) if (s.line) { delete s.line.colorRgb; delete s.line.bgRgb }
      if (outDir) {
        const sec = await page.$('section.repo[data-repo="reading-advantage-monorepo"]')
        const head = await sec.$('h2.repo-head')
        await head.screenshot({ path: path.join(outDir, `${which}-${width}-${theme}-header-open.png`) })
      }
    }
    if (expected !== null) {
      const sec = (entry.reopened || entry.closed).sections.find((s) => s.repo === 'reading-advantage-monorepo')
      entry.equalsExpected = sec ? sec.lineText === expected : null
    }
    results.widths[width] = entry
    await ctx.close()
  }
  await browser.close()
  const text = JSON.stringify(results, null, 1)
  if (jsonOut) fs.writeFileSync(jsonOut, text)
  else console.log(text)
}
run().catch((e) => {
  console.error(e)
  process.exit(1)
})
