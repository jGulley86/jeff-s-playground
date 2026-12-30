// Phone-screen-sized crops of each section, so a person can read them (the full-page shots are very tall).
//   node ui_crops.js <outDir> <name>=<url> ...
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [outDir, ...targets] = process.argv.slice(2);
  const browser = await chromium.launch();
  for (const target of targets) {
    const name = target.slice(0, target.indexOf('=')), url = target.slice(target.indexOf('=') + 1);
    for (const scheme of ['light', 'dark']) {
      const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, colorScheme: scheme });
      const page = await context.newPage();
      await page.goto(url, { waitUntil: 'networkidle' });
      await page.waitForSelector('html[data-ready="true"]');
      for (const id of ['top', 'company', 'offplan', 'focus', 'quality']) {
        if (id !== 'top') await page.evaluate((i) => document.getElementById(i).scrollIntoView(), id);
        await page.screenshot({ path: path.join(outDir, `crop_${name}_${scheme}_${id}.png`) });
      }
      await context.close();
    }
  }
  await browser.close();
})().catch((e) => { console.error('COULD NOT RUN: ' + e); process.exit(2); });
