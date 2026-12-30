const {chromium}=require('playwright'),assert=require('node:assert/strict'),path=require('node:path');
const C=require('../../s32-core.js'),F=require('../../s3-fixtures.js'),{makeServer}=require('../s32-manual.test.cjs');
(async()=>{
 const browser=await chromium.launch({executablePath:process.env.CHROMIUM,args:['--no-sandbox']});
 try{
 for(const width of [375,1280]){
  const ctx=await browser.newContext({viewport:{width,height:850}}),server=makeServer(C,F);
  const errors=[];let key,id,posts=0;
  ctx.on('page',p=>{p.on('pageerror',e=>{errors.push(e);console.error(e)});p.on('dialog',d=>d.accept());p.setDefaultTimeout(6000)});
  await ctx.route('**/*',async route=>{
   const req=route.request(),url=new URL(req.url()),p=url.pathname;
   if(!p.startsWith('/api/')){
    const file=path.join(__dirname,'../..',p==='/'?'index.html':p);
    return require('fs').existsSync(file)?route.fulfill({path:file}):route.fulfill({status:404});
   }
   const k=req.headers()['idempotency-key'];
   if(p.endsWith('/run-creations/current')){
    assert.equal(k,key);
    return id?route.fulfill({json:server.runs[id].run}):route.fulfill({status:404,json:{detail:'not_found'}});
   }
   if(p==='/api/v2/runs'&&JSON.parse(req.postData()).mode==="standard"){
    posts++;assert.ok(k);key??=k;assert.equal(key,k);
    if(width===375&&posts===1)return route.abort();
   }
   const res=await server.fetch(p,{method:req.method(),body:req.postData()??undefined}),json=await res.json();
   if(p==='/api/v2/runs'&&JSON.parse(req.postData()).mode==="standard"){id=json.run_id;if(width===1280)return route.abort()}
   return route.fulfill({status:res.status,json});
  });
  const a=await ctx.newPage(),b=await ctx.newPage();
  const act=(p,name)=>p.locator('[data-action="'+name+'"]');
  await a.goto('https://board.test/');
  await a.locator('#start-run').click();
  await a.getByText('Відновити спробу',{exact:true}).waitFor();
  await a.reload();await a.getByText('Відновити спробу',{exact:true}).click();
  if(width===375)await a.getByText('Повторити той самий запит',{exact:true}).click();
  await act(a,'copyA').waitFor();assert.equal(posts,width===375?2:1);assert.equal(Object.keys(server.runs).length,1);
  assert.equal(await a.locator('.department-emblem img').evaluate(i=>i.naturalWidth),1600);
  await b.goto(a.url());await act(b,'copyB').click();await b.waitForFunction(()=>document.querySelector('[data-action=save]:enabled'));
  await act(a,'copyA').click();await act(a,'save').click();
  await act(b,'keep').waitFor({timeout:5000});assert.ok(await act(b,'finalize').isDisabled());
  await act(a,'finalize').click();await act(b,'discard').waitFor({timeout:5000});
  assert.equal(await b.locator('.d-conflict pre').count(),2);
  assert.equal(server.runs[id].run.revision,1);
  assert.equal(await b.locator('#chat-link').getAttribute('href'),'/chat?run='+id);
  const hidden=await ctx.newPage();
  await hidden.goto('https://board.test/');
  await hidden.locator('input[value=human_first]').check();
  await hidden.locator('#start-run').click();
  await act(hidden,'save').waitFor();
  assert.ok(await hidden.locator('#chat-link').isHidden());
  assert.equal(await hidden.locator('#chat-link').getAttribute('href'),null);
  assert.equal(await hidden.locator('#plans button').count(),0);
  assert.equal(errors.length,0);console.log('PASS',width,'recovery + two tabs');await ctx.close();
 }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
