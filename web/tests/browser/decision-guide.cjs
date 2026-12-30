/* Chromium + synthetic HTTP. No accounts or external requests. */
const {chromium}=require("playwright"), assert=require("node:assert/strict");
const fs=require("node:fs"),path=require("node:path");
const C=require("../../s32-core.js"),F=require("../../s3-fixtures.js");
const {makeServer}=require("../s32-manual.test.cjs");
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM});
 try{
  for(const width of [375,1280]){
   const ctx=await browser.newContext({viewport:{width,height:870},hasTouch:width===375});
   const page=await ctx.newPage(),errors=[],server=makeServer(C,F);
   const r=await C.api(server.fetch).create("grant-01");
   page.on("pageerror",e=>errors.push(e.message));
   page.setDefaultTimeout(6500);
   await page.route("**/*",async route=>{
    const req=route.request(),p=new URL(req.url()).pathname;
    if(!p.startsWith("/api/")){
     const file=path.join(__dirname,"../..",p==="/"?"index.html":p);
     return fs.existsSync(file)?route.fulfill({path:file}):route.fulfill({status:404});
    }
    const res=await server.fetch(p,{method:req.method(),body:req.postData()??undefined});
    return route.fulfill({status:res.status,json:await res.json()});
   });
   await page.goto("https://board.test/?run="+r.run_id);
   const open=k=>page.locator('[data-view="'+k+'"]').click();
   const panel=page.locator('#guide-panel');
   const dismiss=()=>panel.locator('[data-do=close]').click();
   await open('tour');
   await panel.locator('.forward').click();
   assert.match(await panel.innerText(),/2 \/ /);
   await page.keyboard.press("Escape");
   await open('help');
   assert.match(await panel.innerText(),/Лавандовий/);
   await dismiss();
   await page.locator('[data-plan=B]').first().click();
   await open('report');
   assert.match(await panel.innerText(),/План B · Попередній/);
   assert.equal(await panel.locator("progress").count(),4);
   await dismiss();
   await open("show");
   await page.keyboard.press("ArrowRight");
   assert.match(await panel.innerText(),/Порівняння стратегій/);
   await page.keyboard.press("ArrowRight");
   assert.match(await panel.innerText(),/План B/);
   assert.ok(await panel.evaluate(e=>e.scrollWidth<=e.clientWidth));
   await dismiss();
   await page.locator('[data-lang=en]').first().click();
   await open("history");
   assert.equal(await panel.locator("details").count(),1);
   await page.evaluate(r=>{
     const approved={...r,revision:r.revision+1,status:"approved",result:{plan_id:"A",reason:"<b>approved</b>"}};
     DecisionGuide.mount(approved,"en","B");
     DecisionGuide.mount(approved,"en","B");
   },r);
   assert.equal(await panel.locator("details").count(),2);
   assert.match(await panel.innerText(),/<b>approved<\/b>/);
   await dismiss();
   await open("report");
   assert.match(await panel.innerText(),/Plan A · Approved/);
   await page.evaluate(r=>DecisionGuide.mount({...r,plans_visible:false,proposals:[]},"en","A"),r);
   assert.equal(await panel.innerText(),"");
   assert.equal(await page.locator("[data-view]").count(),2);
   await page.evaluate(()=>DecisionGuide.reset());
   assert.equal(await page.locator("[data-view]").count(),0);
   assert.deepEqual(errors,[]);
   console.log("PASS",width,"guide, report, slides, history, help, reset");
   await ctx.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
