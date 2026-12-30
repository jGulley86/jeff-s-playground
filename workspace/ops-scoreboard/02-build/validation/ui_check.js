// UI render check for the scoreboard. Run by the builder and re-runnable by the verifier:
//   node ui_check.js <outDir> <name>=<url> [<name>=<url> ...]
// Uses the preinstalled Playwright + Chromium. Loads each URL at phone and desktop width, in
// light and dark, and records: console errors, page errors, failed requests, any request to a
// host other than 127.0.0.1, horizontal overflow, and what rendered. Saves full-page screenshots.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const VIEWPORTS = { phone: { width: 390, height: 844 }, desktop: { width: 1280, height: 900 } };

(async () => {
  const [outDir, ...targets] = process.argv.slice(2);
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  const results = [];
  for (const target of targets) {
    const [name, url] = [target.slice(0, target.indexOf('=')), target.slice(target.indexOf('=') + 1)];
    for (const [vpName, viewport] of Object.entries(VIEWPORTS)) {
      for (const scheme of ['light', 'dark']) {
        const context = await browser.newContext({ viewport, deviceScaleFactor: 1, colorScheme: scheme });
        const page = await context.newPage();
        const consoleErrors = [], pageErrors = [], failed = [], external = [], requests = [];
        page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') consoleErrors.push(m.type() + ': ' + m.text()); });
        page.on('pageerror', (e) => pageErrors.push(String(e)));
        page.on('requestfailed', (r) => failed.push(r.url()));
        page.on('request', (r) => { requests.push(r.url()); if (new URL(r.url()).hostname !== '127.0.0.1') external.push(r.url()); });
        page.on('response', (r) => { if (r.status() >= 400) failed.push(r.status() + ' ' + r.url()); });
        await page.goto(url, { waitUntil: 'networkidle' });
        await page.waitForSelector('html[data-ready="true"]', { timeout: 10000 });
        const facts = await page.evaluate(() => {
          const q = (s) => Array.from(document.querySelectorAll(s));
          const txt = (n) => n.textContent.replace(/\s+/g, ' ').trim();
          const offenders = q('body *').filter((n) => n.getBoundingClientRect().right > window.innerWidth + 1).length;
          return {
            scrollWidth: document.scrollingElement.scrollWidth,
            innerWidth: window.innerWidth,
            elementsPastRightEdge: offenders,
            tiles: q('#tiles .tile').map((t) => ({
              team: t.getAttribute('data-team'), worst: t.getAttribute('data-status'),
              components: q('#' + t.parentNode.id + ' [data-team="' + t.getAttribute('data-team') + '"] > .metric').map((m) => ({
                id: m.getAttribute('data-metric'), value: txt(m.querySelector('.value')), status: txt(m.querySelector('.chip')),
                hasTarget: /Target/.test(txt(m.querySelector('.metric-meta'))), hasAsOf: /As of/.test(txt(m.querySelector('.metric-meta'))),
                hasTrend: !!m.querySelector('.trend') })),
              supporting: t.querySelectorAll('.drill .metric').length })),
            statusWordsOnPage: Array.from(new Set(q('.chip').map(txt))).sort(),
            companyCells: q('#company-strip .strip > .card').map((c) => txt(c.querySelector('.metric-name')) + ' = ' + txt(c.querySelector('.value')) + ' [' + txt(c.querySelector('.chip')) + ']'),
            offPlanCards: q('#offplan-list [data-offplan]').length,
            offPlanText: txt(document.querySelector('#offplan-list')).slice(0, 260),
            focusItems: q('#focus-note .focus-item').map((i) => i.getAttribute('data-rule')),
            focusTags: Array.from(new Set(q('#focus-note .tag').map(txt))),
            dqCards: q('#quality-panel [data-dq]').map((c) => c.getAttribute('data-dq')),
            lastCheckedHeading: (document.querySelector('.lastknown h3') || { textContent: null }).textContent,
            banner: txt(document.querySelector('#banner')).slice(0, 160),
            chipBg: getComputedStyle(document.querySelector('.chip')).backgroundColor,
            bodyBg: getComputedStyle(document.body).backgroundColor,
          };
        });
        const shot = path.join(outDir, `${name}_${vpName}_${scheme}.png`);
        await page.screenshot({ path: shot, fullPage: true });
        // open every drill-down and "how computed" panel, then check overflow again
        await page.evaluate(() => document.querySelectorAll('details').forEach((d) => { d.open = true; }));
        const open = await page.evaluate(() => ({ scrollWidth: document.scrollingElement.scrollWidth, innerWidth: window.innerWidth }));
        if (scheme === 'light') await page.screenshot({ path: path.join(outDir, `${name}_${vpName}_${scheme}_all_open.png`), fullPage: true });
        results.push({ name, viewport: vpName, scheme, url, screenshot: path.basename(shot), consoleErrors, pageErrors, failedRequests: failed,
          externalRequests: external, requests, overflow: facts.scrollWidth > facts.innerWidth, overflowWhenAllOpen: open.scrollWidth > open.innerWidth, ...facts });
        await context.close();
      }
    }
  }
  await browser.close();
  fs.writeFileSync(path.join(outDir, 'ui_check_results.json'), JSON.stringify(results, null, 2));
  let bad = 0;
  for (const r of results) {
    const problems = [];
    if (r.consoleErrors.length) problems.push('console: ' + r.consoleErrors.join(' | '));
    if (r.pageErrors.length) problems.push('page errors: ' + r.pageErrors.join(' | '));
    if (r.failedRequests.length) problems.push('failed requests: ' + r.failedRequests.join(' | '));
    if (r.externalRequests.length) problems.push('external requests: ' + r.externalRequests.join(' | '));
    if (r.overflow || r.overflowWhenAllOpen) problems.push('horizontal overflow');
    if (r.tiles.length !== 6) problems.push('expected 6 team tiles, got ' + r.tiles.length);
    if (problems.length) bad++;
    console.log(`${problems.length ? 'FAIL' : 'OK  '} ${r.name} ${r.viewport} ${r.scheme}: tiles ${r.tiles.length}, components ${r.tiles.reduce((n, t) => n + t.components.length, 0)}, focus items ${r.focusItems.length}, off-plan cards ${r.offPlanCards}, requests ${r.requests.length}${problems.length ? ' :: ' + problems.join(' ; ') : ''}`);
  }
  process.exit(bad ? 1 : 0);
})().catch((e) => { console.error('UI CHECK COULD NOT RUN: ' + e); process.exit(2); });
