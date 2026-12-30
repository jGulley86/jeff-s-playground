// UI check for the fixes made after review (v2). Phone size only: 390 x 844, deviceScaleFactor 1.
//   node ui_check_v2.js <screensDir> <realUrl> <syntheticUrl> <notesDir>
// realUrl / syntheticUrl are running serve.py instances (real root, and a SYNTHETIC root built
// from scenario S48). <notesDir> is validate.py --notes-dir output, used to show two more
// SYNTHETIC states (S60 failure note, S61 unknown metric id) through the real site code.
// Saves screenshots to <screensDir> and writes ui_check_v2_results.json beside them.
// Exit code 0 only if every check passed.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

(async () => {
  const [outDir, realUrl, synUrl, notesDir] = process.argv.slice(2);
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  const checks = [];
  const check = (name, ok, detail) => { checks.push({ name, ok: !!ok, detail: detail === undefined ? null : detail }); };

  async function open(url, routes) {
    const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, colorScheme: 'light' });
    const page = await context.newPage();
    const log = { console: [], external: [], failed: [] };
    page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') log.console.push(m.text()); });
    page.on('pageerror', (e) => log.console.push(String(e)));
    page.on('request', (r) => { if (new URL(r.url()).hostname !== '127.0.0.1') log.external.push(r.url()); });
    page.on('response', (r) => { if (r.status() >= 400) log.failed.push(r.status() + ' ' + r.url()); });
    for (const [pattern, file] of Object.entries(routes || {})) {
      await page.route(pattern, (r) => r.fulfill({ contentType: 'application/json', body: fs.readFileSync(file, 'utf8') }));
    }
    await page.goto(url, { waitUntil: 'networkidle' });
    await page.waitForSelector('html[data-ready="true"]', { timeout: 10000 });
    return { context, page, log };
  }
  const text = (page, sel) => page.evaluate((s) => { const n = document.querySelector(s); return n ? n.textContent.replace(/\s+/g, ' ').trim() : null; }, sel);
  const clean = (name, log, page) => page.evaluate(() => document.scrollingElement.scrollWidth > window.innerWidth).then((over) => {
    check(name + ': no console errors, failed or external requests, no sideways scroll',
      !log.console.length && !log.external.length && !log.failed.length && !over, { ...log, overflow: over });
  });

  // ---- real root, viewed on the snapshot's own date -------------------------------------
  const snapDate = JSON.parse(await (await fetch(new URL('../data/latest.json', realUrl))).text()).snapshot_date;
  {
    const { context, page, log } = await open(realUrl + '?today=' + snapDate);
    await page.screenshot({ path: path.join(outDir, 'real_top.png') });
    check('real: no stale banner on the snapshot date', (await page.$('.banner.stale')) === null);
    check('real: page not marked stale', (await page.evaluate(() => document.documentElement.getAttribute('data-stale'))) === null);
    check('real: banner says all metrics have no data', /All 27 metrics show no data/.test(await text(page, '#banner')), await text(page, '#banner'));
    for (const [id, word, file] of [['prod_robots_ready_early', 'the ready window', 'real_tile_robots_ready.png'],
      ['fin_commitment_cash_check', 'the dollar threshold', 'real_tile_cash_check.png']]) {
      const sel = '#tiles > .tile > [data-metric="' + id + '"]';
      const t = await text(page, sel);
      check('real: ' + id + ' tile says No data', /No data/.test(t || ''), t);
      check('real: ' + id + ' tile says Target not set and which parameter', new RegExp('Target not set: ' + word).test(t || ''), t);
      check('real: ' + id + ' tile shows no bare "Target 100"', !/Target 100/.test(t || ''), t);
      const tile = await page.$(sel);
      await tile.scrollIntoViewIfNeeded();
      await tile.screenshot({ path: path.join(outDir, file) });
    }
    const flagged = await page.evaluate(() => Array.from(document.querySelectorAll('#tiles > .tile > .metric, #company-strip .strip .metric'))
      .filter((m) => m.querySelector('[data-target-unset]')).map((m) => m.getAttribute('data-metric')).sort());
    check('real: of the 11 headline components and 2 company-goal metrics, exactly the two parameter tiles are flagged',
      JSON.stringify(flagged) === JSON.stringify(['fin_commitment_cash_check', 'prod_robots_ready_early']), flagged);
    const carr = await text(page, '#company-strip [data-metric="co_carr_total"]');
    check('real: CARR tile says it cannot be graded yet (no plan row)', /Cannot be graded yet: plan-to-date not supplied/.test(carr || ''), carr);
    const note = await page.evaluate(() => {
      const card = document.querySelector('[data-focus-short]');
      if (!card) return null;
      const head = document.getElementById('focus-h').getBoundingClientRect(), b = card.getBoundingClientRect();
      return { card: Math.ceil(b.height), withHeading: Math.ceil(b.bottom - head.top), font: getComputedStyle(card.querySelector('.note')).fontSize,
        text: card.textContent.replace(/\s+/g, ' ') };
    });
    check('real: short note is shown in the focus panel at 16 px type', note && note.font === '16px', note && note.font);
    check('real: short note in the focus panel fits one 844 px screen (heading to end of note)', note && note.withHeading <= 844, note && { card: note.card, withHeading: note.withHeading });
    check('real: note says 11 of 11 is not contradicted (no "10 of 11" anywhere on the page)', !/10 of 11/.test(await text(page, 'body')));
    check('real: full items still listed under the note', (await page.$$('#focus-note .focus-item')).length === 5, (await page.$$('#focus-note .focus-item')).length);
    await page.evaluate(() => document.getElementById('focus').scrollIntoView());
    await page.screenshot({ path: path.join(outDir, 'real_focus_note.png') });
    await page.evaluate(() => document.querySelectorAll('details').forEach((d) => { d.open = true; }));
    const body = await text(page, 'body');
    check('real: no internal code shown anywhere (all panels open)', !/derived_from_stated_target|ready_lead_days|commitment_threshold_usd|parameter_not_set|raw_missing|table_empty|not_computable/.test(body));
    check('real: expedite baseline reads "about $360K (estimate)" with its basis', /about \$360K \(estimate\), last year\. Not a target\. Basis: Source prompt section 1/.test(body));
    check('real: no "$360,000" anywhere', !/360,000/.test(body));
    check('real: last-checked block cites section 1 for the expedite baseline', /Expedite spend baseline: About \$360K[^)]*\(Source: 00-brief\/source_prompt\.md, section 1/.test(body));
    check('real: the three things the engine cannot raise are listed', /What the engine cannot raise yet \(3\)/.test(body));
    await clean('real', log, page);
    await context.close();
  }
  // ---- real root, viewed later: the stale banner -----------------------------------------
  const plusDays = (d, n) => new Date(Date.parse(d + 'T00:00:00Z') + n * 86400000).toISOString().slice(0, 10);
  {
    const { context, page } = await open(realUrl + '?today=' + plusDays(snapDate, 1));
    check('stale: 1 day old shows no banner', (await page.$('.banner.stale')) === null);
    await context.close();
  }
  {
    const { context, page, log } = await open(realUrl + '?today=' + plusDays(snapDate, 6));
    const b = await text(page, '#banner .banner.stale');
    check('stale: 6 days old shows "Snapshot is 6 days old. Values are not current."', /^Snapshot is 6 days old\. Values are not current\./.test(b || ''), b);
    check('stale: banner is the first thing in the page body', await page.evaluate(() => document.querySelector('#banner').firstElementChild.classList.contains('stale')));
    const chip = await page.evaluate(() => { const c = document.querySelector('#tiles .chip'); const s = getComputedStyle(c); return { opacity: s.opacity, deco: s.textDecorationLine }; });
    check('stale: status chips are muted', chip.opacity === '0.6' && chip.deco === 'line-through', chip);
    const f = await text(page, '#focus-note .banner.stale');
    check('stale: focus note carries the same warning', /^Focus note is 6 days old\. Values are not current\./.test(f || ''), f);
    await page.screenshot({ path: path.join(outDir, 'real_stale_banner.png') });
    await page.evaluate(() => document.getElementById('focus').scrollIntoView());
    await page.screenshot({ path: path.join(outDir, 'real_stale_focus_note.png') });
    await clean('stale', log, page);
    await context.close();
  }
  {
    const { context, page } = await open(realUrl + '?today=' + plusDays(snapDate, 2));
    check('stale: 2 days old shows the banner', /^Snapshot is 2 days old/.test((await text(page, '#banner .banner.stale')) || ''));
    await context.close();
  }
  // ---- SYNTHETIC root (S48): values, untested queries, plain words -------------------------
  {
    const synDate = JSON.parse(await (await fetch(new URL('../data/latest.json', synUrl))).text()).snapshot_date;
    const { context, page, log } = await open(synUrl + '?today=' + synDate);
    await page.screenshot({ path: path.join(outDir, 'synthetic_mixed_top.png') });
    const carr = await text(page, '#company-strip [data-metric="co_carr_total"]');
    check('synthetic: CARR tile is marked "Untested query"', /Untested query/.test(carr || ''), carr);
    const onTime = await text(page, '#tiles [data-metric="ops_on_time_deployments"]');
    check('synthetic: a manual-entry tile is not marked untested', !/Untested query/.test(onTime || ''), onTime);
    const fleet = await text(page, '#tiles [data-metric="sd_fleet_availability"]');
    check('synthetic: the catalog-governed fleet tile is not marked untested', !/Untested query/.test(fleet || ''), fleet);
    const robots = await text(page, '#tiles > .tile > [data-metric="prod_robots_ready_early"]');
    check('synthetic: with the window set (synthetic), the robots tile shows its target and no "not set"', /Target 100\.0%/.test(robots || '') && !/Target not set/.test(robots || ''), robots);
    await (await page.$('#company-strip [data-metric="co_carr_total"]')).screenshot({ path: path.join(outDir, 'synthetic_tile_untested_query.png') });
    const off = await text(page, '#offplan-list');
    check('synthetic: off-plan cards show no internal code', !/derived_from_stated_target/.test(off || ''));
    check('synthetic: off-plan cards say how graded in plain words', /band taken from the stated target, not yet signed off/.test(off || ''));
    const note = await page.evaluate(() => { const c = document.querySelector('[data-focus-short]'); const h = document.getElementById('focus-h').getBoundingClientRect(); return c ? Math.ceil(c.getBoundingClientRect().bottom - h.top) : null; });
    check('synthetic: short note in the focus panel fits one 844 px screen', note !== null && note <= 844, note);
    await page.evaluate(() => document.getElementById('focus').scrollIntoView());
    await page.screenshot({ path: path.join(outDir, 'synthetic_mixed_focus_note.png') });
    check('synthetic: no stale banner on its own date', (await page.$('.banner.stale')) === null);
    await clean('synthetic', log, page);
    await context.close();
  }
  // ---- two more SYNTHETIC states, through the real site code -------------------------------
  const routes = (id) => ({ '**/data/latest.json': path.join(notesDir, id + '.snapshot.json'), '**/data/focus/latest.json': path.join(notesDir, id + '.focus.json') });
  {
    const date = JSON.parse(fs.readFileSync(path.join(notesDir, 'S60.focus.json'), 'utf8')).focus_date;
    const { context, page, log } = await open(realUrl + '?today=' + date, routes('S60'));
    const f = await text(page, '[data-focus-failed]');
    check('failure note (S60): the panel says the note could not be produced, and why', /could not be produced/.test(f || '') && /over the character cap/.test(f || ''), f);
    check('failure note (S60): no focus item is shown', (await page.$$('#focus-note .focus-item')).length === 0);
    await page.evaluate(() => document.getElementById('focus').scrollIntoView());
    await page.screenshot({ path: path.join(outDir, 'synthetic_failure_note.png') });
    await clean('failure note', log, page);
    await context.close();
  }
  {
    const date = JSON.parse(fs.readFileSync(path.join(notesDir, 'S61.focus.json'), 'utf8')).focus_date;
    const { context, page, log } = await open(realUrl + '?today=' + date, routes('S61'));
    const card = await text(page, '[data-offplan="SYN-O7"]');
    check('unknown metric id (S61): the item is still on the off-plan list, with the check note', /is not a metric in metrics\.yaml/.test(card || ''), card);
    await page.evaluate(() => document.querySelectorAll('details').forEach((d) => { d.open = true; }));
    const dq = await text(page, '[data-dq="no-data"]');
    check('unknown metric id (S61): the warning is in the data-quality panel', /Off-plan item SYN-O7: metric_id 'prod_robots_ready_erly' is not a metric/.test(dq || ''), dq && dq.slice(-300));
    await clean('unknown metric id', log, page);
    await context.close();
  }
  await browser.close();
  fs.writeFileSync(path.join(outDir, 'ui_check_v2_results.json'), JSON.stringify(checks, null, 1));
  let bad = 0;
  for (const c of checks) {
    if (!c.ok) bad++;
    console.log((c.ok ? 'OK   ' : 'FAIL ') + c.name + (c.ok ? '' : ' :: ' + JSON.stringify(c.detail)));
  }
  console.log(`ui check v2: ${checks.length} checks, ${checks.length - bad} passed, ${bad} failed`);
  process.exit(bad ? 1 : 0);
})().catch((e) => { console.error('UI CHECK COULD NOT RUN: ' + e); process.exit(2); });
