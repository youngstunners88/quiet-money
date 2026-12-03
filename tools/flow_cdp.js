// Drive Google Flow Image mode in a browser that already holds the owner's Google sign-in (a TinyFish profile session, reached over CDP).
// usage: CDP=wss://... node tools/flow_cdp.js ROWS.json OUTDIR
// ROWS.json: [{"key": "s1b01", "prompt": "..."}]. One prompt at a time, so each new image belongs to exactly one key (no order guessing).
// Prints one JSON line per key ({"key", "file"} or {"key", "error"}) and a final {"done": true}. Stops at once, writing {"fatal": ...},
// when Google shows a sign-in page or the generate cost is anything but 0 credits. Never types a password, never opens a credits page.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const FLOW = 'https://labs.google/fx/tools/flow';
const out = (o) => console.log(JSON.stringify(o));

(async () => {
  const rows = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const dir = process.argv[3];
  fs.mkdirSync(dir, { recursive: true });
  const b = await chromium.connectOverCDP(process.env.CDP, { timeout: 60000 });
  const ctx = b.contexts()[0];
  const pg = ctx.pages()[0] || await ctx.newPage();
  await pg.setViewportSize({ width: 1400, height: 900 });
  await pg.goto(FLOW, { timeout: 60000 });
  await pg.waitForTimeout(4000);
  if (/accounts\.google\.com/.test(pg.url())) { out({ fatal: 'signed-out' }); await b.close(); return; }
  await pg.getByText('New project', { exact: true }).first().click({ timeout: 30000 });
  await pg.getByRole('button', { name: 'Start generation' }).waitFor({ timeout: 30000 });
  const chip = (await pg.getByRole('button', { name: 'Settings trigger' }).innerText()).replace(/\s+/g, ' ');
  if (!/crop_9_16/.test(chip) || !/x1\b/.test(chip) || /video|veo/i.test(chip)) { out({ fatal: `settings not Image 9:16 x1: ${chip.slice(0, 60)}` }); await b.close(); return; }
  await pg.getByRole('button', { name: 'Settings trigger' }).click();
  await pg.waitForTimeout(1200);
  const free = /Generating will use 0 credits/i.test(await pg.innerText('body'));
  await pg.keyboard.press('Escape');
  if (!free) { out({ fatal: 'not-free' }); await b.close(); return; }

  for (const { key, prompt } of rows) {
    try {
      const before = new Set(await pg.$$eval('img', (is) => is.map((i) => i.src)));
      await pg.locator('.ProseMirror').click();
      await pg.keyboard.press('Control+A');
      await pg.keyboard.press('Delete');
      await pg.keyboard.insertText(prompt);
      await pg.getByRole('button', { name: 'Start generation' }).click();
      const t0 = Date.now();
      let src = null;
      while (Date.now() - t0 < 180000) {
        await pg.waitForTimeout(3000);
        const fresh = (await pg.$$eval('img', (is) => is.map((i) => i.src)))
          .filter((s) => !before.has(s) && s.startsWith('https://flow.google.com/') && !/googleusercontent\.com\/a\//.test(s));
        if (fresh.length && !/\b\d{1,2}%/.test(await pg.innerText('body'))) { src = fresh[0]; break; }
      }
      if (!src) { out({ key, error: 'no image within 180 s' }); continue; }
      const full = src.replace(/=[^=/]*$/, '') + '=s0';              // the original size (768x1376), not the page's preview
      const r = await ctx.request.get(full, { timeout: 60000 });
      const body = await r.body();
      if (r.status() !== 200 || !/^image\//.test(r.headers()['content-type'] || '')) { out({ key, error: `download ${r.status()}` }); continue; }
      const file = path.join(dir, `${key}.img`);
      fs.writeFileSync(file, body);
      out({ key, file, seconds: Math.round((Date.now() - t0) / 1000) });
    } catch (e) {
      out({ key, error: String(e.message || e).slice(0, 160) });
    }
  }
  out({ done: true });
  await b.close();
})().catch((e) => { out({ fatal: String(e.message || e).slice(0, 200) }); process.exit(1); });
