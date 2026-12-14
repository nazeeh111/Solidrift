// Exercise the generated site, saved native case, and self-contained reader.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {createHash} = require('node:crypto');
const {chromium} = require('playwright-core');
const axe = require('axe-core');

const base = 'http://127.0.0.1:4481/';
const folder = process.argv[2];
const demo = fs.readFileSync(path.join(folder,'demo/report.json'));
const original = fs.readFileSync('docs/presentation/case/report.json');
const digest = data => createHash('sha256').update(data).digest('hex');

async function checkDownload(page, expected) {
  await page.waitForFunction(hash=>document.getElementById('identity').innerText.includes(hash),digest(expected));
  const [file] = await Promise.all([page.waitForEvent('download'),page.locator('#download-json').press('Enter')]);
  assert.deepEqual(fs.readFileSync(await file.path()), expected);
}
async function audit(page, width) {
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth), width);
  await page.evaluate(axe.source);
  const violations = await page.evaluate(async()=>{
    const result = await axe.run({runOnly: {
      type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa','wcag22aa'],
    }});
    return result.violations.map(v=>[v.id,v.nodes.map(n=>[n.target,n.failureSummary])]);
  });
  assert.deepEqual(violations, []);
}
async function inspect(browser, width) {
  const page = await browser.newPage({viewport:{width,height:900},reducedMotion:'reduce'});
  const errors = [];
  page.on('pageerror',error=>errors.push(error.message));
  const response = await page.goto(base);
  assert.equal(response.status(),200);
  assert.equal(await response.text(), fs.readFileSync(path.join(folder,'index.html'),'utf8'));
  await page.locator('#download-json:enabled').waitFor();
  assert.equal(await page.locator('#triangles').innerText(),'132');
  await audit(page,width);
  const first = page.locator('#patch-vertices button').first();
  assert.equal(await page.locator('#patch-vertices button').count(),13);
  await first.press('Enter');
  assert.equal(await page.locator('#input:focus').count(),1);
  assert.equal(await page.locator('#triangles').innerText(),'12');
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('r');
  await audit(page,width);
  await page.screenshot({path:'work/screens/'+width+'-witness.png',fullPage:true});
  await page.locator('#locate').press('Enter');
  assert.equal(await page.locator('#triangles').innerText(),'132');
  assert.match(await page.locator('#selection').innerText(),/indices.*step 60/);
  await page.locator('#locate').press('Enter');
  assert.equal(await page.locator('#triangles').innerText(),'12');
  await page.locator('#step').press('ArrowLeft');
  assert.match(await page.locator('#output-title').innerText(),/not stored/);
  await page.locator('button[data-stage="repaired"]').press('Enter');
  assert.equal(await page.locator('#fault').innerText(),'Comparison accepted');
  await page.locator('button[data-stage="undo"]').press('Enter');
  assert.match(await page.locator('#output-title').innerText(),/missing again/);
  await checkDownload(page,demo);
  await page.locator('#file').setInputFiles({name:'original.json',mimeType:'application/json',buffer:original});
  await checkDownload(page,original);
  await first.press('Enter');
  const selection = await page.locator('#selection').textContent();
  const patch = JSON.parse(original);
  patch.repair.accepted.patch[0].vertex=1;
  await page.locator('#file').setInputFiles({name:'inconsistent.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(patch))});
  await page.getByText(/Patch entries differ/).waitFor();
  assert.equal(await page.locator('#selection').textContent(),selection);
  assert.equal(await page.locator('#triangles').innerText(),'12');
  await checkDownload(page,original);
  const bad = JSON.parse(original);
  bad.reduction.operands[0].ancestry[0].cluster.push(999);
  await page.locator('#file').setInputFiles({name:'invalid.json',mimeType:'application/json',buffer:Buffer.from(JSON.stringify(bad))});
  await page.getByText(/ancestry.*previous report/).waitFor();
  assert.match(await page.locator('#error').innerText(),/ancestry.*previous report/);
  await checkDownload(page,original);
  await page.goto(base+'demo/report.html');
  await checkDownload(page,demo);
  assert.deepEqual(errors,[]);
  await page.close();
  console.log('Verified source projection, stale evidence, keyboard, exact download and WCAG axe tags at '+width+'px');
}
(async()=>{
  fs.mkdirSync('work/screens',{recursive:true});
  const browser = await chromium.launch({channel:'chrome'});
  try {
    for(const width of [320,390,768,1440]) await inspect(browser,width);
  } finally {
    await browser.close();
  }
})().catch(error=>{console.error(error);process.exitCode=1;});
