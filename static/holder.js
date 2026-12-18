'use strict';
const byId = id => document.getElementById(id);
const set = (id,text) => { byId(id).textContent = text; };
const show = id => { for(const el of ['progress','request','receipt']) byId(el).hidden = el !== id; };
const value = location.hash.slice(1);
const pickup = location.pathname === '/return';
const t = (en,de) => document.documentElement.lang === 'de' ? de : en;
function useGerman(){
  document.documentElement.lang='de';
  document.title='Nachweis · ACW Identity';
  set('mode',pickup?'EUDI Sandbox':'Testumgebung');
  set('progress',pickup?'Wallet-Antwort wird geprüft …':'Sitzung wird geöffnet …');
  set('warning','Nur Testausweise verwenden. Niemals echte Identitätsdaten teilen.');
  byId('qr').alt='Scannen, um diese Seite auf dem Smartphone zu öffnen';
  set('camera','Mit der Kamera-App scannen und die Wallet im Browser des Smartphones öffnen.');
  set('decline','Ablehnen');
  set('retry','Erneut versuchen');
  set('wallet','Test-Wallet öffnen');
  set('alternate','Alternativen d-you-Link ausprobieren');
}
if(!pickup && new URLSearchParams(location.search).get('lang')==='de') useGerman();
history.replaceState(null,'',location.pathname);
let interval, refresh, requesting = false, closed = false, busy = false;
const labels = {given_name:t('First name','Vorname'),family_name:t('Last name','Nachname'),
  street_address:t('Street and number','Straße und Hausnummer'),postal_code:t('Postcode','PLZ'),
  locality:t('City','Wohnort'),country:t('Country','Land'),birth_place:t('Place of birth','Geburtsort'),
  nationalities:t('Nationality','Staatsangehörigkeit'),
  birth_date:t('Date of birth','Geburtsdatum'),birth_name:t('Birth name','Geburtsname'),
  title:t('Doctoral degree','Doktorgrad'),region:'Region',issuing_authority:t('Issuer','Aussteller'),
  issuing_country:t('Issuing country','Ausstellerland'),source_document_type:t('Document type','Dokumentenart'),
  raw_eid_birth_date:t('Birth date (eID)','Geburtsdatum (eID)'),
  ...Object.fromEntries([12,13,14,16,18,21,65].map(age=>['age_over_'+age,age+t(' or older',' oder älter')]))};
const outcomes = {
  simulated:['Simulation complete','You shared sample data with the ACW test console. No real identity was checked.'],
  sandbox_verified:['Wallet test complete','The sandbox accepted the requested test credentials. You can close this page.'],
  sandbox_partial:['Some details were shared','Your test ID was verified. The demo shows the available fields on the original screen.'],
  cancelled:['Session cancelled','The operator cancelled this request. You can close this page.'],
  declined:['Request declined','This session is closed. You can close this page.'],
  failed:['Check unsuccessful','The test could not be completed. Ask for a new session.'],
  expired:['Session expired','Ask for a new link to start another test.']
};
const outcomesDE = {
  simulated:['Simulation abgeschlossen','Sie haben Beispieldaten mit der ACW-Testkonsole geteilt. Es wurde keine echte Identität geprüft.'],
  sandbox_verified:['Wallet-Test abgeschlossen','Der Testausweis wurde bestätigt. Sie können diese Seite schließen.'],
  sandbox_partial:['Daten teilweise übermittelt','Der Testausweis wurde geprüft. Die verfügbaren Angaben sehen Sie auf dem ursprünglichen Bildschirm.'],
  cancelled:['Sitzung abgebrochen','Der Anbieter hat die Anfrage abgebrochen. Sie können diese Seite schließen.'],
  declined:['Freigabe abgelehnt','Die Sitzung ist beendet. Sie können diese Seite schließen.'],
  failed:['Prüfung fehlgeschlagen','Der Test konnte nicht abgeschlossen werden. Bitte fordern Sie eine neue Sitzung an.'],
  expired:['Sitzung abgelaufen','Bitte fordern Sie einen neuen Link an.']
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
  const message=t(outcomes,outcomesDE)[info.status];
  if(!message) return false;
  finish(...message,['simulated','sandbox_verified'].includes(info.status));
  return true;
}
function unavailable(error){
  finish(t('Request unavailable','Anfrage nicht verfügbar'),
    t(error.message,'Bitte prüfen Sie die Verbindung oder fordern Sie eine neue Sitzung an.'),false,true);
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
    const data=await post('choose',{ticket:value,action,language:t('en','de')});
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
        link.textContent=t('Open d-you','d-you öffnen');
        set('note',t('Tap Open d-you and confirm the prompt. After sharing, return to this browser.',
          'Tippen Sie auf „d-you öffnen“ und bestätigen Sie die Anfrage. Kehren Sie danach in diesen Browser zurück.'));
        link.onclick=()=>{
          alternate.hidden=false;
          set('note',t('If d-you did not open, try the alternate link. Only continue in the d-you sandbox app.',
            'Falls d-you nicht startet, verwenden Sie den alternativen Link. Fahren Sie nur in der d-you Sandbox fort.'));
        };
        return;
      }
      set('note',t('If the wallet did not open, tap below on a phone with a compatible test wallet. Return in this browser.',
        'Falls die Wallet nicht startet, öffnen Sie den Link auf einem Gerät mit Test-Wallet. Kehren Sie in diesen Browser zurück.'));
      link.click();
    } else throw new Error('Unable to open the wallet.');
  } catch(e) {unavailable(e);}
  finally {busy=false;byId('accept').disabled=byId('decline').disabled=false;}
}
async function openSession(){
  if(!/^vrf_[\w-]{24}\.[a-f0-9]{64}$/.test(value))
    return finish(t('Open the original link','Originallink öffnen'),
      t('Use the complete link provided for this test session.','Verwenden Sie den vollständigen Link für diese Testsitzung.'));
  const info=await post('view',{ticket:value});
  const sim=info.provider==='simulator',age=info.type==='age_over_18',nameOnly=info.type==='pid_name';
  set('mode',sim?'Simulator':t('EUDI sandbox','EUDI Sandbox'));
  if(result(info))return;
  set('heading',nameOnly?t('Confirm your name','Namen bestätigen'):age?t('Confirm your age','Alter bestätigen'):
    t('Confirm your identity','Identität bestätigen'));
  set('subtitle',nameOnly?t('Share your test name for an organisation credential demo. This does not verify company authority.',
    'Teilen Sie Ihren Testnamen für eine Unternehmensdemo. Die Vertretungsbefugnis wird nicht geprüft.'):
    sim?t('Test what a wallet would share with ACW Identity. The details below are fictional.',
      'Testen Sie, welche Daten eine Wallet mit ACW Identity teilt. Alle Angaben sind fiktiv.'):
    t('ACW Identity is requesting test credentials for '+(age?'an age check.':'a customer onboarding test.'),
      'ACW Identity bittet um Testdaten für '+(age?'eine Altersprüfung.':'die Aufnahme als Neukunde.')));
  set('scope',sim?t('Sample information','Beispieldaten'):t('Requested information','Angeforderte Daten'));
  byId('fields').replaceChildren();
  for(const name of info.required_claims){
    const row=document.createElement('div'),label=document.createElement('dt'),data=document.createElement('dd');
    label.textContent=labels[name];
    data.textContent=sim?(info.example[name]===true?t('Yes','Ja'):info.example[name]):t('Required','Erforderlich');
    row.append(label,data);byId('fields').append(row);
  }
  set('note',sim?t('The operator can view the sample values for up to five minutes.',
    'Der Anbieter kann die Beispieldaten bis zu fünf Minuten lang einsehen.'):
    t('Use your default browser. If you used iPhone Code Scanner, rescan with the Camera app before continuing. The operator can view shared test data for five minutes.',
      'Verwenden Sie Ihren Standardbrowser. Falls Sie den iPhone-Codescanner benutzt haben, scannen Sie erneut mit der Kamera-App. Der Anbieter kann die Testdaten fünf Minuten lang einsehen.'));
  if(info.scenario) {
    const purpose = {
      overview:t('ACW requests all 23 test fields. Shared details appear for two minutes on the original screen. Only approve your own test.',
        'ACW fragt alle 23 Testfelder an. Die übermittelten Daten erscheinen für zwei Minuten auf dem ursprünglichen Bildschirm. Bestätigen Sie nur Ihre eigene Testanfrage.'),
      bank:t('Confirm your test identity for a sample bank application.', 'Bestätigen Sie Ihre Testidentität für einen fiktiven Kontoantrag.'),
      prefill:t('Your test name and birth date will appear on the screen that started the bank application. Only approve your own request.',
        'Ihr Testname und Ihr Geburtsdatum erscheinen auf dem Bildschirm, auf dem Sie den Kontoantrag gestartet haben. Bestätigen Sie nur Ihre eigene Anfrage.'),
      prefill_full:t('Shared test details will appear on the screen that started the bank application. Only approve your own request.',
        'Die übermittelten Testdaten erscheinen auf dem Bildschirm, auf dem Sie den Kontoantrag gestartet haben. Bestätigen Sie nur Ihre eigene Anfrage.'),
      shop:t('ACW checks the test birth date. The shop receives only the 18+ result.',
        'ACW prüft das Geburtsdatum des Testausweises. Der Shop erhält nur das Ergebnis für 18+.'),
      supplier:t('Confirm your personal test identity. Company and mandate are simulated.',
        'Bestätigen Sie Ihre Testidentität. Unternehmen und Vollmacht werden simuliert.')
    };
    set('subtitle',purpose[info.scenario]);
    set('note',t('A Complex World GmbH processes these fields for this demo only. Use your default browser. On iPhone, scan with the Camera app instead of Code Scanner.',
      'A Complex World GmbH verarbeitet diese Angaben nur für die Demo. Nutzen Sie Ihren Standardbrowser. Auf dem iPhone bitte mit der Kamera-App scannen, nicht mit dem Codescanner.'));
  }
  set('accept',sim?t('Share test data','Testdaten teilen'):t('Continue on this phone','Auf diesem Gerät fortfahren'));
  byId('accept').onclick=()=>choose(sim?'simulate':'wallet');
  byId('decline').onclick=()=>choose('decline');
  const tick=()=>{
    const s=Math.ceil((Date.parse(info.expires_at)-Date.now())/1000);
    set('timer',s>0?t('Link expires in ','Link gültig für ')+Math.floor(s/60)+':'+String(s%60).padStart(2,'0'):
      t('Checking link status…','Link wird geprüft …'));
    if(s<=0)check();
  };
  tick();interval=setInterval(tick,1000);refresh=setInterval(check,3500);
  show('request');
  if(!sim && window.matchMedia('(min-width: 700px)').matches) {
    try {
      const {qr}=await post('qr',{ticket:value,language:t('en','de')});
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
    // The wallet can return in a fresh tab. The browser-bound transaction
    // carries the language so the redirect format and storage stay unchanged.
    if(info.language==='de') useGerman();
    if(result(info)) return;
    await new Promise(resolve=>setTimeout(resolve,1200));
  }
  finish(t('Unable to finish','Prüfung nicht abgeschlossen'),t('Please start a new session.','Bitte starten Sie eine neue Sitzung.'));
}
function start(){
  closed=false;show('progress');
  (pickup?receive():openSession()).catch(e=>{
    if(pickup && e.status===403){
      return finish('Browser session unavailable','We could not match this return to the browser that opened the wallet. Ask for a new QR code and scan it with the Camera app. Open the link in a regular tab in your default browser. On iPhone, skip Code Scanner in Control Center.');
    }
    unavailable(e);
  });
}
byId('retry').onclick=start;
document.addEventListener('visibilitychange',()=>{if(!pickup)check();});
start();
