// Cloudflare Worker. All credentials belong in Worker secrets.
const aliases = {analysis:'analysis',signal:'signal',news:'news',performance:'performance',
  status:'status',price:'price',daily:'1d',weekly:'1w',m15:'15m',m30:'30m',h1:'1h',h4:'4h',h12:'12h',
  '15m':'15m','30m':'30m','1h':'1h','4h':'4h','12h':'12h','1d':'1d','1w':'1w','تحلیل':'analysis'};
async function dispatch(env, command) {
  if (!env.GH_TOKEN || !/^[\w.-]+\/[\w.-]+$/.test(env.GH_REPO)) return false;
  const r=await fetch('https://api.github.com/repos/'+env.GH_REPO+'/actions/workflows/eth-alert.yml/dispatches',{
    method:'POST',headers:{Authorization:'Bearer '+env.GH_TOKEN,Accept:'application/vnd.github+json',
      'User-Agent':'ETH-telegram-v4','Content-Type':'application/json'},
    body:JSON.stringify({ref:env.GH_BRANCH||'main',inputs:{command}})});
  return r.ok;
}
export default {
  async scheduled(event,env,ctx) {
    ctx.waitUntil(dispatch(env,'auto').then(ok=>{if(!ok)throw Error('Dispatch failed')}));
  },
  async fetch(req,env) {
    if(req.method!=='POST'||new URL(req.url).pathname!=='/telegram'||!env.HOOK_SECRET||
       req.headers.get('X-Telegram-Bot-Api-Secret-Token')!==env.HOOK_SECRET)
      return new Response('Forbidden',{status:403});
    const m=(await req.json()).message;
    if(!m||m.chat?.type!=='private'||String(m.chat.id)!==env.TELEGRAM_CHAT_ID||
       m.from?.id!==m.chat.id||!m.text||Math.abs(Date.now()/1000-m.date)>180)
      return new Response('ok');
    const reply=text=>Response.json({method:'sendMessage',chat_id:m.chat.id,text});
    const key=m.text.trim().toLowerCase().replace(/^\//,'').split(/[ @]/)[0];
    if(!Object.hasOwn(aliases,key))return reply('/analysis /signal /price /news /status /performance /m15 /m30 /h1 /h4 /h12 /daily /weekly');
    const cmd=aliases[key];
    if(cmd==='price'){
      try{
        const r=await fetch('https://fapi.binance.com/fapi/v1/ticker/price?symbol=ETHUSDT',{signal:AbortSignal.timeout(3000)});
        const p=await r.json();
        if(r.ok&&Number(p.price)>0&&Math.abs(Date.now()-Number(p.time))<90000)
          return reply('ETHUSDT · '+Number(p.price).toFixed(2)+' USDT | Binance');
      }catch{}
    }
    try{
      if(await dispatch(env,cmd))return reply('درخواست '+cmd+' ثبت شد. نتیجه پس از اجرای GitHub ارسال می‌شود.');
    }catch{}
    return reply('اجرای GitHub شروع نشد. دسترسی توکن، شاخه و نام مخزن را بررسی کن.');
  }
};
