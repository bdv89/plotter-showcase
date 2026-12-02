// capture-agent-demo.mjs — captures de docs/AGENT_DEMO.md : ouvre le lien de partage créé par
// l'agent, comme le ferait le scientifique, et photographie la figure puis la provenance.
//
// Prérequis : l'instance de démonstration de examples/peo-agent-demo/README.md (jamais la prod).
//   node scripts/capture-agent-demo.mjs "http://localhost:9399/?share=<jeton>"

import { chromium } from 'playwright-core';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const OUT = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..', 'docs', 'screenshots');
const link = process.argv[2];
if (!link?.includes('?share=')) throw new Error('usage: capture-agent-demo.mjs <share link>');

const browser = await chromium.launch({ channel: 'chrome', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(link, { waitUntil: 'networkidle' });
  await page.locator('.page-data .file-table tbody tr').nth(5).waitFor({ timeout: 8000 });
  if ((await page.locator('html').getAttribute('data-theme')) !== 'light') await page.locator('.theme-toggle').click();
  await page.locator('.page-nav button', { hasText: /^Plot$/ }).click();
  await page.locator('.page.active .js-plotly-plot').waitFor();
  await page.waitForTimeout(2000);
  await page.screenshot({ path: join(OUT, '09-agent-figure.png') });
  await page.locator('.header-actions button', { hasText: /^Provenance$/ }).click();
  await page.locator('.provenance-table').nth(1).waitFor();
  await page.screenshot({ path: join(OUT, '10-agent-provenance.png') });
  console.log('✅ captures in', OUT);
} finally {
  await browser.close();
}
