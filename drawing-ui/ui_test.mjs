import { chromium } from 'playwright';
import fs from 'node:fs/promises';
const native=Boolean(process.env.DS_CDP);
const browser=native?await chromium.connectOverCDP(process.env.DS_CDP):await chromium.launch({headless:true});
const context=native?browser.contexts()[0]:await browser.newContext({viewport:{width:1440,height:900},deviceScaleFactor:1});
let page=native?context.pages()[0]:await context.newPage();
const output=process.env.DS_SCREENSHOTS||'../screenshots';
await fs.mkdir(output,{recursive:true});
try{
  if(!native)await page.goto('http://127.0.0.1:8765');
  await page.getByRole('button',{name:/Porównaj rewizje/}).waitFor({timeout:90000});
  const run=page.getByRole('button',{name:/Porównaj rewizje/});
  await page.waitForFunction(()=>!Array.from(document.querySelectorAll('button')).find(b=>b.textContent.includes('Porównaj rewizje')).disabled,{timeout:90000});
  await page.screenshot({path:output+'/01-porownanie.png'});
  await run.click();
  const confirm=page.getByRole('button',{name:'Zatwierdź',exact:true});
  // Automatic proposals can require acceptance, then a second run.
  await Promise.race([page.getByRole('button',{name:'Różnice',exact:true}).waitFor({timeout:90000}),confirm.waitFor({timeout:90000})]);
  if(await confirm.isVisible()){await confirm.click();await run.click();}
  await page.getByRole('button',{name:'Różnice',exact:true}).waitFor({timeout:90000});
  await page.locator('.drawing image').first().waitFor({timeout:90000});
  await page.screenshot({path:output+'/02-roznice.png'});
  async function mode(n){await page.getByRole('button',{name:n,exact:true}).click();await page.locator('.mode-buttons button.chosen').filter({hasText:n}).waitFor({timeout:90000});}
  await mode('Obok siebie');
  if(await page.locator('.comparison-view svg').count()!==2)throw Error('Missing aligned two-pane view');
  const srcs=await page.locator('.comparison-view image').evaluateAll(xs=>xs.map(x=>x.getAttribute('href')));
  if(srcs.length!==2||srcs.some(s=>!s?.startsWith('data:image/png;base64,')))throw Error('No real source layers');
  await page.screenshot({path:output+'/03-obok-siebie.png'});
  await mode('Nakładanie');
  await page.getByRole('slider',{name:'Przezroczystość B'}).fill('70');
  if(await page.locator('.comparison-view image').last().getAttribute('opacity')!=='0.7')throw Error('Blend not reactive');
  await page.screenshot({path:output+'/04-nakladanie.png'});
  await mode('Suwak');
  await page.getByRole('slider',{name:'Położenie suwaka'}).fill('63');
  if(await page.locator('.comparison-view clipPath rect').getAttribute('width')==='0')throw Error('Missing split clip');
  const slider=page.getByRole('slider',{name:'Granica rewizji na arkuszu'});
  const positions=await slider.evaluate(svg=>{
    const vb=svg.viewBox.baseVal,m=svg.getScreenCTM();
    const point=(ratio)=>{const p=new DOMPoint(vb.x+vb.width*ratio,vb.y+vb.height*.5).matrixTransform(m);return {x:p.x,y:p.y};};
    return [point(.3),point(.74)];
  });
  await page.mouse.move(positions[0].x,positions[0].y);
  await page.mouse.down();await page.mouse.move(positions[1].x,positions[1].y,{steps:10});await page.mouse.up();
  const actual=Number(await slider.getAttribute('aria-valuenow'));
  if(Math.abs(actual-74)>2)throw Error('Direct sheet wipe drag failed: '+actual);
  await slider.focus();await page.keyboard.press('ArrowLeft');
  if(Number(await slider.getAttribute('aria-valuenow'))>=actual)throw Error('Wipe keyboard failed');
  await page.screenshot({path:output+'/05-suwak.png'});
  await page.getByRole('button',{name:/Maksymalizuj podgląd/}).click();
  await page.locator('.results-workspace.expanded').waitFor();
  if(await page.locator('.result-side').isVisible())throw Error('Sidebar not hidden');
  await page.screenshot({path:output+'/06-maksymalizacja.png'});
  await page.keyboard.press('Escape');
  if(await page.locator('.results-workspace.expanded').count())throw Error('Escape did not restore preview');
  await mode('Migawka');
  const first=await page.locator('.comparison-view image').first().getAttribute('href');
  await page.waitForFunction(s=>document.querySelector('.comparison-view image')?.getAttribute('href')!==s,first,{timeout:5000});
  await mode('Stara rewizja');
  await mode('Nowa rewizja');
  await mode('Różnice');
  console.log('PASS: 7 interactive modes, real layers, blend, split, blink');
}finally{await browser.close();}
