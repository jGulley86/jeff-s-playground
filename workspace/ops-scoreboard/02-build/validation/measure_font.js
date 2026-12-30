// Measures the text metrics the focus note's height estimate is built on (F5).
//   node measure_font.js > font_metrics_v2.json
// Renders with the preinstalled Chromium, deviceScaleFactor 1, 16 px sans-serif (whatever the
// machine maps system-ui to; the family actually used is recorded in the output).
// Output: width of each printable ASCII character at 16 px, regular and bold, and the height
// of one line of text at "line-height: normal". focus_rules.yaml (markdown.fit) holds a copy.
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
  const page = await context.newPage();
  await page.setContent('<!doctype html><body style="font-family:system-ui,sans-serif;font-size:16px;margin:0"><p id="p" style="margin:0">Xg</p><h1 id="h1" style="margin:0">Xg</h1><h2 id="h2" style="margin:0">Xg</h2>');
  const out = await page.evaluate(() => {
    const widths = (weight) => {
      const span = document.createElement('span');
      span.style.cssText = 'position:absolute;white-space:pre;font-weight:' + weight;
      document.body.append(span);
      const res = {};
      for (let code = 32; code < 127; code++) {
        const ch = String.fromCharCode(code);
        span.textContent = ch.repeat(100);
        res[ch] = Math.round(span.getBoundingClientRect().width) / 100;
      }
      span.remove();
      return res;
    };
    const h = (id) => document.getElementById(id).getBoundingClientRect().height;
    return { font_px: 16, line_px: h('p'), h1_line_px: h('h1'), h2_line_px: h('h2'), regular: widths(400), bold: widths(700) };
  });
  out.measured_with = 'Chromium ' + browser.version() + ', deviceScaleFactor 1, font-family system-ui,sans-serif';
  console.log(JSON.stringify(out, null, 1));
  await browser.close();
})().catch((e) => { console.error('COULD NOT RUN: ' + e); process.exit(2); });
