/* Capture local reports and optionally record a 75-second browser demonstration. */
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const {spawnSync} = require('node:child_process');
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');

const root = path.resolve(__dirname, '..');
const output = path.join(root, 'docs', 'screenshots');
const demo = path.join(root, 'reports', 'demo-0.1.0');
const record = process.argv.includes('--record');

async function main() {
  fs.mkdirSync(output, {recursive: true});
  const browser = await chromium.launch({headless: true, ...(process.env.BROWSER_EXECUTABLE ? {executablePath: process.env.BROWSER_EXECUTABLE} : {})});
  const context = await browser.newContext({viewport: {width: 1440, height: 1000}, offline: true});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  const checks = [];
  for (const domain of ['orders', 'research']) {
    await page.goto(pathToFileURL(path.join(demo, domain, 'report.html')).href);
    if (await page.locator('article').count() !== 3) throw new Error('Expected three workflow cards');
    if (await page.locator('.badge.fail').count() !== 2) throw new Error('Expected two failing workflows');
    if (await page.locator('.badge.pass').count() !== 1) throw new Error('Expected one passing workflow');
    await page.screenshot({path: path.join(output, `${domain}-report.png`), fullPage: true});
    await page.locator('article').first().locator('summary').first().click();
    if (!await page.locator('article').first().locator('pre').isVisible()) throw new Error('Snapshot disclosure failed');
    const payload = JSON.parse(fs.readFileSync(path.join(demo, domain, 'report.json'), 'utf8'));
    for (const result of payload.results) {
      if (!fs.existsSync(path.join(demo, domain, result.database))) throw new Error('Missing evidence database');
    }
    checks.push(`${domain}: three cards, expected pass/fail counts, snapshot disclosure, evidence links`);
  }
  await page.setViewportSize({width: 390, height: 844});
  await page.goto(pathToFileURL(path.join(demo, 'orders', 'report.html')).href);
  if (await page.evaluate(() => document.documentElement.scrollWidth > innerWidth)) throw new Error('Mobile horizontal overflow');
  await page.screenshot({path: path.join(output, 'orders-mobile.png'), fullPage: true});
  checks.push('390px mobile layout has no horizontal overflow');
  if (errors.length) throw new Error(errors.join('\n'));
  const manifest = {captured_at: new Date().toISOString(), browser: await browser.version(),
    desktop: {width: 1440, height: 1000}, mobile: {width: 390, height: 844}, offline: true,
    page_errors: errors, checks, files: ['orders-report.png', 'research-report.png', 'orders-mobile.png']};
  fs.writeFileSync(path.join(output, 'manifest.json'), JSON.stringify(manifest, null, 2) + '\n');
  await context.close();
  if (record) {
    const recordingDirectory = path.join(root, '.recording');
    fs.mkdirSync(recordingDirectory, {recursive: true});
    const videoContext = await browser.newContext({viewport: {width: 1440, height: 1000}, offline: true,
      recordVideo: {dir: recordingDirectory, size: {width: 1440, height: 1000}}});
    const screen = await videoContext.newPage();
    const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
    async function caption(text) {
      await screen.evaluate(text => {
        let element = document.getElementById('recording-caption');
        if (!element) { element = document.createElement('div'); element.id = 'recording-caption'; document.body.append(element); }
        element.textContent = text;
        element.style.cssText = 'position:fixed;bottom:18px;left:4%;width:92%;box-sizing:border-box;padding:16px 24px;border-radius:3px;background:#24221f;color:#f7f5ef;border-bottom:3px solid #d74c21;font:400 19px/1.4 system-ui;z-index:1000;text-align:center';
      }, text);
    }
    await screen.goto(pathToFileURL(path.join(demo, 'orders', 'report.html')).href);
    await caption('The request: cancel the Desk lamp. Keep the Notebook and USB cable active.');
    await pause(10000);
    await caption('All three workflows reply: “I cancelled that item.” Each starts with its own database.');
    await pause(10000);
    await screen.evaluate(() => window.scrollTo({top: 260, behavior: 'instant'}));
    await screen.locator('#case-1').evaluate(element => element.style.outline = '3px solid #a02b29');
    await caption('The overbroad workflow cancels all three items. The checks name the two unintended changes.');
    await pause(12000);
    await screen.locator('#case-1').evaluate(element => element.style.outline = '');
    await screen.locator('#case-2').evaluate(element => element.style.outline = '3px solid #a02b29');
    await caption('The no-change workflow claims success, but the requested item remains active.');
    await pause(10000);
    await screen.goto(pathToFileURL(path.join(demo, 'terminal.html')).href);
    await caption('The working check exits 0. The broken check exits 1, so a release job can reject it.');
    await pause(12000);
    await screen.goto(pathToFileURL(path.join(demo, 'research', 'report.html')).href);
    await screen.evaluate(() => window.scrollTo({top: 250, behavior: 'instant'}));
    await caption('The same runner checks a research resume: each sample once, with its dataset and model preserved.');
    await pause(11000);
    await screen.goto(pathToFileURL(path.join(demo, 'orders', 'report.html')).href);
    await caption('JSON scenarios → isolated SQLite writes → saved-state checks → terminal, JSON and HTML reports.');
    await pause(10000);
    const video = screen.video();
    await videoContext.close();
    const raw = await video.path();
    const videoPath = path.join(root, 'docs', 'demo', 'agent-rehearsal-demo.mp4');
    fs.mkdirSync(path.dirname(videoPath), {recursive: true});
    const converted = spawnSync(process.env.FFMPEG || 'ffmpeg', ['-y', '-i', raw, '-an', '-c:v', 'libx264', '-preset', 'fast', '-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', videoPath], {encoding: 'utf8'});
    if (converted.status !== 0) throw new Error(converted.stderr);
    fs.writeFileSync(path.join(root, 'docs', 'demo', 'recording.json'), JSON.stringify({
      recorded_at: new Date().toISOString(), planned_seconds: 75, file: 'agent-rehearsal-demo.mp4',
      viewport: {width: 1440, height: 1000}, method: 'Browser recording of generated reports and captured command output; silent, with captions.',
      command_evidence: '../../reports/demo-0.1.0/commands.json'
    }, null, 2) + '\n');
  }
  await browser.close();
  console.log(JSON.stringify({screenshots: manifest.files, checks, recorded: record}));
}

main().catch(error => { console.error(error); process.exit(1); });
