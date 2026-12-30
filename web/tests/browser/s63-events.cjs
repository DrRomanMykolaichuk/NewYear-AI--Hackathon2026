// Local contract checks. No live credentials or shared runs.
const assert=require('node:assert/strict');
const path=require('node:path');
const {chromium}=require('playwright');
const {randomUUID}=require('node:crypto');
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.CHROMIUM});
  try{
    const page=await browser.newPage({viewport:{width:375,height:800}});
    page.setDefaultTimeout(4000);
    const parent={run_id:randomUUID(),scenario:{id:'grant-01'},mode:'standard',revision:4,
      my_role:'head',manual:{status:'fixed'},negotiation:{status:'ready'},plans_visible:true};
    const child={...parent,run_id:randomUUID(),revision:1};
    const link={parent_run_id:parent.run_id,child_run_id:child.run_id,event_version:'event-v1',
      event_code:'budget_cut',changes:{budget:{before:12,after:10}}};
    let event=null,denied=false,analysis=0;
    const posts=[];
    await page.route('**/*',route=>{
      const r=route.request(),url=new URL(r.url());
      if(url.pathname==='/')return route.fulfill({contentType:'text/html',body:'<!doctype html><section id="manual-board"></section>'});
      if(url.pathname.endsWith('.css'))return route.fulfill({path:path.resolve(__dirname,'../../assets/s63-events.css')});
      if(denied)return route.fulfill({status:403,json:{detail:'forbidden'}});
      if(url.pathname.endsWith('/analysis'))analysis++;
      if(url.pathname.endsWith('/events')){
        posts.push([r.headers()['idempotency-key'],r.postDataJSON()]);
        if(posts.length===1)return route.abort();
        event=link;
        return route.fulfill({status:201,json:child});
      }
      if(event&&url.pathname.endsWith('/event'))return route.fulfill({json:event});
      return route.fulfill({status:404,json:{detail:'not_found'}});
    });
    async function mount(run){
      await page.goto('https://stage.test/');
      await page.addScriptTag({path:path.resolve(__dirname,'../../s63-events.js')});
      await page.evaluate(r=>EventBoard.mount(r,'en',()=>{EventBoard.reset();window.denied=true}),run);
    }
    const choices=page.locator('[data-event]');
    await mount({...parent,my_role:'education'});
    await page.getByText(/A link will appear/).waitFor();
    assert.equal(await choices.count(),0);
    await mount(parent);
    await choices.first().waitFor();
    assert.equal(await choices.count(),5);
    await page.locator('[data-event=budget_cut]').click();
    const apply=page.getByText('Apply event');
    assert(await apply.isDisabled());
    await page.getByRole('checkbox').check();
    await apply.evaluate(b=>{b.click();b.click()});
    await page.getByText('Recover by key').waitFor();
    assert.equal(posts.length,1);
    await mount(parent);
    await page.getByText('Recover by key').click();
    await page.getByText('Retry with the same key').click();
    await page.getByText(/Open new stage/).waitFor();
    assert.equal(posts.length,2);
    assert.deepEqual(posts[0],posts[1]);
    assert.match(posts[0][0],/^[a-f0-9-]{36}$/);
    assert.deepEqual(posts[0][1],{expected_revision:4,event_code:'budget_cut'});
    assert.equal(page.url(),'https://stage.test/');
    assert.equal(await page.locator('a').getAttribute('href'),'/?run='+child.run_id);
    await mount({...child,plans_visible:false,my_role:'education'});
    await page.getByText(/Comparison opens/).waitFor();
    assert.equal(analysis,0);
    assert.equal(await choices.count(),0);
    event={...link,changes:{}};
    await mount(parent);
    await page.getByText(/Stage check failed/).waitFor();
    assert.equal(await choices.count(),0);
    denied=true;
    await mount(parent);
    await page.waitForFunction(()=>window.denied);
    assert.equal(await page.locator('#stage63:visible').count(),0);
    console.log('PASS S6.3 roles, confirmation, double click, key recovery, hidden plans, invalid event, 403');
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
