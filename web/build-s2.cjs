// Rebuild standalone HTML after changing either JS source; --check verifies no drift.
const fs=require('node:fs'),path=require('node:path');
const p=n=>path.join(__dirname,n),read=n=>fs.readFileSync(p(n),'utf8');
const old=read('s2/index.html'),parts=['s2-core','s2-app'].map(n=>{const s=read(n+'.js').trimEnd();if(/<\/script/i.test(s))throw Error('Unsafe inline script closing tag');return '<script id="'+n+'-source">\n'+s+'\n</script>'});
const block='<!-- S2-JS-BEGIN -->\n'+parts.join('\n')+'\n<!-- S2-JS-END -->';
const pattern=/<!-- S2-JS-BEGIN -->[\s\S]*?<!-- S2-JS-END -->/;if(!pattern.test(old))throw Error('S2 markers missing');const next=old.replace(pattern,()=>block);
if(process.argv.includes('--check')){if(old!==next)throw Error('Inline bundle stale; run node web/build-s2.cjs');console.log('PASS: standalone HTML matches source files')}else fs.writeFileSync(p('s2/index.html'),next);
