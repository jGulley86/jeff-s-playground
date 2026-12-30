// v3 of measure_notes.js (second verification, fix G2). What changed from v2:
//   - a note whose JSON says fits_one_screen: false (two full Today items that cannot fit) is
//     listed with its measured height under declared_over_one_screen and is not an error;
//     a note over the limit that does NOT say so is still an error (exit 1);
//   - for every note it counts, per Today item, the Why / Owner / Do / Change lines that start
//     with FACT or JUDGMENT, in the markdown and again in the text the browser rendered;
//   - notes over one screen are screenshotted full-page as well.
// Measures the rendered height of focus notes at phone size (fix F5, critic B-4).
//   node measure_notes_v3.js <notesDir> <siteBaseUrl> <outJson> <screensDir> [idToScreenshot ...]
// <notesDir> holds <id>.md, <id>.snapshot.json and <id>.focus.json, as written by
//   python3 app/validate.py --notes-dir <notesDir>     (plus any note copied in by hand)
// <siteBaseUrl> is a running serve.py, for example http://127.0.0.1:8765/site/
//
// Each note is measured twice, in Chromium at 390 x 844, deviceScaleFactor 1:
//   plain  the .md file as plain markdown: the browser's default styles for headings,
//          paragraphs and lists, 16 px sans-serif type, default 8 px page margin.
//          Height = height of the whole document.
//   panel  the scoreboard's own focus panel, rendered by the real site/app.js with this
//          scenario's snapshot and focus JSON (the two fetches are answered from the files).
//          Height = from the top of the "Today's focus" heading to the bottom of the note card.
// The limit for both is one screen: 844 px. Exit code 1 if any note is taller, or if either of
// the engine's own estimates (focus.json markdown.est_height_px and est_panel_height_px) is
// below what was measured.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const LIMIT = 844;

function esc(s) { return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;'); }
function inline(s) { return esc(s).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>'); }
// Only the markdown the engine writes: paragraphs, "## " headings, "- " and "1. " lists, **bold**.
function mdToHtml(md) {
  const out = []; let para = [], items = [], kind = null, start = null;
  const flush = () => {
    if (para.length) { out.push('<p>' + para.map(inline).join(' ') + '</p>'); para = []; }
    if (items.length) {
      out.push((kind === 'ol' ? '<ol start="' + start + '">' : '<ul>') + items.map((x) => '<li>' + inline(x) + '</li>').join('') + '</' + kind + '>');
      items = []; kind = null; start = null;
    }
  };
  for (const line of md.split('\n')) {
    const ordered = /^(\d+)\. (.*)$/.exec(line);
    if (line.startsWith('## ')) { flush(); out.push('<h2>' + inline(line.slice(3)) + '</h2>'); }
    else if (line.startsWith('# ')) { flush(); out.push('<h1>' + inline(line.slice(2)) + '</h1>'); }
    else if (line.startsWith('- ') || ordered) {
      const k = ordered ? 'ol' : 'ul';
      if (para.length || (items.length && kind !== k)) flush();
      kind = k; if (ordered && start === null) start = ordered[1];
      items.push(ordered ? ordered[2] : line.slice(2));
    }
    else if (!line.trim()) flush();
    else { if (items.length) flush(); para.push(line); }
  }
  flush();
  return out.join('\n');
}
const PLAIN_CSS = 'body{font-family:system-ui,sans-serif;font-size:16px}';

(async () => {
  const [notesDir, baseUrl, outJson, screensDir, ...shots] = process.argv.slice(2);
  fs.mkdirSync(screensDir, { recursive: true });
  const ids = fs.readdirSync(notesDir).filter((n) => n.endsWith('.md')).map((n) => n.slice(0, -3)).sort();
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, colorScheme: 'light' });
  const rows = [];
  for (const id of ids) {
    const md = fs.readFileSync(path.join(notesDir, id + '.md'), 'utf8');
    const focusPath = path.join(notesDir, id + '.focus.json'), snapPath = path.join(notesDir, id + '.snapshot.json');
    const focus = fs.existsSync(focusPath) ? JSON.parse(fs.readFileSync(focusPath, 'utf8')) : null;
    const todayItems = focus && focus.sections ? focus.sections.today.items : [];
    const fieldsOf = (text, n) => {
      // the block of item n: from its title to the next blank line / next item / section end
      const m = new RegExp('(?:\\*\\*)?' + n + '\\. [\\s\\S]*?(?=\\n\\n|$)').exec(text);
      const block = m ? m[0] : '';
      return ['Why', 'Owner', 'Do', 'Change'].filter((l) => new RegExp('(?:\\*\\*)?' + l + ':(?:\\*\\*)? (FACT|JUDGMENT) ').test(block));
    };
    const row = { id, chars: md.length, failed_note: !!(focus && focus.failed),
      says_fits_one_screen: focus && focus.markdown ? focus.markdown.fits_one_screen : null,
      forms: focus && focus.sections ? ['today', 'week', 'month'].map((s) => focus.sections[s].items.map((i) => i.markdown_form[0]).join('')).join('|') : null,
      today_items: todayItems.length,
      today_fields_md: todayItems.map((i) => fieldsOf(md, i.number).join(',')),
      est_height_px: focus && focus.markdown && focus.markdown.est_height_px != null ? focus.markdown.est_height_px : null,
      est_panel_height_px: focus && focus.markdown && focus.markdown.est_panel_height_px != null ? focus.markdown.est_panel_height_px : null };

    const plain = await context.newPage();
    await plain.setContent('<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><style>' + PLAIN_CSS + '</style></head><body>' + mdToHtml(md) + '</body></html>');
    // Height of the content itself. (scrollHeight is never less than the window, so it cannot be used
    // for a note shorter than the screen.) Bottom edge of the last block, plus the larger of its bottom
    // margin and the page margin, which is how the browser ends the page.
    const p = await plain.evaluate(() => {
      const last = document.body.lastElementChild;
      const h = last.getBoundingClientRect().bottom + Math.max(parseFloat(getComputedStyle(last).marginBottom) || 0, 8);
      return { h: Math.ceil(h), scroll: document.documentElement.scrollHeight, w: document.documentElement.scrollWidth,
        font: getComputedStyle(document.body).fontSize };
    });
    if (p.scroll > 844 && Math.abs(p.scroll - p.h) > 1) throw new Error(id + ': content height ' + p.h + ' disagrees with scrollHeight ' + p.scroll);
    row.plain_px = p.h; row.plain_overflow_x = p.w > 390; row.plain_font = p.font;
    // the same four labels, read back from what the browser rendered (innerText of the item's paragraph)
    row.today_fields_rendered = await plain.evaluate((numbers) => numbers.map((n) => {
      const p = [...document.querySelectorAll('p')].find((x) => x.innerText.startsWith(n + '. '));
      const t = p ? p.innerText : '';
      return ['Why', 'Owner', 'Do', 'Change'].filter((l) => new RegExp(l + ': (FACT|JUDGMENT) ').test(t)).join(',');
    }), todayItems.map((i) => i.number));
    if (shots.includes(id)) await plain.screenshot({ path: path.join(screensDir, 'note_plain_' + id + '.png') });
    if (shots.includes(id) && p.h > LIMIT) await plain.screenshot({ path: path.join(screensDir, 'note_plain_' + id + '_fullpage.png'), fullPage: true });
    await plain.close();

    if (focus && fs.existsSync(snapPath)) {
      const page = await context.newPage();
      await page.route('**/data/latest.json', (r) => r.fulfill({ contentType: 'application/json', body: fs.readFileSync(snapPath, 'utf8') }));
      await page.route('**/data/focus/latest.json', (r) => r.fulfill({ contentType: 'application/json', body: fs.readFileSync(focusPath, 'utf8') }));
      await page.goto(baseUrl + '?today=' + focus.focus_date, { waitUntil: 'networkidle' });
      await page.waitForSelector('html[data-ready="true"]', { timeout: 10000 });
      const m = await page.evaluate(() => {
        const card = document.querySelector('[data-focus-short]');
        const failed = document.querySelector('[data-focus-failed]');
        const box = card || failed;
        if (!box) return null;
        const head = document.getElementById('focus-h').getBoundingClientRect();
        const b = box.getBoundingClientRect();
        const note = document.querySelector('.note');
        return { card: Math.ceil(b.height), withHeading: Math.ceil(b.bottom - head.top), failed: !!failed && !card,
          font: note ? getComputedStyle(note).fontSize : null, overflowX: document.scrollingElement.scrollWidth > window.innerWidth };
      });
      if (m) { row.panel_card_px = m.card; row.panel_with_heading_px = m.withHeading; row.panel_font = m.font; row.panel_overflow_x = m.overflowX; row.panel_is_failure_banner = m.failed; }
      if (shots.includes(id)) {
        await page.evaluate(() => document.getElementById('focus').scrollIntoView());
        await page.screenshot({ path: path.join(screensDir, 'note_panel_' + id + '.png') });
        const card = await page.$('[data-focus-short]');
        if (card) await card.screenshot({ path: path.join(screensDir, 'note_panel_card_' + id + '.png') });
      }
      await page.close();
    }
    rows.push(row);
  }
  await browser.close();

  const worst = (k) => rows.reduce((a, r) => (r[k] != null && (a === null || r[k] > a[k]) ? r : a), null);
  const over = rows.filter((r) => r.plain_px > LIMIT || (r.panel_with_heading_px != null && r.panel_with_heading_px > LIMIT));
  const declared = over.filter((r) => r.says_fits_one_screen === false);
  const tooTall = over.filter((r) => r.says_fits_one_screen !== false);            // over, and the note does not say so
  const saysOverButFits = rows.filter((r) => r.says_fits_one_screen === false && !over.includes(r));
  const FOUR = 'Why,Owner,Do,Change';
  const missingFields = rows.filter((r) => !r.failed_note && (r.today_fields_md.some((f) => f !== FOUR) || r.today_fields_rendered.some((f) => f !== FOUR)));
  const underEstimated = rows.filter((r) => (r.est_height_px != null && r.est_height_px < r.plain_px - 0.5) ||
    (r.est_panel_height_px != null && r.panel_with_heading_px != null && r.est_panel_height_px < r.panel_with_heading_px - 0.5));
  const summary = {
    limit_px: LIMIT, viewport: '390 x 844, deviceScaleFactor 1', notes: rows.length,
    tallest_plain: worst('plain_px') && { id: worst('plain_px').id, px: worst('plain_px').plain_px },
    tallest_panel: worst('panel_with_heading_px') && { id: worst('panel_with_heading_px').id, px: worst('panel_with_heading_px').panel_with_heading_px },
    largest_estimate_error_plain_px: rows.filter((r) => r.est_height_px != null).reduce((a, r) => Math.max(a, Math.abs(r.est_height_px - r.plain_px)), 0),
    largest_estimate_error_panel_px: rows.filter((r) => r.est_panel_height_px != null && r.panel_with_heading_px != null).reduce((a, r) => Math.max(a, Math.abs(r.est_panel_height_px - r.panel_with_heading_px)), 0),
    over_limit_not_declared: tooTall.map((r) => r.id),
    declared_over_one_screen: declared.map((r) => ({ id: r.id, plain_px: r.plain_px, panel_px: r.panel_with_heading_px == null ? null : r.panel_with_heading_px })),
    says_over_but_measured_within: saysOverButFits.map((r) => ({ id: r.id, plain_px: r.plain_px, panel_px: r.panel_with_heading_px })),
    notes_with_two_today_items: rows.filter((r) => r.today_items === 2).length,
    today_item_missing_a_field: missingFields.map((r) => r.id),
    estimate_below_measured: underEstimated.map((r) => r.id),
    chromium: browser.version(),
  };
  fs.writeFileSync(outJson, JSON.stringify({ summary, notes: rows }, null, 1));
  for (const r of rows) {
    console.log(`${r.id.padEnd(16)} chars ${String(r.chars).padStart(4)} | plain: est ${String(r.est_height_px).padStart(6)} measured ${String(r.plain_px).padStart(4)} px | panel: est ${String(r.est_panel_height_px).padStart(6)} measured ${String(r.panel_with_heading_px).padStart(4)} px | ${r.forms}${r.says_fits_one_screen === false ? ' | SAYS OVER ONE SCREEN' : ''}${r.failed_note ? ' | failure note' : ''}`);
  }
  console.log(JSON.stringify(summary));
  process.exit(tooTall.length || underEstimated.length || missingFields.length ? 1 : 0);
})().catch((e) => { console.error('COULD NOT RUN: ' + e); process.exit(2); });
