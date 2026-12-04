import { test, expect, type Page } from '@playwright/test';

const navTargets = [
  { key: 'overview', fr: /Vue d'ensemble/i, ar: /نظرة عامة/ },
  { key: 'national-map', fr: /Carte nationale/i, ar: /الخريطة الوطنية/ },
  { key: 'incidents', fr: /Incidents/i, ar: /الحوادث/ },
  { key: 'fire-intelligence', fr: /Renseignement incendie/i, ar: /استخبارات الحرائق/ },
  { key: 'fire-spread', fr: /Propagation du feu/i, ar: /انتشار الحريق/ },
  { key: 'alert-center', fr: /Centre d'alertes|Historique des alertes/i, ar: /مركز التنبيهات|سجل تنبيهات/ },
  { key: 'uav-missions', fr: /Missions UAV/i, ar: /مهام UAV/ },
  { key: 'flight-replay', fr: /Rejeu de mission/i, ar: /إعادة عرض المهمة/ },
  { key: 'authority-coordination', fr: /Coordination des autorités/i, ar: /تنسيق السلطات/ },
];

async function switchLang(page: Page, lang: 'fr' | 'ar') {
  await page.locator('select').first().selectOption(lang);
  await expect(page.locator('html')).toHaveAttribute('lang', lang);
  await expect(page.locator('html')).toHaveAttribute('dir', lang === 'ar' ? 'rtl' : 'ltr');
}

async function shot(page: Page, name: string) {
  await page.screenshot({ path: `screenshots/${name}.png`, fullPage: true });
}

test('VIGIFEU DZ FR/AR navigation and screenshots', async ({ page }) => {
  const fatal: string[] = [];
  page.on('pageerror', e => fatal.push(String(e)));
  page.on('console', msg => { if (msg.type() === 'error') fatal.push(msg.text()); });

  await page.goto('/');
  await page.waitForLoadState('domcontentloaded');
  await switchLang(page, 'fr');

  for (const t of navTargets) {
    const btn = page.locator('.nav-item', { hasText: t.fr }).first();
    if (await btn.count()) await btn.click();
    await page.waitForTimeout(700);
    await shot(page, `fr-${t.key}`);
  }

  // Required FR shots (explicit names)
  for (const name of ['overview','national-map','alert-center','uav-missions','authority-coordination']) {
    const t = navTargets.find(x=>x.key===name)!;
    await page.locator('.nav-item', { hasText: t.fr }).first().click();
    await page.waitForTimeout(700);
    await shot(page, `required-fr-${name}`);
  }

  // Interactions (best-effort)
  await page.locator('.nav-item', { hasText: /Missions UAV/i }).first().click();
  await page.waitForTimeout(800);
  for (const name of [/Faisabilité/i, /Plan de couverture/i, /Adaptation/i]) {
    const b = page.getByRole('button', { name }).first();
    if (await b.count()) { await b.click(); await page.waitForTimeout(400); }
  }

  await switchLang(page, 'ar');
  for (const t of navTargets) {
    const btn = page.locator('.nav-item', { hasText: t.ar }).first();
    if (await btn.count()) await btn.click();
    await page.waitForTimeout(700);
    await shot(page, `ar-${t.key}`);
  }

  for (const name of ['overview','national-map','alert-center','uav-missions','authority-coordination'] as const) {
    const t = navTargets.find(x=>x.key===name)!;
    await page.locator('.nav-item', { hasText: t.ar }).first().click();
    await page.waitForTimeout(700);
    await shot(page, `required-ar-${name}`);
  }

  await page.locator('.nav-item', { hasText: /مهام UAV/ }).first().click();
  await page.waitForTimeout(800);
  for (const name of [/الجدوى/i, /خطة التغطية/i, /التكيف/i]) {
    const b = page.getByRole('button', { name }).first();
    if (await b.count()) { await b.click(); await page.waitForTimeout(400); }
  }

  // Back to French sanity
  await switchLang(page, 'fr');
  await page.locator('.nav-item', { hasText: /Vue d'ensemble/i }).first().click();
  await page.waitForTimeout(500);

  const bad = fatal.filter(e => /TypeError|ReferenceError|SyntaxError|Uncaught/i.test(e) && !/favicon/i.test(e));
  expect(bad, `Fatal console/page errors:\n${bad.join('\n')}`).toEqual([]);
});
