/* S3.2 generated markup checks. No real DOM layout/browser. */
const fs=require('node:fs'),path=require('node:path'),C=require('../s32-core.js'),M=require('../s32-manual.js'),F=require('../s3-fixtures.js'),{makeServer}=require('./s32-manual.test.cjs');
async function main(){
const html=fs.readFileSync(path.join(__dirname,'../index.html'),'utf8'),core=fs.readFileSync(path.join(__dirname,'../s32-core.js'),'utf8'),manual=fs.readFileSync(path.join(__dirname,'../s32-manual.js'),'utf8'),board=fs.readFileSync(path.join(__dirname,'../s32-board.js'),'utf8'),app=fs.readFileSync(path.join(__dirname,'../s32-app.js'),'utf8');
const env={DepartmentCore:C,ManualCore:M};new Function("globalThis",board)(env);const B=env.ManualBoard;
const server=makeServer(C,F),api=C.api(server.fetch);
let n=0;const ok=(v,msg)=>{if(!v)throw Error(msg);n++};
const root={innerHTML:"",querySelector:()=>null,querySelectorAll:()=>[]},ui={task:null,base:"A",staff:null,window:null,mobileStaff:null,drag:null};
for(const sid of C.ids){const run=await api.create(sid,"human_first"),s=new M.Session(run,api);await s.load();
B.mount(root,{run,session:s,lang:"uk",ui,refresh:()=>{}});ok(root.innerHTML.includes("Мій план D")&&!root.innerHTML.includes('data-action="copyA"')&&!root.innerHTML.includes('data-action="copyB"')&&!root.innerHTML.includes("d-comparison"),"human hidden");
ok((root.innerHTML.match(/data-task-card=/g)||[]).length===run.scenario.tasks.length,"unique cards");ok(root.innerHTML.includes('data-action="finalize" disabled'),"blank disabled");
B.mount(root,{run,session:s,lang:"en",ui,refresh:()=>{}});ok(root.innerHTML.includes("Human decision first")&&root.innerHTML.includes("Unassigned"),"EN");
server.setRole("research");const deputy=await api.read(run.run_id);B.mount(root,{run:deputy,session:null,lang:"uk",ui,refresh:()=>{}});ok(root.innerHTML.includes("Завідувач готує")&&!root.innerHTML.includes('data-action="save"')&&!root.innerHTML.includes("d-comparison"),"deputy");server.setRole("head");
if(sid==="grant-01"){await s.move("E1","P1",1);ui.task="G1";B.mount(root,{run,session:s,lang:"uk",ui,refresh:()=>{}});ok(root.innerHTML.includes("Ризик зриву строку: G1")&&root.innerHTML.includes("target-late")&&root.innerHTML.includes("target-bad"),"risk");}
if(sid==="week-01"){await s.move("C1","P1",1);await s.save();await s.finalize();B.mount(root,{run:s.run,session:s,lang:"uk",ui,refresh:()=>{}});ok(root.innerHTML.includes("План D зафіксовано")&&root.innerHTML.includes('<th scope="col">D</th>')&&!root.innerHTML.includes('data-action="save"'),"published");}
const std=await api.create(sid),stds=new M.Session(std,api);await stds.load();B.mount(root,{run:std,session:stds,lang:"en",ui,refresh:()=>{}});ok(root.innerHTML.includes('data-action="copyA"')&&root.innerHTML.includes("D · private preview"),"standard");}
ok(!/s3-fixtures|s3-core\.js|s3-app\.js|S3Fixtures|DEMO-GRANT/.test(html),"live HTML no fixtures");
for(const code of [core,manual,board,app])ok(!/S3Fixtures|require\("\.\/s3-fixtures|DEMO-GRANT|DEMO-COURSE/.test(code),"live JS no fixture references");
console.log("PASS: "+n+" markup checks");
}
main().catch(e=>{console.error(e);process.exitCode=1});
