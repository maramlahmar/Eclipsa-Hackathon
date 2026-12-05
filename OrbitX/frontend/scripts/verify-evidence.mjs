import { chromium } from 'playwright';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push(String(e)));

const out = {};

await page.goto('http://localhost:5173/', { waitUntil: 'networkidle' });
await page.getByRole('button', { name: /Renseignement incendie/ }).click();
await page.waitForSelector('.detection-table tbody tr', { timeout: 30000 });
await page.waitForTimeout(1200);
out.satellite = await page.evaluate(() => ({
  badges: Array.from(document.querySelectorAll('.evidence-badge')).map((e) => (e.textContent || '').trim()),
  rows: document.querySelectorAll('.detection-table tbody tr').length,
  sourceCells: Array.from(document.querySelectorAll('.detection-table tbody tr td')).slice(0, 3).map((td) => (td.textContent || '').trim()),
}));
await page.screenshot({ path: '../docs/screenshots/increment4-evidence-satellite.png', fullPage: false });

await page.getByRole('button', { name: /Missions UAV/ }).click();
await page.waitForSelector('.mission-evidence-panel', { timeout: 30000 });
await page.waitForTimeout(1200);
out.uav = await page.evaluate(() => ({
  panel: true,
  heading: document.querySelector('.mission-evidence-panel h2')?.textContent?.trim() || '',
  badges: Array.from(document.querySelectorAll('.mission-evidence-panel .evidence-badge')).map((e) => (e.textContent || '').trim()),
  blocks: Array.from(document.querySelectorAll('.mission-evidence-block .lf-evidence-head')).map((e) => (e.textContent || '').trim()),
}));
await page.screenshot({ path: '../docs/screenshots/increment4-evidence-uav.png', fullPage: false });

await page.getByRole('button', { name: /Propagation du feu/ }).click();
await page.waitForSelector('.forecast-panel', { timeout: 30000 });
await page.waitForTimeout(1800);
out.prediction = await page.evaluate(() => ({
  stats: Array.from(document.querySelectorAll('.forecast-stat')).map((e) => (e.textContent || '').trim()),
  footer: Array.from(document.querySelectorAll('.map-footer span')).map((e) => (e.textContent || '').trim()),
}));
await page.screenshot({ path: '../docs/screenshots/increment4-evidence-prediction.png', fullPage: false });

out.errors = errors;
console.log(JSON.stringify(out, null, 2));
await browser.close();
