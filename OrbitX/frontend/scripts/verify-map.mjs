import { chromium } from 'playwright';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
const requests = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push(String(e)));
page.on('request', (r) => { if (r.url().includes('/api/p1/incidents/')) requests.push(r.url()); });

await page.goto('http://localhost:5173/', { waitUntil: 'networkidle' });
await page.getByRole('button', { name: 'Carte nationale' }).click();
await page.waitForSelector('.full-map-card .lf-zone', { timeout: 20000 });
await page.waitForTimeout(1500);

const zoneMarkers = await page.locator('.full-map-card .lf-zone').count();
const detectionBefore = await page.locator('.full-map-card .lf-detection-marker').count();

// Click the first real zone marker and inspect its popup.
await page.locator('.full-map-card .leaflet-marker-icon', { hasText: '00001' }).first().click();
await page.waitForSelector('.lf-zone-popup', { timeout: 15000 });
await page.waitForSelector('.lf-obs-list li', { timeout: 15000 }).catch(() => {});
const popup = await page.locator('.lf-zone-popup').first().innerText();
const obsNote = await page.locator('.lf-zone-popup .lf-zone-observations small.lf-note').last().innerText().catch(() => '');
const obsRows = await page.locator('.lf-zone-popup .lf-obs-list li').count();
const obsRequests = [...requests];

// Expand the observation list: +30, then all. The remaining rows must be reachable.
await page.getByRole('button', { name: /Afficher 30 de plus/ }).click();
await page.waitForTimeout(300);
const obsRowsAfterMore = await page.locator('.lf-zone-popup .lf-obs-list li').count();
await page.getByRole('button', { name: /Tout afficher/ }).click();
await page.waitForTimeout(500);
const obsRowsAll = await page.locator('.lf-zone-popup .lf-obs-list li').count();

// Toggle the individual observations layer on.
await page.getByRole('button', { name: /Observations thermiques \(FIRMS\)/ }).click();
await page.waitForTimeout(700);
const detectionAfter = await page.locator('.full-map-card .lf-detection-marker').count();

// Toggle P2 predicted spread on and count real GeoJSON polygons.
const pathsBeforeP2 = await page.locator('.full-map-card .leaflet-overlay-pane path').count();
await page.getByRole('button', { name: /Propagation prévue \(P2\)/ }).click();
await page.waitForTimeout(700);
const pathsAfterP2 = await page.locator('.full-map-card .leaflet-overlay-pane path').count();

// Switch to Arabic and confirm RTL + persistence key.
await page.locator('header select').selectOption('ar');
await page.waitForTimeout(600);
const arabic = await page.evaluate(() => ({
  lang: document.documentElement.lang,
  dir: document.documentElement.dir,
  stored: window.localStorage.getItem('vigifeu_lang'),
  zoneChip: Array.from(document.querySelectorAll('.map-layer-switcher .layer-chip')).map((el) => (el.textContent || '').trim())[1],
  heading: document.querySelector('.full-map-card h2')?.textContent?.trim(),
}));

console.log(JSON.stringify({
  zoneMarkers,
  detectionBefore,
  detectionAfter,
  obsRows,
  obsNote,
  obsRowsAfterMore,
  obsRowsAll,
  obsRequests,
  popup: popup.slice(0, 320),
  p2: { pathsBeforeP2, pathsAfterP2, added: pathsAfterP2 - pathsBeforeP2 },
  arabic,
  errors,
}, null, 2));
await browser.close();


