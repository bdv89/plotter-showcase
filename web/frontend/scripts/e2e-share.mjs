// e2e-share.mjs — test de bout en bout des liens de partage (api/share.py + ShareButton.tsx).
//
// A charge des données, trace, extrait et partage. B (autre navigateur) ouvre le lien : mêmes
// fichiers, figure et extractions. Dans le navigateur de A, un onglet ouvert sur le lien a sa
// propre copie : la modifier n'abîme pas la session habituelle de A. Lien inconnu → message clair.
//
// Prérequis : une instance de DEV (backend 9299 + Vite 5174), comme e2e-watch.mjs.
//   node scripts/e2e-share.mjs [dossier pour une capture]

import { chromium } from 'playwright-core';
import { readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const DEMO = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'examples', 'demo-data');
const URL = process.env.TUTO_URL || 'http://127.0.0.1:5174/';
const OUT = process.argv[2];
const files = readdirSync(DEMO).filter(f => f.endsWith('.csv')).slice(0, 4).map(f => join(DEMO, f));

const check = (cond, msg) => { console.log(cond ? '✅' : '❌', msg); if (!cond) process.exitCode = 1; };
const rows = page => page.locator('.page-data .file-table tbody tr').count();
const tab = (page, label) => page.locator('.page-nav button', { hasText: new RegExp(`^${label}$`) }).click();
const traces = page => page.evaluate(() => document.querySelector('.js-plotly-plot')?.data?.length ?? 0);

const browser = await chromium.launch({ channel: 'chrome', headless: true });
try {
  // --- A : charger, tracer, extraire, partager ---
  const ctxA = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const a = await ctxA.newPage();
  await a.goto(URL, { waitUntil: 'networkidle' });
  await a.locator('input[type="file"][accept*=".csv"]').setInputFiles(files);
  await a.locator('.page-data .file-table tbody tr').nth(files.length - 1).waitFor();
  const sel = a.locator('.column-selector');
  await sel.locator('.tab-bar button', { hasText: /^X$/ }).click();
  await sel.locator('.column-item', { hasText: 'Time' }).click();
  await sel.locator('.tab-bar button', { hasText: /^Y \(/ }).click();
  for (const it of await sel.locator('.column-item').all()) {
    const want = (await it.textContent()).includes('Stress');
    if ((await it.locator('input').isChecked()) !== want) await it.click();
  }
  await tab(a, 'Extract');
  const s = a.locator('.extract-fields select');
  await s.nth(0).selectOption({ label: 'Stress (MPa)' });
  await s.nth(1).selectOption({ label: 'Y at max(X)' });
  await s.nth(2).selectOption({ label: 'Time (min)' });
  await a.locator('.page.active input[placeholder*="("]').fill('Final stress (MPa)');
  await a.locator('.apply-button').click();
  await a.waitForTimeout(1500);

  await a.locator('.folder-watch button', { hasText: /^Share$/ }).click();
  await a.locator('.share-link').waitFor();
  const link = await a.locator('.share-link').inputValue();
  check(/\?share=[A-Za-z0-9_-]{16,}$/.test(link), `link created: ${link}`);

  // --- B : autre navigateur, ouvre le lien ---
  const ctxB = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const b = await ctxB.newPage();
  await b.goto(link, { waitUntil: 'networkidle' });
  await b.locator('.page-data .file-table tbody tr').nth(files.length - 1).waitFor({ timeout: 8000 });
  check(await rows(b) === files.length, `recipient sees the ${files.length} files`);
  check(!b.url().includes('share='), 'link parameter removed from the address');
  await tab(b, 'Plot');
  await b.locator('.page.active .js-plotly-plot').waitFor();
  await b.waitForTimeout(1500);
  check(await traces(b) === files.length, `recipient sees the figure (${await traces(b)} curves)`);
  await tab(b, 'Extract');
  const extracted = await b.locator('.page-extract .col-extracted-name').allTextContents();
  check(extracted.includes('Final stress (MPa)'), `recipient sees the extraction: ${extracted}`);
  if (OUT) {
    if ((await b.locator('html').getAttribute('data-theme')) !== 'light') await b.locator('.theme-toggle').click();
    await tab(b, 'Plot');
    await b.waitForTimeout(800);
    await b.screenshot({ path: join(OUT, '08-shared-link.png') });
  }
  await b.reload({ waitUntil: 'networkidle' });
  await b.locator('.page-data .file-table tbody tr').first().waitFor({ timeout: 8000 });
  check(await rows(b) === files.length, 'reloading the shared tab keeps the copy');

  // --- A : un onglet ouvert sur le lien n'abîme pas la session habituelle ---
  const a2 = await ctxA.newPage();
  await a2.goto(link, { waitUntil: 'networkidle' });
  await a2.locator('.page-data .file-table tbody tr').nth(files.length - 1).waitFor({ timeout: 8000 });
  await a2.locator('.toolbar-cleanup button', { hasText: 'Clear all' }).click();
  await a2.waitForTimeout(1000);
  const a3 = await ctxA.newPage();
  await a3.goto(URL, { waitUntil: 'networkidle' });
  await a3.locator('.page-data .file-table tbody tr').nth(files.length - 1).waitFor({ timeout: 8000 });
  check(await rows(a3) === files.length, 'clearing the shared copy left the usual session intact');

  // --- lien inconnu ---
  const ctxC = await browser.newContext();
  const c = await ctxC.newPage();
  await c.goto(`${URL}?share=doesnotexist000000000`, { waitUntil: 'networkidle' });
  await c.locator('.error-banner').waitFor({ timeout: 8000 });
  check((await c.locator('.error-banner').textContent()).includes('Share link'), 'unknown link: clear message');
} finally {
  await browser.close();
}
