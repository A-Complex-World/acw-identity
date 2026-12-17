'use strict';
const byId = id => document.getElementById(id);
const set = (id,text) => { byId(id).textContent = text; };
const show = id => { for(const el of ['progress','request','receipt']) byId(el).hidden = el !== id; };
const value = location.hash.slice(1);
const pickup = location.pathname === '/return';
history.replaceState(null,'',location.pathname);
let interval, refresh, requesting = false, closed = false, busy = false;
const labels = {given_name:'First name',family_name:'Last name',birth_date:'Date of birth',age_over_18:'18 or older'};
const outcomes = {
  simulated:['Simulation complete','You shared sample data with the ACW test console. No real identity was checked.'],
  sandbox_verified:['Wallet test complete','The sandbox accepted the requested test credentials. You can close this page.'],
  cancelled:['Session cancelled','The operator cancelled this request. You can close this page.'],
  declined:['Request declined','This session is closed. You can close this page.'],
  failed:['Check unsuccessful','The test could not be completed. Ask for a new session.'],
  expired:['Session expired','Ask for a new link to start another test.']
};
async function post(path,body){
  const res = await fetch('/flow/'+path,{method:'POST',headers:{'Content-Type':'application/json'},
    credentials:'same-origin',cache:'no-store',body:JSON.stringify(body)});
  const data = await res.json();
  if(!res.ok){
    const error=new Error(data.detail || 'Request unavailable.');
    error.status=res.status;
    throw error;
  }
  return data;
}
function finish(title,body,ok=false,retry=false){
  if(closed) return;
  closed=true;
  clearInterval(interval); clearInterval(refresh);
  byId('qr').removeAttribute('src');
  for(const id of ['wallet','alternate']) byId(id).removeAttribute('href');
  byId('fields').replaceChildren();
  set('outcome',title);set('message',body);set('mark',ok?'✓':'–');
  byId('mark').classList.toggle('ok',ok);
  byId('retry').hidden=!retry;
  show('receipt');byId('receipt').focus();
}
function result(info){
  if(!outcomes[info.status]) return false;
  finish(...outcomes[info.status],['simulated','sandbox_verified'].includes(info.status));
  return true;
}
async function check(){
  if(requesting||closed||busy||document.hidden) return;
  requesting=true;
  try { result(await post('view',{ticket:value})); }
  catch { /* Transient network errors cannot change the outcome. */ }
  finally { requesting=false; }
}
async function choose(action){
  if(busy||closed) return;
  busy=true;
  byId('accept').disabled=byId('decline').disabled=true;
  try {
    const data=await post('choose',{ticket:value,action});
    if(result(data)||closed) return;
    if(action==='wallet' && /^(openid4vp|eu-eaap):\/\/\?/.test(data.wallet_url)){
      const link=byId('wallet');
      link.href=data.wallet_url;
      link.hidden=false;byId('accept').hidden=true;
      if(data.wallet_url.startsWith('openid4vp://?')){
        // Use a real tap after fetch so Safari has an active user gesture.
        // Both links carry the same one-time request and browser binding.
        const alternate=byId('alternate');
        alternate.href='haip-vp:'+data.wallet_url.slice('openid4vp:'.length);
        link.textContent='Open d-you';
        set('note','Tap Open d-you and confirm the prompt. After sharing, return to this browser.');
        link.onclick=()=>{
          alternate.hidden=false;
          set('note','If d-you did not open, try the alternate link. Only continue in the d-you sandbox app.');
        };
        return;
      }
      set('note','If the wallet did not open, tap below on a phone with a compatible test wallet. Return in this browser.');
      link.click();
    } else throw new Error('Unable to open the wallet.');
  } catch(e) {finish('Request unavailable',e.message,false,true);}
  finally {busy=false;byId('accept').disabled=byId('decline').disabled=false;}
}
async function openSession(){
  if(!/^vrf_[\w-]{24}\.[a-f0-9]{64}$/.test(value))
    return finish('Open the original link','Use the complete link provided for this test session.');
  const info=await post('view',{ticket:value});
  const sim=info.provider==='simulator',age=info.type==='age_over_18';
  set('mode',sim?'Simulator':'EUDI sandbox');
  if(result(info))return;
  set('heading',info.type==='pid_name'?'Confirm your name':age?'Confirm your age':'Confirm your identity');
  set('subtitle',info.type==='pid_name'?'Share your test name for an organisation credential demo. This does not verify company authority.':sim?'Test what a wallet would share with ACW Identity. The details below are fictional.':
    'ACW Identity is requesting test credentials for '+(age?'an age check.':'a customer onboarding test.'));
  set('scope',sim?'Sample information':'Requested information');
  byId('fields').replaceChildren();
  for(const name of info.required_claims){
    const row=document.createElement('div'),label=document.createElement('dt'),data=document.createElement('dd');
    label.textContent=labels[name];data.textContent=sim?(info.example[name]===true?'Yes':info.example[name]):'Required';
    row.append(label,data);byId('fields').append(row);
  }
  set('note',sim?'The operator can view the sample values for up to five minutes.':
    'Use your default browser. If you used iPhone Code Scanner, rescan with the Camera app before continuing. The operator can view shared test data for five minutes.');
  set('accept',sim?'Share test data':'Continue on this phone');
  byId('accept').onclick=()=>choose(sim?'simulate':'wallet');
  byId('decline').onclick=()=>choose('decline');
  const tick=()=>{
    const s=Math.ceil((Date.parse(info.expires_at)-Date.now())/1000);
    set('timer',s>0?'Link expires in '+Math.floor(s/60)+':'+String(s%60).padStart(2,'0'):'Checking link status…');
    if(s<=0)check();
  };
  tick();interval=setInterval(tick,1000);refresh=setInterval(check,3500);
  show('request');
  if(!sim && window.matchMedia('(min-width: 700px)').matches) {
    try {
      const {qr}=await post('qr',{ticket:value});
      if(!closed){byId('qr').src=qr;byId('handover').hidden=false;}
    }catch{ /* Always keep the same-device option available. */ }
  }
}
async function receive(){
  set('mode','EUDI sandbox');
  set('progress','Checking the wallet response…');
  const [state,code,...extra]=value.split('.');
  if(!state||!code||extra.length) return finish('Incomplete return link','Please restart the check with a new session.');
  for(let i=0;i<5;i++){
    const info=await post('pickup',{state,code});
    if(result(info)) return;
    await new Promise(resolve=>setTimeout(resolve,1200));
  }
  finish('Unable to finish','Please start a new session.');
}
function start(){
  closed=false;show('progress');
  (pickup?receive():openSession()).catch(e=>{
    if(pickup && e.status===403){
      return finish('Browser session unavailable','We could not match this return to the browser that opened the wallet. Ask for a new QR code and scan it with the Camera app. Open the link in a regular tab in your default browser. On iPhone, skip Code Scanner in Control Center.');
    }
    finish('Request unavailable',e.message,false,true);
  });
}
byId('retry').onclick=start;
document.addEventListener('visibilitychange',()=>{if(!pickup)check();});
start();
