import assert from 'node:assert/strict';
import worker from './worker.mjs';
const env={GH_REPO:'owner/demo',GH_TOKEN:'fake',HOOK_SECRET:'test',TELEGRAM_CHAT_ID:'9'};
let calls=0;
globalThis.fetch=async(url,r)=>{calls++;assert.equal(JSON.parse(r.body).inputs.command,'4h');return new Response(null,{status:204})};
function run(id,secret,text='/h4') {
  return worker.fetch(new Request('https://test.invalid/telegram',{method:'POST',headers:{'X-Telegram-Bot-Api-Secret-Token':secret},
    body:JSON.stringify({message:{chat:{type:'private',id},from:{id},date:Date.now()/1000,text}})}),env)
}
assert.equal((await run(9,'bad')).status,403);
await run(8,'test');await run(9,'test','/connect');assert.equal(calls,0);
assert.equal((await (await run(9,'test')).json()).method,'sendMessage');assert.equal(calls,1);
console.log('worker checks passed');
