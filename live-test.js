// runs index.html in jsdom against the real endpoints, enforcing the CORS header like a browser
const fs=require('fs');const {JSDOM}=require('jsdom');
const O='https://dukemint.github.io';
const realFetch=async(u)=>{if(!/^https:/.test(u)){const f=u.split('?')[0];return{ok:true,json:async()=>JSON.parse(fs.readFileSync(f))}}
 const r=await fetch(u,{headers:{Origin:O}});if(!r.ok)return r;const a=r.headers.get('access-control-allow-origin');if(a!=='*'&&a!==O)throw new Error('CORS '+u);return r};
const errs=[];const w=new JSDOM(fs.readFileSync('index.html','utf8'),{runScripts:'dangerously',url:O+'/x/',beforeParse(w){w.fetch=realFetch;w.AbortController=AbortController}}).window;
w.addEventListener('error',e=>errs.push(e.message));
setTimeout(async()=>{for(const n of w.eval('Object.keys(LIVE)')){try{const rows=await w.eval(`LIVE[${JSON.stringify(n)}]()`);console.log('LIVE OK',n,rows.length,JSON.stringify(rows.slice(0,3)))}catch(e){console.log('LIVE FAIL',n,e.message)}}
 w.document.getElementById('refresh').click();setTimeout(()=>{console.log('LIVE NOTE',w.document.getElementById('live-note').textContent,'|',w.document.getElementById('refresh').textContent,JSON.stringify(errs));process.exit(0)},25000)},1000)
