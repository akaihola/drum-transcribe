import fs from 'node:fs';
// Only sanitized request metadata leaves the process; never print full headers.
const seconds = Number(process.argv[3] || 180);
if (!Number.isInteger(seconds) || seconds < 1 || seconds > 600) throw Error('Duration must be 1–600 seconds');
const config = Object.fromEntries(fs.readFileSync(process.argv[2] || '.secrets.cloudflare-worker.env','utf8').split('\n').filter(l=>l.includes('=')&&!l.trim().startsWith('#')).map(l=>{const i=l.indexOf('=');return [l.slice(0,i),l.slice(i+1).replace(/^['"]|['"]$/g,'')]}));
const base=`https://api.cloudflare.com/client/v4/accounts/${config.CLOUDFLARE_ACCOUNT_ID}/workers/scripts/plokkaus-front/tails`;
const headers={Authorization:`Bearer ${config.CLOUDFLARE_API_TOKEN}`,'Content-Type':'application/json'};
const response=await fetch(base,{method:'POST',headers,body:'{}',signal:AbortSignal.timeout(15000)});
const created=await response.json();
if(!created.success){console.log(JSON.stringify({status:response.status,errors:created.errors}));process.exit(1)}
console.log(`Live Worker request logging started for ${seconds} seconds. Only browser, path and time are reported.`);
let count=0; const seen=new Map();
try {
 await new Promise((resolve)=>{
  const ws=new WebSocket(created.result.url, 'trace-v1');
  ws.addEventListener('open',()=>ws.send(JSON.stringify({debug:false})));
  ws.addEventListener('message',async event=>{
   try{
    const d=JSON.parse(typeof event.data === 'string' ? event.data : await event.data.text()), r=d.event?.request;
    if(!r)return;
    const u=new URL(r.url); if(u.hostname!=='plokkaus.vempai.men')return;
    const ua=r.headers?.['user-agent']??r.headers?.['User-Agent'];
    count++; if(!ua)return;
    const compatible=u.searchParams.get('playback')==='wav';
    const key=ua+' '+u.pathname+' '+compatible;
    if(!seen.has(key)){seen.set(key,true);console.log(JSON.stringify({time:d.eventTimestamp,method:r.method,path:u.pathname,compatible,userAgent:ua}));}
   }catch {console.log('Unparsed Worker event (contents withheld).')}
  });
  const stop = () => { clearTimeout(timer); ws.close(); resolve(); };
  ws.addEventListener('error',()=>{console.log('Worker WebSocket error.');stop()});
  process.once('SIGINT', stop);
  process.once('SIGTERM', stop);
  const timer = setTimeout(stop, seconds * 1000);
 });
} finally {
 const r=await fetch(base+'/'+created.result.id,{method:'DELETE',headers,signal:AbortSignal.timeout(15000)});
 console.log(JSON.stringify({requests:count,uniqueBrowserPaths:seen.size,tailDeleted:r.ok}));
}

// Native WebSocket close handshakes may leave a socket alive after deletion.
process.exit(0);
