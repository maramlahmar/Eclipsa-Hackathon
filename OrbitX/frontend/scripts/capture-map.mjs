import { chromium } from 'playwright';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push(String(e)));

await page.goto('http://localhost:5173/', { waitUntil: 'networkidle' });
await page.getByRole('button', { name: 'Carte nationale' }).click();
await page.waitForSelector('.full-map-card .lf-zone', { timeout: 20000 });
await page.waitForTimeout(2500);

const state = await page.evaluate(() => {
  const chips = Array.from(document.querySelectorAll('.map-layer-switcher .layer-chip')).map((el) => ({
    text: (el.textContent || '').replace(/\s+/g, ' ').trim(),
    pressed: el.getAttribute('aria-pressed'),
  }));
  return {
    zoneMarkers: document.querySelectorAll('.map-leaflet .lf-zone').length,
    detectionMarkers: document.querySelectorAll('.map-leaflet .lf-detection').length,
    p2Paths: document.querySelectorAll('.map-leaflet .leaflet-overlay-pane path').length,
    chips,
    zoneLabels: Array.from(document.querySelectorAll('.lf-zone-label')).map((el) => el.textContent),
    bodyLang: document.documentElement.lang,
    bodyDir: document.documentElement.dir,
  };
});

await page.screenshot({ path: '../docs/screenshots/map-national-p01-zones.png', fullPage: false });
const card = page.locator('.full-map-card').first();
await card.screenshot({ path: '../docs/screenshots/map-national-p01-zones-card.png' }).catch(() => {});

console.log(JSON.stringify({ state, errors }, null, 2));
await browser.close();
