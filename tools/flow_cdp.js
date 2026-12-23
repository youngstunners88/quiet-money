// Drive Google Flow Image mode in a browser that already holds the owner's Google sign-in.
// usage: node tools/flow_cdp.js ROWS.json OUTDIR        make stills
//        node tools/flow_cdp.js --login                  open a visible browser on FLOW_PROFILE_DIR so the owner signs in once (free lane)
// Where the browser comes from (first match wins):
//   CDP=wss://...           a TinyFish profile session (paid, $0.002 a browser minute); the driver may use its first tab
//   CDP=http://127.0.0.1:9222 + FLOW_OWN_BROWSER=1   the owner's own Chrome started with --remote-debugging-port (free); the driver opens
//                           its own tab, closes only that tab, and never closes the owner's browser
//   FLOW_PROFILE_DIR=/path  a local Chromium profile signed in once with --login (free); FLOW_HEADLESS=0 shows the window
// FLOW_PROJECT=https://...  today's Flow project: it is reopened, never replaced (owner: one project a day). Without it one new project is
//                           opened and its address printed as {"project": url} ("" when Flow shows none), so the caller can pass it next time.
// ROWS.json: [{"key": "s1b01", "prompt": "..."}]. One prompt at a time, so each new image belongs to exactly one key (no order guessing).
// Prints one JSON line per key ({"key", "file"} or {"key", "error"}) and a final {"done": true}. Stops at once, writing {"fatal": ...},
// when Google shows a sign-in page or the generate cost is anything but 0 credits. Never types a password, never opens a credits page.
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');

const FLOW = 'https://labs.google/fx/tools/flow';
const out = (o) => console.log(JSON.stringify(o));
const STEALTH = { args: ['--disable-blink-features=AutomationControlled'], ignoreDefaultArgs: ['--enable-automation'] };

async function openBrowser(visible) {
  if (process.env.CDP) {
    const b = await chromium.connectOverCDP(process.env.CDP, { timeout: 60000 });
    const ctx = b.contexts()[0];
    if (process.env.FLOW_OWN_BROWSER === '1') {                      // the owner's Chrome: our own tab only
      const pg = await ctx.newPage();
      return { ctx, pg, done: async () => { await pg.close().catch(() => {}); } };
    }
    const pg = ctx.pages()[0] || await ctx.newPage();
    return { ctx, pg, done: async () => { await b.close().catch(() => {}); } };
  }
  const dir = process.env.FLOW_PROFILE_DIR;
  if (!dir) throw new Error('no browser: set CDP or FLOW_PROFILE_DIR');
  fs.mkdirSync(dir, { recursive: true, mode: 0o700 });
  const ctx = await chromium.launchPersistentContext(dir, {
    ...STEALTH, headless: !visible && process.env.FLOW_HEADLESS !== '0', viewport: { width: 1400, height: 900 },
    // Google Chrome when installed (Google trusts it more, and a profile signed in with Chrome stays readable only by Chrome);
    // FLOW_CHANNEL overrides, FLOW_CHANNEL=chromium forces Playwright's own browser.
    channel: (() => { const c = process.env.FLOW_CHANNEL; if (c === 'chromium') return undefined; if (c) return c;
      return ['/opt/google/chrome/chrome', '/usr/bin/google-chrome', '/usr/bin/google-chrome-stable',
        '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe']
        .some((p) => fs.existsSync(p)) ? 'chrome' : undefined; })(),
  });
  const pg = ctx.pages()[0] || await ctx.newPage();
  return { ctx, pg, done: async () => { await ctx.close().catch(() => {}); } };
}

async function login() {
  const { pg, done } = await openBrowser(true);
  await pg.goto(FLOW, { timeout: 60000 });
  out({ login: 'sign in to Google in the window that opened, then open Flow; this closes by itself once Flow shows "New project" (10 min max)' });
  try {
    await pg.getByText('New project', { exact: true }).first().waitFor({ timeout: 600000 });
    out({ login: 'ok' });
  } catch (e) {
    out({ fatal: 'signed-out' });
  }
  await done();
}

const projectUrl = (u) => {                                         // a Flow page that carries a project id, not Flow's home page
  try {
    const { protocol, hostname, pathname } = new URL(u);
    return protocol === 'https:' && ['labs.google', 'flow.google.com', 'flow.google'].includes(hostname) && /\/[\w-]*\d[\w-]{7,}(\/|$)/.test(pathname);
  } catch (e) { return false; }
};

async function openProject(pg) {
  const today = process.env.FLOW_PROJECT || '';
  const ready = () => pg.getByRole('button', { name: 'Start generation' }).waitFor({ timeout: 90000 });
  if (today) {
    if (!projectUrl(today)) return `project address not valid: ${today.slice(0, 60)}`;
    await pg.goto(today, { timeout: 60000 });
    await pg.waitForTimeout(4000);
    if (/accounts\.google\.com/.test(pg.url())) return 'signed-out';
    const id = (u) => new URL(u).pathname.replace(/\/$/, '').split('/').pop();
    try { await ready(); } catch (e) { return "project did not open (today's Flow project)"; }
    return id(pg.url()) === id(today) ? null : "project did not open (Flow went to another page)";
  }
  await pg.goto(FLOW, { timeout: 60000 });
  await pg.waitForTimeout(4000);
  if (/accounts\.google\.com/.test(pg.url())) return 'signed-out';
  const start = pg.getByText('New project', { exact: true }).first();
  try { await start.waitFor({ timeout: 30000 }); } catch (e) { return 'signed-out (no New project button)'; }
  await start.click();
  await ready();
  for (let i = 0; i < 20 && !projectUrl(pg.url()); i++) await pg.waitForTimeout(500);
  out({ project: projectUrl(pg.url()) ? pg.url().split(/[?#]/)[0] : '' });
  return null;
}

async function stills() {
  const rows = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
  const dir = process.argv[3];
  fs.mkdirSync(dir, { recursive: true });
  const { ctx, pg, done } = await openBrowser(false);
  try { await drive(rows, dir, ctx, pg); } finally { await done(); }   // the tab or browser this opened is always closed, even on an error
}

async function drive(rows, dir, ctx, pg) {
  const stop = async (fatal) => { out({ fatal }); };
  await pg.setViewportSize({ width: 1400, height: 900 });
  const blocked = await openProject(pg);
  if (blocked) return stop(blocked);
  // The cookie banner covers the settings chip: decline it (no non-essential cookies).
  const noThanks = pg.locator('#glue-cookie-notification-bar-1').getByRole('button', { name: 'No thanks' });
  if (await noThanks.isVisible().catch(() => false)) { await noThanks.click().catch(() => {}); await pg.waitForTimeout(800); }
  // Set Image, 9:16 and x1 here, so a fresh profile or another machine needs no hand setup; the check below still guards it.
  await pg.getByRole('button', { name: 'Settings trigger' }).click();
  await pg.waitForTimeout(1200);
  const overlay = pg.locator('.cdk-overlay-container');
  for (const label of ['Image', '9:16', 'x1']) {
    const radio = overlay.getByRole('radio', { name: new RegExp(`(^|\\s)${label.replace(':', '\\:')}$`) }).first();
    if ((await radio.getAttribute('aria-checked').catch(() => null)) !== 'true') { await radio.click().catch(() => {}); await pg.waitForTimeout(500); }
  }
  await pg.keyboard.press('Escape');
  await pg.waitForTimeout(800);
  const chip =(await pg.getByRole('button', { name: 'Settings trigger' }).innerText()).replace(/\s+/g, ' ');
  if (!/crop_9_16/.test(chip) || !/x1\b/.test(chip) || /video|veo/i.test(chip)) return stop(`settings not Image 9:16 x1: ${chip.slice(0, 60)}`);
  await pg.getByRole('button', { name: 'Settings trigger' }).click();
  await pg.waitForTimeout(1200);
  const free = /Generating will use 0 credits/i.test(await pg.innerText('body'));
  await pg.keyboard.press('Escape');
  if (!free) return stop('not-free');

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
}

(process.argv[2] === '--login' ? login() : stills())
  .then(() => process.exit(0))                                          // a connection to the owner's own Chrome would keep node alive until the timeout
  .catch((e) => { out({ fatal: String(e.message || e).slice(0, 200) }); process.exit(1); });
