'use strict';

const $ = id => document.getElementById(id);
const stage = $('stage');
const dialog = $('wallet');
const entry = new URLSearchParams(location.hash.slice(1));
let english = entry.get('lang') === 'en';
const t = (de, en) => english ? en : de;
const esc = value => String(value).replace(/[&<>"']/g, c =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[c]);
const money = value => new Intl.NumberFormat(english ? 'en-IE' : 'de-DE', {
  style:'currency', currency:'EUR'
}).format(value);
const paths = {
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  back: 'M20 12H4m6-6-6 6 6 6',
  reset: 'M3 11a9 9 0 1 1 2 7M3 4v7h7',
  close: 'M5 5l14 14M5 19 19 5',
  shield: 'M12 2l8 3v6q0 7-8 11Q4 18 4 11V5zM8 11l3 3 5-5',
  wallet: 'M20 8H5a2 2 0 0 1 0-4h13v4M3 6v12a2 2 0 0 0 2 2h15V8m0 4h-5a2 2 0 0 0 0 4h5',
  check: 'M5 12l5 5L20 6',
  minus: 'M5 12h14', plus: 'M5 12h14M12 5v14',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  qr: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h-3zM21 14v4m-7 3h4m3 0h.01',
};
const icon = name => `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
const button = (action, text, glyph='arrow', cls='primary', extra='') =>
  `<button class="${cls}" data-action="${action}" ${extra}>${text}${glyph ? icon(glyph) : ''}</button>`;
const facts = rows => `<dl>${rows.map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
const cases = ['bank','shop','supplier'];
const info = () => ({
  bank: {
    sector: t('Banking · KYC','Banking · KYC'),
    title: t('Konto eröffnen','Open an account'),
    hook: t('Identität per Wallet bestätigen und den Kontoantrag zur Prüfung einreichen.',
      'Confirm your identity by wallet and submit an account application for review.'),
    brand: 'Nordufer', product: t('Girokonto','Current account'),
    request: t('Identität bestätigen','Confirm your identity'),
    detail: t('Für Ihren Antrag brauchen wir Ihren Vor- und Nachnamen und Ihr Geburtsdatum.',
      'For your application we need your first name, last name and date of birth.'),
    grant: t('Daten freigeben','Share identity'),
    success: t('Antrag in Prüfung','Application in review'),
    next: t('Die Identitätsprüfung ist abgeschlossen. Die Bank prüft den Antrag separat. Es wurde kein Konto eröffnet.',
      'The identity check is complete. The bank still needs to review the application. No account has been opened.'),
    benefit: t('Die Wallet liefert die Identitätsdaten. Über die Kontoeröffnung entscheidet die Bank.',
      'The wallet supplies identity data. The bank decides whether to open the account.')
  },
  shop: {
    sector: 'E-Commerce · 18+',
    title: t('Alter nachweisen','Prove your age'),
    hook: t('Wein bestellen und nur die Altersgrenze bestätigen. Name und Geburtsdatum bleiben privat.',
      'Order wine using just an age threshold. Your name and birth date stay private.'),
    brand: 'Weitrot', product: t('Warenkorb','Shopping bag'),
    request: t('Sind Sie mindestens 18?','Are you 18 or older?'),
    detail: t('Unser Shop verkauft nur an Erwachsene. Wir brauchen nur ein Ja oder Nein. Name und Geburtsdatum bleiben in Ihrer Wallet.',
      'Our store sells only to adults. We only need a yes or no. Your name and date of birth stay in your wallet.'),
    grant: t('Altersnachweis teilen','Share age proof'),
    success: t('Bestellung eingegangen','Order received'),
    next: t('Die Altersfreigabe hat den Kauf ermöglicht. In dieser Demo gibt es weder Versand noch Zahlung.',
      'The age check unlocked checkout. This demo ships no goods and takes no payment.'),
    benefit: t('Der Shop erhält nur das Ergebnis der Altersprüfung. Es wird kein Ausweisfoto hochgeladen.',
      'The store receives only the age result. No ID photo is uploaded.')
  },
  supplier: {
    sector: t('Einkauf · KYB','Procurement · KYB'),
    title: t('Lieferant werden','Register a supplier'),
    hook: t('Firmendaten und Vollmacht vorlegen. Reicht das Mandat für den ersten Auftrag?',
      'Present company details and a mandate. Does it cover the first order?'),
    brand: 'Werkraum', product: t('Lieferantenportal','Supplier portal'),
    request: t('Vertretungsrecht belegen','Prove authority to act'),
    detail: t('Wir brauchen einen Firmennachweis und eine Vollmacht, die den Auftragswert abdeckt.',
      'We need a company credential and authority to act for the full order value.'),
    grant: t('Nachweise teilen','Share credentials'),
    success: t('Lieferantenprofil eingereicht','Supplier profile submitted'),
    next: t('Der Einkauf hat die Unterlagen zur Prüfung erhalten. Eine Registerabfrage oder Vertragsunterzeichnung findet in dieser Demo nicht statt.',
      'Procurement received the evidence for review. This demo performs no registry lookup or contract signing.'),
    benefit: t('Ein Firmennachweis allein belegt keine Vertretungsbefugnis. Die Vollmacht muss zum Auftrag passen.',
      'A company credential alone does not grant signing authority. The mandate must cover the order.')
  }
});
const order = 24000;
const mandates = [50000, 10000];
const ageProofs = [true, false];
const supplier = 'Kant Metallbau GmbH';
let scene, phase, choice, quantity, live, current, timer, error, busy;
const workspace = entry.get('workspace');
let presenter = null;
const sandbox = () => presenter?.provider === 'eudi_sandbox';
const mode = () => live ? (sandbox() ? 'd-you · Sandbox' : 'ACW Simulator') : 'Simulation';

function header() {
  $('bar').innerHTML = `<div class="frame bar-inner">
    <button class="brand" data-action="home" aria-label="${t('Zur Übersicht','All demos')}">
      <img src="/static/acwcube.svg" width="30" height="34" alt="">ACW <span>Identity</span>
    </button>
    <div class="tools">
      ${scene ? button('reset',t('Neu starten','Restart'),'reset','quiet') : ''}
      <div class="languages" role="group" aria-label="Sprache / Language">
        <button data-action="de" lang="de" aria-pressed="${!english}">DE</button>
        <button data-action="en" lang="en" aria-pressed="${english}">EN</button>
      </div>
    </div>
  </div>`;
}

function gallery() {
  return `<section class="frame home">
    <div class="eyebrow"><i></i>${t('Interaktive Wallet-Demos','Interactive wallet demos')}</div>
    <h1>${t('Digitale Identität im Alltag','Identity in everyday life')}<em>.</em></h1>
    <p class="lead">${t('Wählen Sie eine Branche und erleben Sie den Ablauf aus Kundensicht.',
      'Choose an industry and try the experience as a customer.')}</p>
    <div class="covers">${cases.map((key,i)=>{
      const c = info()[key];
      return `<button class="cover ${key}" data-action="${key}">
        <span class="poster"><img alt="" src="/static/${key}.svg"></span>
        <span class="cover-text">
          <span class="sector">0${i+1} &nbsp; / &nbsp; ${c.sector}</span>
          <strong>${c.title}</strong>
          <span class="copy">${c.hook}</span>
          <span class="cta">${t('Demo starten','Start demo')}<span>${icon('arrow')}</span></span>
        </span>
      </button>`;
    }).join('')}</div>
    <footer>${icon('shield')}<span>${t('Fiktive Anbieter und Testdaten.','Fictional businesses and test data.')}
    ${presenter ? (sandbox()?t('Beim Kontoantrag können Sie auch die d-you Sandbox nutzen.', 'The account application also supports the d-you sandbox.'):
      t('Beim Kontoantrag können Sie auch den ACW Simulator nutzen.', 'The account application also supports the ACW simulator.')) :
      t('Alle drei Abläufe funktionieren ohne Wallet-App.','All three experiences work without a wallet app.')}</span></footer>
  </section>`;
}

function product(c) {
  let summary;
  if (scene==='bank') {
    summary = facts([[t('Kontomodell','Plan'),'Nordufer Direkt'],
      [t('Kontoführung','Monthly fee'),money(0)],[t('Debitkarte','Debit card'),t('Inklusive','Included')]]);
  } else if (scene==='shop') {
    const qty = `<span class="qty">${button('less','','minus','', 'aria-label="'+t('Weniger','Decrease')+'" '+(quantity===1?'disabled':''))}
      <b>${quantity}</b>${button('more','','plus','', 'aria-label="'+t('Mehr','Increase')+'" '+(quantity===6?'disabled':''))}</span>`;
    summary = facts([['Spätburgunder · 2022', '0,75 l'],[t('Flaschen','Bottles'),phase==='start'?qty:quantity],
      [t('Gesamt','Total'),money(18.9*quantity)]]);
  } else {
    summary = facts([[t('Lieferant','Supplier'),supplier],[t('Anfrage','Request'),'WR–2048'],
      [t('Auftragswert','Order value'),money(order)]]);
  }
  return `<aside class="product"><img src="/static/${scene}.svg" alt=""><div class="summary">
    <h2>${c.product}</h2>${summary}</div></aside>`;
}

function intro(c) {
  const available = scene==='bank' && presenter;
  const start = available ? button('live',sandbox() ? t('Mit d-you testen','Try with d-you') : t('ACW Simulator öffnen','Open ACW Simulator'), sandbox()?'qr':'wallet') : '';
  return `<h1>${c.request}</h1><p>${c.detail}</p>
    <div class="controls">${start}
    ${button('simulate', available ? t('Ohne App simulieren','Simulate without an app') :
      (scene==='supplier' ? t('Business Wallet simulieren','Simulate a business wallet') : t('Wallet simulieren','Simulate a wallet')), 'wallet',available?'secondary':'primary')}</div>
    ${available ? `<p class="fine">${sandbox()?t('Nur die d-you Sandbox mit Testausweis verwenden. Die Identitätsanfrage kommt von A Complex World GmbH.',
      'Use only the d-you sandbox and a test ID. A Complex World GmbH requests the identity data.'):
      t('Der ACW Simulator legt einen Testfall in der Konsole an.','The ACW Simulator creates a test case in the console.')}</p>` : ''}`;
}

function result(c) {
  if (phase==='declined' || phase==='blocked' || phase==='failed' || phase==='expired' || phase==='cancelled') {
    const messages = {
      declined:[t('Freigabe abgelehnt','Sharing declined'),t('Es wurden keine Daten geteilt.','No data was shared.')],
      blocked: scene==='shop' ?
        [t('Altersgrenze nicht erreicht','Age requirement not met'),t('Die Wallet hat die Frage „18 oder älter?“ mit Nein beantwortet. Der Einkauf bleibt gesperrt.',
          'The wallet returned “No” to the age check. Checkout stays locked.')] :
        [t('Vollmacht reicht nicht aus','Mandate limit exceeded'),t('Die Firma ist bekannt, aber die Vollmacht gilt nur bis','The company is identified, but the mandate only covers')+' '+money(mandates[choice])+'. '+t('Für diesen Auftrag brauchen Sie eine höhere Vollmacht.','A higher limit is required for this order.')],
      failed:[t('Prüfung fehlgeschlagen','Check unsuccessful'),t('Starten Sie eine neue Prüfung mit einem Testausweis.','Start a new check with a test ID to continue.')],
      expired:[t('Zeit abgelaufen','Session expired'),t('Starten Sie eine neue Prüfung.','Start a new check.')],
      cancelled:[t('Prüfung abgebrochen','Check cancelled'),t('Der Antrag wurde nicht eingereicht.','The application was not submitted.')]
    };
    const [heading,body] = messages[phase];
    return `<span class="seal stop">${icon('close')}</span><h1>${heading}</h1><p>${body}</p>
      <div class="controls">${button('reset',t('Erneut versuchen','Try again'),'reset')}</div>`;
  }
  const done = phase==='done';
  const bank = scene==='bank';
  const heading = live ? (sandbox()?t('Testausweis bestätigt','Test ID verified'):t('Simulation abgeschlossen','Simulation complete')) :
    done ? c.success : bank ? t('Identität bestätigt','Identity confirmed') :
    scene==='shop' ? t('Alter bestätigt','Age confirmed') : t('Vollmacht ausreichend','Mandate covers the order');
  const body = bank ? t('Die angeforderten Angaben liegen vor. Die KYC-Prüfung folgt separat.',
      'The requested details are available for a separate KYC review.') :
    scene==='shop' ? t('Der Shop hat nur die Bestätigung „18 oder älter“ erhalten.',
      'The store received only an “18 or older” confirmation.') :
      t('Die Vollmacht über','The mandate of')+' '+money(mandates[choice])+' '+t('deckt diesen Auftrag ab.','covers the order.');
  const action = bank ? t('Testantrag einreichen','Submit test application') :
    scene==='shop' ? t('Testbestellung abschließen','Place test order') :
    t('Testprofil einreichen','Submit test profile');
  const receipt = live && current ? `<div class="reference"><small>${t('Referenz in der ACW-Konsole','ACW console reference')}</small><strong>${esc(current.reference)}</strong></div>` :
    done?'':`<div class="received">${evidence()}</div>`;
  return `<span class="seal">${icon('check')}</span><h1>${heading}</h1>
    <p>${live ? t('Der Testfall liegt in der ACW-Konsole zur KYC-Prüfung bereit. Es wurde kein Konto eröffnet.',
      'The test case is ready for KYC review in the ACW console. No account was opened.') : done ? c.next : body}</p>${receipt}
    <div class="controls">${done ? button('home',t('Weitere Demos','More demos')) : button('finish',action)}</div>`;
}

function scenePage() {
  const c = info()[scene];
  const label = phase==='start' && presenter && scene==='bank' ? t('Testumgebung','Test environment') : mode();
  return `<div class="frame experience ${scene}">
    <div class="breadcrumb">${button('home',t('Alle Demos','All demos'),'back','plain')}
      <span>${c.sector}</span></div>
    <section class="store">
      <div class="store-top"><div class="wordmark"><i></i>${c.brand}</div>
        <span class="mode">${label}</span></div>
      <div class="store-body">
        ${product(c)}
        <div class="process">
          <div class="steps">${[c.product,t('Nachweis','Proof'),t('Ergebnis','Result')].map((s,i)=>
            `<span class="${i<2 || phase!=='start' ? 'past' : ''}">${s}</span>`).join('')}</div>
          <div aria-live="polite">${phase==='start'?intro(c):result(c)}</div>
        </div>
      </div>
    </section>
    <footer>${icon('shield')}<span>${c.benefit}</span></footer>
  </div>`;
}

function evidence() {
  const rows = scene==='bank' ? [[t('Vorname','First name'),'Erika'],[t('Nachname','Last name'),'Mustermann'],
    [t('Geburtsdatum','Date of birth'),english?'12 Aug 1983':'12.08.1983']] :
    scene==='shop' ? [[t('18 oder älter','18 or older'),ageProofs[choice]?t('Ja','Yes'):t('Nein','No')]] :
    [[t('Firma','Company'),supplier],[t('Registerkennung','Registry ID'),'DE-DEMO-0482'],
      [t('Vertretung','Representative'),'Erika Mustermann'],[t('Vollmacht bis','Authority up to'),money(mandates[choice])]];
  return facts(rows);
}

function consent() {
  const c = info()[scene];
  const individual = scene==='bank';
  const shop = scene==='shop';
  const profiles = shop ? [t('18 oder älter','18 or older'),t('Unter 18','Under 18')] : mandates.map(money);
  return `<h2 id="dialog-title">${t('Daten freigeben?','Share these details?')}</h2>
    <p>${t('Empfänger','Recipient')} · <strong>${c.brand}</strong></p>
    ${individual?'':`<fieldset><legend>${shop?t('Testprofil','Test profile'):t('Vollmacht wählen','Choose mandate')}</legend>
      ${profiles.map((label,i)=>`<label><input type="radio" name="profile" value="${i}" ${i===choice?'checked':''}><span>${label}</span></label>`).join('')}</fieldset>`}
    <div id="evidence" aria-live="polite">${evidence()}</div>
    <p class="fine">${t('Nur Beispieldaten. Die Simulation läuft in diesem Tab.','Sample data only. This simulation runs in this tab.')}</p>
    <div class="controls">${button('share',c.grant,'check')}${button('decline',t('Ablehnen','Decline'),'','secondary')}</div>`;
}

function walletBody() {
  if (!live) return consent();
  if (busy) return `<h2 id="dialog-title">${t('Bitte warten …','Please wait…')}</h2>`;
  if (error) return `<h2 id="dialog-title">${t('Verbindung prüfen','Check your connection')}</h2>
    <p>${t('Die ACW-Konsole ist nicht erreichbar oder die Anmeldung ist abgelaufen. Prüfen Sie die Sitzung vor einem Neustart in der Konsole.',
      'The console is unavailable or your login has expired. Check the session in the console before restarting.')}</p>
    <div class="controls">${button('retry',t('Erneut versuchen','Retry'),'reset')}
      ${button('leave',t('Demo verlassen','Exit demo'),'','secondary')}</div>`;
  if (!current?.ticket) return `<h2 id="dialog-title">${sandbox()?t('Testausweis bereithalten','Have your test ID ready'):t('Testfall starten','Start a test case')}</h2>
    <p>${t('Ein Testfall wird im aktiven Arbeitsbereich angelegt. Angefragt werden Vorname, Nachname und Geburtsdatum. Diese Angaben bleiben auf diesem Bildschirm verborgen.',
      'This creates a test in the active workspace. It requests a first name, last name and birth date. This screen will hide those values.')}</p>
    ${presenter.hooks?`<p class="warning">${t('Der konfigurierte Webhook erhält den Sitzungsstatus.','The configured webhook will receive session status updates.')}</p>`:''}
    <div class="controls">${button('create',sandbox()?t('QR-Code erstellen','Create QR code'):t('Sitzung erstellen','Create session'))}</div>`;
  return `<h2 id="dialog-title">${sandbox()?t('Mit der Kamera scannen','Scan with Camera'):t('Testdaten teilen','Share test data')}</h2>
    ${sandbox()?`<img id="qr" src="${current.qr}" alt="${t('QR-Code für den Testausweis','QR code for the test ID')}">
      <p>${t('Auf dem iPhone die Kamera-App verwenden. In Safari „Auf diesem Gerät fortfahren“ und „d-you öffnen“ wählen.',
        'On iPhone, use Camera. In Safari choose “Continue on this phone”, then “Open d-you”.')}</p>`:''}
    <a class="secondary" target="_blank" rel="noopener noreferrer" href="${esc(current.url)}">${sandbox()?t('Auf diesem Gerät öffnen','Open on this device'):t('Im Simulator öffnen','Open in simulator')}${icon('arrow')}</a>
    <p class="fine pending">${icon('clock')}${t('Warten auf Freigabe bis','Waiting for consent until')}
      ${new Date(current.expires).toLocaleTimeString(english?'en-GB':'de-DE',{hour:'2-digit',minute:'2-digit'})}</p>
    ${button('close',t('Sitzung abbrechen','Cancel session'),'','secondary')}`;
}

function drawDialog() {
  dialog.className=scene;
  dialog.innerHTML = `<div class="wallet-bar"><span>${icon('wallet')}${live?mode():'Wallet · Simulation'}</span>
    ${button('close','','close','dismiss','aria-label="'+t('Schließen','Close')+'" '+(busy?'disabled':''))}</div>
    <div class="wallet-body">${walletBody()}</div>`;
  if (!dialog.open) dialog.showModal();
}

function draw() {
  document.documentElement.lang=english?'en':'de';
  document.title=(scene?info()[scene].title:'Wallet Demos')+' · ACW Identity';
  header();
  stage.innerHTML=scene?scenePage():gallery();
  const url = new URLSearchParams();
  if (scene) url.set('demo',scene);
  if (english) url.set('lang','en');
  history.replaceState(null,'',location.pathname+(url.size?'#'+url:''));
  stage.focus({preventScroll:true});
}

function show(key) {
  scene = cases.includes(key) ? key : null;
  phase='start';
  choice=0;
  quantity=1;
  live=false;
  current=null;
  error=false;
  draw();
  window.scrollTo(0,0);
}

function dismissDialog() {
  clearTimeout(timer);
  dialog.close();
  dialog.replaceChildren();
}

function conclude(next) {
  if (current) current={reference:current.reference};
  dismissDialog();
  phase=next;
  draw();
  if (window.innerWidth < 760) document.querySelector('.process').scrollIntoView({block:'start'});
}

// A plain /showcase link never calls the operator API. The workspace fragment
// selects an existing login and is removed from the address bar on first draw.
async function api(path, body, key) {
  const headers={'Accept':'application/json'};
  if (body) headers['Content-Type']='application/json';
  if (key) headers['Idempotency-Key']=key;
  if (path.startsWith('/v1/')) headers['X-Workspace-Id']=presenter.workspace;
  const response=await fetch(path,{method:body?'POST':'GET',headers,
    body:body?JSON.stringify(body):undefined,credentials:'same-origin',cache:'no-store',
    redirect:'error',signal:AbortSignal.timeout(15000)});
  if (!response.ok) throw new Error('ACW request failed');
  return response.json();
}

async function enablePresenter() {
  if (!workspace) return;
  try {
    const me=await api('/admin/me');
    if (!me.workspaces.some(w=>w.id===workspace) || !me.checks.includes('identity') ||
        !['eudi_sandbox','simulator'].includes(me.provider)) return;
    presenter={workspace,provider:me.provider,hooks:me.webhooks_enabled && workspace==='ws_default'};
    if (!dialog.open && phase==='start') draw();
  } catch { /* Signed-out visitors can still run the three simulations. */ }
}

function handleStatus(status) {
  if (status==='pending') return false;
  const passed = status===(sandbox()?'sandbox_verified':'simulated');
  const end = ['expired','declined','failed','cancelled'].includes(status)?status:'failed';
  conclude(passed?'done':end);
  return true;
}

async function poll(session) {
  if (session!==current || !dialog.open || busy) return;
  try {
    // The hosted view contains no wallet claim values. Never request the
    // operator's verification detail endpoint from the presentation screen.
    const result=await api('/flow/view',{ticket:session.ticket});
    if (session!==current || !dialog.open || busy) return;
    if (result.provider!==presenter.provider || result.type!=='identity') throw new Error();
    if (!handleStatus(result.status)) timer=setTimeout(()=>poll(session),2200);
  } catch {
    if (session!==current || !dialog.open || busy) return;
    error=true;
    drawDialog();
  }
}

async function create() {
  if (!presenter || scene!=='bank' || !live || busy) return;
  // Retry with the same key even when the creation response was lost.
  current ??= {reference:'demo-bank-'+crypto.randomUUID()};
  busy=true;
  error=false;
  drawDialog();
  try {
    const s=await api('/v1/verifications',{type:'identity',reference:current.reference},current.reference);
    if (s.provider!==presenter.provider || s.type!=='identity' || s.reference!==current.reference ||
        !/^vrf_[\w-]{24}$/.test(s.id)) throw new Error();
    if (handleStatus(s.status)) return;
    const url=new URL(s.verification_url);
    const ticket=url.hash.slice(1);
    if (url.origin!==location.origin || url.pathname!=='/verify' || url.search || url.username || url.password ||
        !/^vrf_[\w-]{24}\.[a-f0-9]{64}$/.test(ticket) || !ticket.startsWith(s.id+'.')) throw new Error();
    if (!english) url.searchParams.set('lang','de');
    Object.assign(current,{id:s.id,ticket,url:url.href,expires:s.expires_at});
    if (sandbox()) {
      const {qr}=await api('/flow/qr',{ticket,language:english?'en':'de'});
      if (!/^data:image\/svg\+xml;base64,[A-Za-z0-9+/]+=*$/.test(qr)) throw new Error();
      current.qr=qr;
    }
  } catch { error=true; }
  finally { busy=false; }
  drawDialog();
  if (!error) poll(current);
}

async function closeWallet() {
  if (busy) return;
  clearTimeout(timer);
  if (live && current?.id) {
    busy=true;
    drawDialog();
    try {
      await api('/v1/verifications/'+current.id+'/cancel',{});
      conclude('cancelled');
    } catch {
      error=true;
    } finally { busy=false; }
    if (dialog.open) drawDialog();
  } else {
    dismissDialog();
    live=false;
    current=null;
    error=false;
    draw();
  }
}

stage.addEventListener('click', event=>{
  const action=event.target.closest('button')?.dataset.action;
  if (!action || dialog.open) return;
  if (cases.includes(action)) return show(action);
  if (action==='home') return show(null);
  if (action==='reset') return show(scene);
  if (action==='finish' && phase==='shared') return conclude('done');
  if (phase!=='start') return;
  if (action==='more' || action==='less') {
    quantity=Math.max(1,Math.min(6,quantity+(action==='more'?1:-1)));
    draw();
    stage.querySelector('[data-action="'+action+'"]:enabled')?.focus({preventScroll:true});
  }
  if (action==='simulate' || action==='live') {
    live=action==='live';
    drawDialog();
  }
});
$('bar').addEventListener('click',event=>{
  const action=event.target.closest('button')?.dataset.action;
  if (action==='home') show(null);
  if (action==='reset') show(scene);
  if (action==='en'||action==='de') {
    english=action==='en';
    draw();
    $('bar').querySelector('[data-action="'+action+'"]').focus({preventScroll:true});
  }
});
dialog.addEventListener('cancel',e=>{ e.preventDefault(); closeWallet(); });
dialog.addEventListener('change',e=>{
  if (e.target.name!=='profile') return;
  choice=Number(e.target.value);
  $('evidence').innerHTML=evidence();
});
dialog.addEventListener('click',e=>{
  const action=e.target.closest('button')?.dataset.action;
  if (busy) return;
  if (action==='close') return closeWallet();
  if (action==='leave') { dismissDialog(); return show(null); }
  if (action==='create'||action==='retry') return create();
  if (live) return;
  if (action==='decline') conclude('declined');
  if (action==='share') {
    const accepted=scene==='bank' || (scene==='shop'?ageProofs[choice]:mandates[choice]>=order);
    conclude(accepted?'shared':'blocked');
  }
});
window.addEventListener('pageshow',e=>{ if (e.persisted) location.reload(); });
show(entry.get('demo'));
enablePresenter();
