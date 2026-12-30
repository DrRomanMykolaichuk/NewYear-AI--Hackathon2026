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
   const card=page.locator('.d-task[data-id="G1"]'),pool=page.locator('[data-action="pool"]');
   const dest=page.locator('[data-drop="staff"][data-staff=P1][data-window="1"]');
   const focused=()=>page.waitForFunction(()=>document.activeElement?.dataset?.id==="G1");
   await card.waitFor();
   assert.match(await page.locator(".d-metrics").innerText(),/Не застосовується/);
   if(width===375){
    await card.tap();await page.locator('[data-action="assign"]').tap();
   }else{
    await dest.evaluate(e=>e.scrollIntoView({block:"start"}));
    await card.dragTo(dest);
   }
   await dest.locator('[data-id="G1"]').waitFor();await focused();
   assert.match(await page.locator(".d-metrics").innerText(),/1\/1/);
   await pool.press("Enter");await page.locator('.d-pool [data-id="G1"]').waitFor();await focused();
   await page.locator('[data-action="assign"]').press("Enter");
   await dest.locator('[data-id="G1"]').waitFor();await focused();
   await page.waitForTimeout(2200);await focused();
   await page.locator('[data-lang=en]').first().click();
   await page.locator('[data-key=step-3]').click();
   assert.equal(await page.locator(".lab-cell").count(),10);
   assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
   assert.deepEqual(errors,[]);console.log("PASS",width,"G1, focus, denominator, keyboard, EN, heat map");
   await ctx.close();
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
