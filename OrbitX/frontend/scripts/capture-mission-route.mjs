import { chromium } from 'playwright';

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [];
page.on('console', (m) => { if (m.type() === 'error') errors.push(m.text()); });
page.on('pageerror', (e) => errors.push(String(e)));

await page.goto('http://localhost:5173/', { waitUntil: 'networkidle' });
await page.getByRole('button', { name: 'Carte nationale' }).click();
await page.waitForTimeout(1500);

// Ensure mission route layer is enabled
const missionBtn = page.getByRole('button', { name: /Trac/ }).first();
if (await missionBtn.count() > 0) {
  const pressed = await missionBtn.getAttribute('aria-pressed');
  if (pressed !== 'true') await missionBtn.click();
}
await page.waitForTimeout(1200);

// Zoom/pan to mission route if present
const fit = await page.evaluate(() => {
  // Leaflet map instance is attached to the container
  const el = document.querySelector('.map-leaflet .leaflet-container');
  // @ts-ignore
  const map = el && (el._leaflet_map || el.__leaflet_map);
  // fallback: find via window
  let leafletMap = map;
  if (!leafletMap) {
    // try to find any leaflet map on window
    for (const k of Object.keys(window)) {
      // @ts-ignore
      const v = window[k];
      if (v && v._container && typeof v.fitBounds === 'function' && v._container.classList?.contains('leaflet-container')) { leafletMap = v; break; }
    }
  }
  // Try to locate by looking up internal property
  if (!leafletMap && el) {
    for (const k of Object.keys(el)) {
      // @ts-ignore
      if (el[k] && typeof el[k].fitBounds === 'function') { leafletMap = el[k]; break; }
    }
  }

  // collect mission route markers/polylines by cyan color
  const circles = Array.from(document.querySelectorAll('.leaflet-overlay-pane path'));
  const cyan = circles.filter((p) => {
    const stroke = (p.getAttribute('stroke') || '').toLowerCase();
    return stroke === '#36c5d9';
  });
  return { mapFound: !!leafletMap, cyanPaths: cyan.length };
});

// More direct: pan via window.L maps
await page.evaluate(() => {
  const el = document.querySelector('.map-leaflet .leaflet-container');
  if (!el) return;
  // @ts-ignore
  const map = el._leaflet_map || Object.values(el).find((v) => v && typeof v.fitBounds === 'function');
  if (!map) return;
  // find cyan polyline bounds
  let bounds = null;
  // @ts-ignore
  map.eachLayer((layer) => {
    try {
      const opts = layer.options || {};
      const color = (opts.color || '').toLowerCase();
      if (color === '#36c5d9' && typeof layer.getBounds === 'function') {
        const b = layer.getBounds();
        if (b && b.isValid && b.isValid()) bounds = bounds ? bounds.extend(b) : b;
      }
      if (color === '#36c5d9' && layer.getLatLng && typeof layer.getLatLng === 'function') {
        const ll = layer.getLatLng();
        // @ts-ignore
        const L = window.L;
        if (L) {
          const b = L.latLngBounds([ll, ll]);
          bounds = bounds ? bounds.extend(b) : b;
        }
      }
    } catch {}
  });
  if (bounds && bounds.isValid()) map.fitBounds(bounds.pad(0.4), { maxZoom: 13 });
});
await page.waitForTimeout(1200);

const state = await page.evaluate(() => {
  const cyan = Array.from(document.querySelectorAll('.leaflet-overlay-pane path')).filter((p) => ((p.getAttribute('stroke') || '').toLowerCase()) === '#36c5d9').length;
  const tooltips = Array.from(document.querySelectorAll('.mission-wp-tooltip')).map((el) => (el.textContent || '').trim());
  const panelText = (document.querySelector('.mission-route-summary')?.textContent || '').replace(/\s+/g, ' ').trim();
  const btn = Array.from(document.querySelectorAll('button')).find((b) => (b.textContent || '').includes('Trac'))?.textContent?.replace(/\s+/g,' ').trim() || '';
  return { cyan, tooltips, panelText, btn };
});

await page.screenshot({ path: '../docs/screenshots/increment4-uav-route-national-map.png', fullPage: false });
console.log(JSON.stringify({ fit, state, errors: errors.slice(0, 10) }, null, 2));
await browser.close();
