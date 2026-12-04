const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const root = path.resolve(__dirname, '..');
const url = process.env.REHEARSAL_URL || 'http://127.0.0.1:8087';

async function main() {
  const browser = await chromium.launch({headless: true, ...(process.env.BROWSER_EXECUTABLE ? {executablePath: process.env.BROWSER_EXECUTABLE} : {})});
  const context = await browser.newContext({viewport: {width: 1440, height: 1100}, acceptDownloads: true});
  const page = await context.newPage();
  const errors = [];
  const checks = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', route => new URL(route.request().url()).origin === new URL(url).origin ? route.continue() : route.abort());
  await page.goto(url);
  await page.waitForFunction(() => !document.getElementById('run-button').disabled);
  await page.getByRole('button', {name: 'Run checks', exact: true}).click();
  await page.getByText('1 passed / 2 failed', {exact: true}).waitFor();
  if (await page.locator('.result-card').count() !== 3) throw new Error('Missing workflow results');
  checks.push('Order comparison executes three workflows and reports one pass and two failures');

  const jsonDownload = page.waitForEvent('download');
  await page.getByRole('button', {name: 'JSON', exact: true}).click();
  const jsonFile = await (await jsonDownload).path();
  const report = JSON.parse(fs.readFileSync(jsonFile, 'utf8'));
  if (report.results[1].failures.length !== 2) throw new Error('Downloaded JSON differs from results');
  const archiveDownload = page.waitForEvent('download');
  await page.getByRole('button', {name: 'Download run', exact: true}).click();
  const archiveFile = await (await archiveDownload).path();
  if (fs.readFileSync(archiveFile).subarray(0, 2).toString() !== 'PK') throw new Error('Invalid ZIP download');
  checks.push('JSON and ZIP downloads contain generated run results');

  await page.getByLabel('Workflow', {exact: true}).selectOption('working');
  if (await page.locator('#results').isVisible()) throw new Error('Stale results remained after selection changed');
  await page.getByRole('button', {name: 'Run checks', exact: true}).click();
  await page.getByText('1 passed / 0 failed', {exact: true}).waitFor();
  checks.push('Single-workflow runs and stale result clearing');

  await page.locator('#editor summary').click();
  const fixture = JSON.parse(await page.getByLabel('Starting records, input and expected changes').inputValue());
  fixture.input.item_id = 'item-003';
  fixture.expected_effects.updates[0].key.item_id = 'item-003';
  fixture.initial_state[0].name = '<img src=x onerror=alert(1)>';
  await page.getByLabel('Starting records, input and expected changes').fill(JSON.stringify(fixture, null, 2));
  await page.getByRole('button', {name: 'Run checks', exact: true}).click();
  await page.getByText('1 passed / 0 failed', {exact: true}).waitFor();
  if (await page.locator('.result-card img').count() !== 0) throw new Error('HTML executed from scenario text');
  await page.locator('.result-card').getByText('<img src=x onerror=alert(1)>', {exact: true}).waitFor();
  checks.push('Edited case runs and HTML-like input renders as text');

  await page.getByLabel('Starting records, input and expected changes').fill('{bad JSON');
  await page.getByRole('button', {name: 'Run checks', exact: true}).click();
  await page.getByRole('alert').waitFor();
  if (!(await page.getByRole('alert').innerText()).includes('not valid JSON')) throw new Error('Missing input error');
  checks.push('Invalid JSON displays an error without a result');

  await page.getByLabel('Scenario', {exact: true}).selectOption('research');
  await page.getByRole('button', {name: 'Run checks', exact: true}).click();
  await page.getByText('1 passed / 2 failed', {exact: true}).waitFor();
  await page.getByRole('heading', {name: 'wrong-provenance', exact: true}).waitFor();
  checks.push('Research comparison runs through the same endpoint');

  await page.getByLabel('Scenario', {exact: true}).selectOption('orders');
  await page.locator('#editor summary').click();
  await page.getByRole('button', {name: 'Run checks', exact: true}).click();
  await page.getByText('1 passed / 2 failed', {exact: true}).waitFor();
  await page.evaluate(() => window.scrollTo(0, 0));
  const screenshots = path.join(root, 'docs', 'screenshots');
  fs.mkdirSync(screenshots, {recursive: true});
  await page.screenshot({path: path.join(screenshots, 'web-runner.png'), fullPage: true});
  await page.setViewportSize({width: 390, height: 844});
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error('Mobile overflow');
  await page.screenshot({path: path.join(screenshots, 'web-mobile.png'), fullPage: true});
  checks.push('Desktop and 390px mobile layouts render without horizontal overflow');
  if (errors.length) throw new Error(errors.join('\n'));
  const evidence = {version: '0.1.1', checked_at: new Date().toISOString(), environment: 'local HTTP server using the Vercel handler',
    deployed_on_vercel: false, browser: await browser.version(), passed: true, checks, page_errors: errors,
    desktop_viewport: {width: 1440, height: 1100}, mobile_viewport: {width: 390, height: 844}};
  fs.writeFileSync(path.join(root, 'reports', 'web-checks.json'), JSON.stringify(evidence, null, 2) + '\n');
  await browser.close();
  console.log(JSON.stringify(evidence, null, 2));
}
main().catch(error => { console.error(error); process.exit(1); });
