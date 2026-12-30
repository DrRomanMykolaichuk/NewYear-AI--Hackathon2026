// Local synthetic transport only. No connection to user sessions.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {chromium} = require('playwright');
const C = require('../../s32-core.js');
const F = require('../../s3-fixtures.js');
const {makeServer} = require('../s32-manual.test.cjs');

(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM});
  try{
    for(const [width,role,hidden] of [[1280,'head',false],[375,'education',false],[320,'research',true],[768,'head',true],[1024,'research',false]]){
      const page=await browser.newPage({viewport:{width,height:850},reducedMotion:width===375?'reduce':'no-preference'});
      page.setDefaultTimeout(4000);
      const server=makeServer(C,F), errors=[];
      const run=await C.api(server.fetch).create('grant-01',hidden?'human_first':'standard');
      server.setRole(role);
      page.on('pageerror',err=>errors.push(err.message));
      await page.route('**/*',async route=>{
        const req=route.request(), url=new URL(req.url());
        assert.equal(url.origin,'https://board.test');
        if(url.pathname.startsWith('/api/')){
          const res=await server.fetch(url.pathname,{method:req.method(),body:req.postData()??undefined});
          return route.fulfill({status:res.status,json:await res.json()});
        }
        const file=path.join(__dirname,'../..',url.pathname==='/'?'index.html':url.pathname);
        return fs.existsSync(file)?route.fulfill({path:file}):route.fulfill({status:404});
      });
      await page.goto('https://board.test/?run='+run.run_id);
      await page.waitForSelector('#ws-study-action:visible');
      assert.equal(await page.locator('#nav details').count(),5);
      assert.equal(await page.locator('#nav a[href="#analytics"]:not([hidden])').count(),hidden?0:1);
      if(width<=900){
        await page.locator('#nav summary').last().click();
        await page.click('#ws-open');
      }else{
        await page.click('#ws-compact');
        await page.click('#ws-study-action');
      }
      const modal=page.locator('#ws-study');
      assert.equal(await modal.isVisible(),true);
      assert.equal(await page.locator('#ws-plan').count(),hidden?0:1);
      await page.click('#ws-start');
      await page.click('#ws-change');
      await page.click('#ws-event');
      await page.click('#ws-response');
      await page.click('#ws-start');
      if(!hidden){
        await page.selectOption('#ws-mode','2');
        for(const id of ['goal','tradeoff','adaptation','constraints'])await page.selectOption('#ws-'+id,'3');
        await page.click('#ws-record');
        const download=page.waitForEvent('download');
        await page.click('#ws-export');
        const content=fs.readFileSync(await (await download).path(),'utf8');
        assert.ok(!content.includes(run.run_id));
        const [row]=JSON.parse(content).rows;
        assert.equal(row.manualRevisions,1);
        assert.equal(row.totalScore,8);
        assert.equal(row.condition,'agent');
        assert.ok(row.reactionMs>=0 && row.observedMs>0);
        await page.click('#ws-undo');
        assert.equal(await page.locator('#ws-export').count(),0);
      }else assert.equal(await modal.locator('table,select,#ws-export').count(),0);
      await page.keyboard.press('Escape');
      await page.click('#ws-focus');
      assert.equal(await page.isVisible('#nav'),false);
      await page.keyboard.press('Escape');
      await page.waitForSelector('#nav:visible');
      await page.click('#ws-steel');
      await page.click('[data-lang=en]');
      await page.getByText('Training',{exact:true}).first().waitFor({state:'attached'});
      assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await page.click('#ws-study-action');
      await page.evaluate(()=>globalThis.BoardPolish.reset());
      assert.equal(await modal.innerText(),'');
      assert.deepEqual(errors,[]);
      console.log('PASS',width,role,hidden?'hidden':'published');
      await page.close();
    }
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
