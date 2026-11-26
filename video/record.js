const { chromium } = require('playwright');
const path = require('path');

(async () => {
  const browser = await chromium.launch({ executablePath: '/opt/pw-browsers/chromium', args: ['--no-sandbox'] });
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: path.join(__dirname, 'raw'), size: { width: 1920, height: 1080 } },
  });
  const page = await context.newPage();

  // --- Landing page ---
  await page.goto('http://localhost:5173/', { waitUntil: 'networkidle' });
  await page.waitForTimeout(3500);

  // --- Sign in ---
  await page.click('text=Sign in');
  await page.waitForTimeout(1200);
  await page.fill('input[type=email]', 'demo@jalrakshak.ai');
  await page.waitForTimeout(300);
  await page.fill('input[type=password]', 'demo1234');
  await page.waitForTimeout(300);
  await page.click('button[type=submit]');
  await page.waitForURL('**/app');
  await page.waitForTimeout(2800);

  // --- Network map ---
  await page.click('a:has-text("Network Map")');
  await page.waitForTimeout(3200);

  // --- Run Simulation: leak case ---
  await page.click('a:has-text("Run Simulation")');
  await page.waitForTimeout(800);
  await page.fill('input[placeholder="Seed (optional)"]', '3');
  await page.waitForTimeout(400);
  await page.click('button:has-text("Run")');
  await page.waitForTimeout(3500);
  await page.waitForSelector('text=Confirmed leak alarm', { timeout: 10000 });
  await page.waitForTimeout(5500);

  // --- Run Simulation: healthy / no-leak case ---
  await page.selectOption('select', 'no_leak');
  await page.fill('input[placeholder="Seed (optional)"]', '1000');
  await page.waitForTimeout(400);
  await page.click('button:has-text("Run")');
  await page.waitForTimeout(3500);
  await page.waitForSelector('text=No confirmed leak', { timeout: 10000 });
  await page.waitForTimeout(4500);

  // --- Model metrics (honest numbers) ---
  await page.click('a:has-text("Model Metrics")');
  await page.waitForTimeout(5000);
  await page.mouse.wheel(0, 500);
  await page.waitForTimeout(4000);

  await context.close();
  await browser.close();
  console.log('Recording complete.');
})();
