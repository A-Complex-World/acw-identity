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
  eye: 'M2 12Q12 -3 22 12Q12 27 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  hide: 'M3 3l18 18M6 6Q3 8 2 12q5 8 13 6M10 5q7-2 12 7l-3 4M10 10a3 3 0 0 0 4 4',
  minus: 'M5 12h14', plus: 'M5 12h14M12 5v14',
  clock: 'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l3 2',
  qr: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h3v3h-3zM21 14v4m-7 3h4m3 0h.01',
};
const icon = name => `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor"
  stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
const button = (action, text, glyph='arrow', cls='primary', extra='') =>
  `<button class="${cls}" data-action="${action}" ${extra}>${text}${glyph ? icon(glyph) : ''}</button>`;
const facts = rows => `<dl>${rows.map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl>`;
const cases = ['bank','shop','supplier','overview'];
const info = () => ({
  overview: {
    sector:t('Testausweis · 23 Felder','Test ID · 23 fields'),
    title:t('Ausweis ansehen','View test ID'),
    hook:t('Alle 23 Felder anfragen und die freigegebenen Angaben direkt ansehen.',
      'Request all 23 fields and see what your wallet shares.'),
    brand:'ACW Identity', product:t('Testausweis','Test ID'),
    request:t('Was steht in Ihrer Wallet?','What’s in your wallet?'),
    detail:t('Wir fragen alle 23 Felder Ihres Testausweises an. Nach Ihrer Freigabe sind die übermittelten Daten hier zwei Minuten lang sichtbar.',
      'We request all 23 fields from your test ID. Anyone viewing this screen can see the shared details for two minutes.'),
    grant:t('Beispieldaten anzeigen','Show sample data'),
    benefit:t('Nur für Testausweise. Diese Demo legt keinen Fall in der Konsole an.',
      'Test IDs only. This demo creates no session in the console.')
  },
  bank: {
    sector: t('Banking · KYC','Banking · KYC'),
    title: t('Konto eröffnen','Open an account'),
    hook: t('Kontoantrag per Wallet ausfüllen und die eigene Debitkarte gestalten.',
      'Fill in a bank application with your wallet and personalise your debit card.'),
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
    hook: t('Wein bestellen und das Alter nachweisen. Der Shop bekommt nur das Ergebnis der Prüfung.',
      'Order wine with an age check. The shop receives only the result.'),
    brand: 'Weitrot', product: t('Warenkorb','Shopping bag'),
    request: t('Sind Sie mindestens 18?','Are you 18 or older?'),
    detail: t('Unser Shop verkauft nur an Erwachsene. Für die Bestellung genügt uns ein Ja oder Nein.',
      'Our store sells only to adults. We only need a yes or no for checkout.'),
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
    hook: t('Identität bestätigen und eine Beispielvollmacht für den ersten Auftrag prüfen.',
      'Confirm your identity and check a sample mandate for the first order.'),
    brand: 'Werkraum', product: t('Lieferantenportal','Supplier portal'),
    request: t('Vertretungsrecht belegen','Prove authority to act'),
    detail: t('Bestätigen Sie zuerst Ihre Identität. Danach prüfen wir eine fiktive Vollmacht für diesen Auftrag.',
      'First confirm your identity. Then check a fictional mandate for this order.'),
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
const sample = {given_name:'Erika', family_name:'Mustermann', birth_date:'1983-08-12',
  street_address:'Musterweg 14',postal_code:'10115',locality:'Berlin',country:'DE',
  birth_place:'Köln',nationalities:['DE']};
const thresholds = [12,13,14,16,18,21,65];
const sampleOverview = {...sample,birth_name:'Gabler',title:'',region:'Berlin',
  raw_eid_birth_date:sample.birth_date,issuing_authority:'Bundesrepublik Deutschland',
  issuing_country:'DE',source_document_type:'ID',
  ...Object.fromEntries(thresholds.map(age=>['age_over_'+age,age<=21]))};
let scene, phase, choice, quantity, live, current, timer, error, busy;
const workspace = entry.get('workspace');
let presenter = null;
let access = {dyou:false, unlocked:false};
let direct = false, prefill = false, extended = false;
let application = null, expiryTimer;
const scenario = () => prefill ? (extended?'prefill_full':'prefill') : scene;
const workspaceRun = () => scene==='bank' && !!presenter && !direct && !prefill;
const sandbox = () => access.dyou || presenter?.provider === 'eudi_sandbox';
const smallScreen = () => window.matchMedia('(max-width: 759px)').matches;
const guide = () => '/showcase/setup' + (english?'#lang=en':'');
const mode = () => live ? (sandbox() ? 'd-you · Sandbox' : 'ACW Simulator') : 'Simulation';

function header() {
  $('bar').innerHTML = `<div class="frame bar-inner">
    <button class="brand" data-action="home" aria-label="${t('Zur Übersicht','All demos')}">
      <img src="/static/acwcube.svg" width="30" height="34" alt="">ACW <span>Identity</span>
    </button>
    <div class="tools">
      <a class="guide-link" href="${guide()}" target="_blank" rel="noopener noreferrer">${icon('wallet')}<span>${t('d-you einrichten','Set up d-you')}</span></a>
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
    ${access.dyou ? t('Nutzen Sie ausschließlich die d-you Sandbox und einen Testausweis.','Use only d-you Sandbox and a test ID.') :
      presenter ? (sandbox()?t('Beim Kontoantrag können Sie auch die d-you Sandbox nutzen.', 'The account application also supports the d-you sandbox.'):
      t('Beim Kontoantrag können Sie auch den ACW Simulator nutzen.', 'The account application also supports the ACW simulator.')) :
      t('Alle Demos funktionieren ohne Wallet-App.','All demos work without a wallet app.')}</span></footer>
  </section>`;
}

function product(c) {
  if (application) return cardPreview();
  let summary;
  if (scene==='overview') {
    summary=facts([[t('Person','Personal details'),8],[t('Anschrift und Dokument','Address and document'),8],
      [t('Altersgrenzen','Age thresholds'),7]]);
  } else if (scene==='bank') {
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

function disclosure() {
  if (scene==='overview') return t('A Complex World GmbH fragt alle 23 Testfelder zu Person, Anschrift, Ausweisdokument und Altersgrenzen ab. Die Werte werden hier zwei Minuten lang angezeigt. Nur eigene Testanfragen bestätigen.',
    'A Complex World GmbH requests all 23 test fields covering personal details, address, document and age thresholds. This screen shows them for two minutes. Only approve your own test request.');
  const data = t('A Complex World GmbH fragt Vorname, Nachname und Geburtsdatum aus dem Testausweis ab. ',
    'A Complex World GmbH requests first name, last name and birth date from your test ID. ');
  if (prefill) return data + (extended?t('Hinzu kommen Wohnanschrift, Staatsangehörigkeit und Geburtsort. ',
    'It also requests home address, nationality and place of birth. '):'') + t('Nach Freigabe erscheinen diese Testdaten für zwei Minuten in Ihrem Antrag auf diesem Bildschirm. Verwenden Sie nur Ihren eigenen Code.',
    'After approval, your application shows these test details on this screen for two minutes. Only scan your own code.');
  if (!live && presenter && scene==='bank' && access.dyou) return data + t('Für die KYC-Prüfung in der Konsole wählen Sie „Kamera & Browser“.','Choose “Camera & browser” for KYC review in the console.');
  if (workspaceRun()) return data + t('Dieser Testfall wird im aktiven Arbeitsbereich angelegt. Die Angaben bleiben auf diesem Bildschirm verborgen.',
    'This creates a test in the active workspace. This screen hides those values.');
  if (scene==='shop') return data + t('ACW berechnet daraus das Alter. Der Shop sieht nur das Ergebnis für 18+.',
    'ACW calculates age from the birth date. The shop sees only the 18+ result.');
  if (scene==='supplier') return data + t('d-you bestätigt Ihre Identität. Firma und Vollmacht werden simuliert.',
    'd-you confirms your personal identity. Company and mandate are simulated.');
  return data + t('Der Kontoantrag wird simuliert. Die Demo speichert keine Ausweisdaten.',
    'The application is simulated. The demo retains no ID details.');
}

function intro(c) {
  if (scene==='overview') {
    const enabled=access.dyou && access.overview;
    return `<h1>${c.request}</h1><p>${c.detail}</p>
      <div class="controls">
        ${enabled?button('live',t('Mit d-you prüfen · QR-Code','Verify with d-you · QR code'),'qr'):''}
        ${button('simulate',t('Beispieldaten simulieren','Simulate with sample data'),'wallet',enabled?'secondary':'primary')}
      </div>
      ${access.dyou && !enabled?`<p class="fine">${t('Die Registrierung für 23 Felder ist in dieser Umgebung noch nicht aktiv.',
        'The 23-field registration is not yet enabled here.')}</p>`:''}`;
  }
  const available = workspaceRun() || access.dyou;
  if (scene==='bank' && access.dyou) return `
    <h1>${t('Konto eröffnen','Open an account')}</h1>
    <p>${t('Ihre Wallet füllt den Kontoantrag aus. Sie prüfen die Angaben und wählen Ihre Kartenfarbe.',
      'Your wallet fills in the application. Review the details and choose your card colour.')}</p>
    <div class="controls">
      ${button('prefill',t('Antrag mit d-you ausfüllen','Fill in with d-you'),'qr')}
      ${button('live',t('Nur Identität prüfen','Verify identity only'),'shield','secondary')}
      ${button('simulate',t('Ohne App simulieren','Simulate without an app'),'','text-link')}
    </div>
    <p class="fine">${t('Nur Testausweise verwenden. Bei „Nur Identität prüfen“ bleiben die Daten auf diesem Bildschirm verborgen.',
      'Use test IDs only. “Verify identity only” keeps your details off this screen.')}</p>`;
  const start = available ? button('live',sandbox() ? t('Mit d-you prüfen · QR-Code','Verify with d-you · QR code') : t('ACW Simulator öffnen','Open ACW Simulator'), sandbox()?'qr':'wallet') : '';
  return `<h1>${c.request}</h1><p>${c.detail}</p>
    <div class="controls">${start}
    ${button('simulate', available ? t('Ohne App simulieren','Simulate without an app') :
      (scene==='supplier' ? t('Business Wallet simulieren','Simulate a business wallet') : t('Wallet simulieren','Simulate a wallet')), 'wallet',available?'secondary':'primary')}</div>
    ${available ? `<p class="fine">${sandbox()?disclosure():
      t('Der ACW Simulator legt einen Testfall in der Konsole an.','The ACW Simulator creates a test case in the console.')}</p>` : ''}`;
}

function cardPreview() {
  const colours = {pine:t('Tanne','Pine'),ink:t('Tinte','Ink'),berry:t('Brombeere','Berry')};
  const {given_name, family_name, hidden, colour} = application;
  const name = hidden ? '•••••  ••••••••' : esc(given_name+' '+family_name);
  return `<aside class="card-preview">
    <div class="debit ${colour}">
      <div class="card-logo"><b>Nordufer</b><span>DEBIT</span></div>
      <div class="card-holder"><bdi>${name}</bdi><span>DEMO</span></div>
    </div>
    <div class="finishes" role="group" aria-label="${t('Kartenfarbe','Card colour')}">
      <span>${t('Kartenfarbe','Card colour')} · <strong>${colours[colour]}</strong></span>
      ${Object.entries(colours).map(([key,label])=>`<button data-colour="${key}" class="${key}"
        aria-label="${label}" aria-pressed="${colour===key}">${colour===key?icon('check'):''}</button>`).join('')}
    </div>
  </aside>`;
}

function displayDate(value) {
  return new Intl.DateTimeFormat(english?'en-GB':'de-DE',
    {year:'numeric',month:english?'short':'2-digit',day:'2-digit',timeZone:'UTC'}).format(new Date(value));
}

const notShared = () => t('Nicht übermittelt','Not shared');
const incomplete = data => data?.nationalities?.length===0;

function bankFields(data) {
  const rows = [[t('Vorname','First name'),data.given_name],[t('Nachname','Last name'),data.family_name],
    [t('Geburtsdatum','Date of birth'),displayDate(data.birth_date)]];
  if (data.nationalities) {
    const countries = new Intl.DisplayNames([english?'en':'de'],{type:'region'});
    rows.push([t('Geburtsort','Place of birth'),data.birth_place],
      [t('Staatsangehörigkeit','Nationality'),incomplete(data)?null:data.nationalities.map(code=>countries.of(code)).join(', ')],
      [t('Wohnanschrift','Home address'),`${data.street_address}, ${data.postal_code} ${data.locality}, ${countries.of(data.country)}`]);
  }
  return rows;
}

function privacyControls() {
  return `<div class="privacy">
    ${button('privacy',application.hidden?t('Daten anzeigen','Show details'):t('Daten verbergen','Hide details'),application.hidden?'eye':'hide','plain')}
    <span aria-live="off">${t('Löschung in','Clears in')} <span id="remaining">${timeLeft()}</span></span>
  </div>`;
}

function overviewFields(data) {
  const groups = [
    [t('Person','Personal details'),[
      ['given_name',t('Vorname','Given name')],['family_name',t('Familienname','Family name')],
      ['birth_name',t('Geburtsname','Birth name')],['title',t('Doktorgrad','Doctoral degree')],
      ['birth_date',t('Geburtsdatum','Date of birth')],['raw_eid_birth_date',t('Geburtsdatum (eID)','Birth date (eID)')],
      ['birth_place',t('Geburtsort','Place of birth')],['nationalities',t('Staatsangehörigkeit','Nationality')]]],
    [t('Wohnanschrift','Home address'),[
      ['street_address',t('Straße und Nr.','Street and number')],['postal_code',t('PLZ','Postcode')],
      ['locality',t('Wohnort','City')],['region',t('Region','Region')],['country',t('Land','Country')]]],
    [t('Dokument','Document'),[
      ['issuing_authority',t('Aussteller','Issuing authority')],['issuing_country',t('Ausstellerland','Issuing country')],
      ['source_document_type',t('Dokumentenart','Document type')]]],
    [t('Altersnachweise','Age checks'),thresholds.map(age=>['age_over_'+age,age+'+'])]
  ];
  function value(key) {
    if (data.hidden) return '••••••';
    const v=data[key];
    if (key==='nationalities' && incomplete(data)) return `<span class="not-shared">${notShared()}</span>`;
    if (typeof v==='boolean') return `<span class="threshold ${v?'yes':'no'}">${v?t('Ja','Yes'):t('Nein','No')}</span>`;
    if (v==='') return `<span class="empty-field">${t('Leer','Empty')}</span>`;
    return `<bdi>${esc(Array.isArray(v)?v.join(', '):v)}</bdi>`;
  }
  const sections=groups.map(([title,fields])=>`<section><h2>${title}</h2>${facts(fields.map(([key,label])=>[label,value(key)]))}</section>`);
  return `<div class="pid-fields">${sections[0]}<div>${sections[1]}${sections[2]}</div>${sections[3]}</div>`;
}

function overviewResult() {
  const source = !live ? t('Simulierte Testdaten','Simulated details') :
    incomplete(application) ? t('Testausweis geprüft · 22 von 23 Feldern übermittelt','Test ID verified · 22 of 23 fields shared') :
    t('Testausweis bestätigt','Test ID verified');
  return `<div class="pid-result">
    <div class="pid-heading"><div>
      <div class="source">${icon('shield')}${source}</div>
      <h1>${t('Ihr Testausweis','Your test ID')}</h1>
    </div>${privacyControls()}</div>
    ${overviewFields(application)}
    <div class="pid-actions"><p class="fine">${t('„Leer“ bedeutet, dass das Feld keinen Eintrag enthält.',
      '“Empty” means the field contains no value.')}</p>
      ${button('reset',t('Anzeige löschen','Clear details'),'close')}</div>
    </div>`;
}

function applicationForm() {
  const {hidden} = application;
  const partial = incomplete(application);
  const field = value => value===null ? `<bdi class="not-shared">${hidden?'••••••••':notShared()}</bdi>` :
    `<bdi>${hidden?'••••••••':esc(value)}</bdi>${icon('check')}`;
  return `<div class="source">${icon('shield')}${live?t('Testausweis bestätigt','Test ID verified'):t('Simulierte Testdaten','Simulated details')}</div>
    <h1>${t('Ihr Kontoantrag','Your application')}</h1>
    <p>${partial ? t('Der Antrag ist unvollständig. Ohne Staatsangehörigkeit können Sie ihn nicht einreichen.',
      'The application is incomplete. You need a nationality to submit it.') :
      t('Bitte prüfen Sie die übernommenen Angaben.','Please review the details filled in from your wallet.')}</p>
    <div class="received application-fields">${facts(bankFields(application).map(([label,value])=>[label,field(value)]))}</div>
    ${privacyControls()}
    <div class="controls">${partial ? button('reset',t('Neu starten','Restart'),'reset') :
      button('finish',t('Testantrag einreichen','Submit test application'))}</div>`;
}

function result(c) {
  if (scene==='overview' && phase==='loading') return `<h1>${t('Testdaten werden geladen …','Loading test details…')}</h1>`;
  if (scene==='overview' && ['cleared','unavailable','cancelled'].includes(phase)) {
    const heading=phase==='cleared'?t('Testdaten gelöscht','Test details cleared'):
      phase==='cancelled'?t('Prüfung abgebrochen','Check cancelled'):t('Daten nicht verfügbar','Details unavailable');
    return `<h1>${heading}</h1><div class="controls">${button('reset',t('Neu starten','Restart'),'reset')}</div>`;
  }
  if (application) return applicationForm();
  if (phase==='loading') return `<h1>${t('Antrag wird ausgefüllt …','Filling in your application…')}</h1>`;
  if (phase==='cleared' || phase==='unavailable') return `<span class="seal">${icon('clock')}</span>
    <h1>${phase==='cleared'?t('Testdaten gelöscht','Test details cleared'):t('Daten nicht verfügbar','Details unavailable')}</h1>
    <p>${t('Es wurde kein Antrag eingereicht. Starten Sie die Demo neu, um den Antrag noch einmal auszufüllen.',
      'No application was submitted. Restart the demo to fill in the form again.')}</p>
    <div class="controls">${button('reset',t('Neu starten','Restart'),'reset')}</div>`;
  if (phase==='declined' || phase==='blocked' || phase==='failed' || phase==='expired' || phase==='cancelled') {
    const messages = {
      declined:[t('Freigabe abgelehnt','Sharing declined'),t('Es wurden keine Daten geteilt.','No data was shared.')],
      blocked: scene==='shop' ?
        [t('Altersgrenze nicht erreicht','Age requirement not met'),t('Ergebnis der Altersprüfung für 18+ ist „Nein“. Der Einkauf bleibt gesperrt.',
          'The 18+ check returned “No”. Checkout stays locked.')] :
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
  const review = live && workspaceRun();
  if (phase==='mandate') return `<span class="seal">${icon('check')}</span>
    <h1>${t('Testausweis bestätigt','Test ID verified')}</h1>
    <p>${t('d-you hat die Person bestätigt. Wie weit reicht die fiktive Vollmacht für Kant Metallbau?',
      'd-you verified the person. What does the fictional mandate for Kant Metallbau cover?')}</p>
    <label class="mandate">${t('Beispielvollmacht · Simulation','Sample mandate · Simulation')}
      <select id="mandate">${mandates.map((amount,i)=>`<option value="${i}">${money(amount)}</option>`).join('')}</select>
    </label><div class="controls">${button('mandate',t('Vollmacht prüfen','Check mandate'))}</div>`;
  const heading = review ? (sandbox()?t('Testausweis bestätigt','Test ID verified'):t('Simulation abgeschlossen','Simulation complete')) :
    live && bank && !done ? t('Testausweis bestätigt','Test ID verified') :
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
  const receipt = review ? `<div class="reference"><small>${t('Referenz in der ACW-Konsole','ACW console reference')}</small><strong>${esc(current.reference)}</strong></div>` :
    done || (bank && live)?'':`<div class="received">${evidence()}</div>`;
  return `<span class="seal">${icon('check')}</span><h1>${heading}</h1>
    <p>${review ? t('Der Testfall liegt in der ACW-Konsole zur KYC-Prüfung bereit. Es wurde kein Konto eröffnet.',
      'The test case is ready for KYC review in the ACW console. No account was opened.') :
      done ? c.next : live && bank ? t('Die Wallet-Prüfung war erfolgreich. Sie können den fiktiven Antrag jetzt einreichen.',
      'The wallet check succeeded. You can now submit the sample application.') : body}</p>${receipt}
    <div class="controls">${done ? button('home',t('Weitere Demos','More demos')) : button('finish',action)}</div>`;
}

function scenePage() {
  const c = info()[scene];
  const overview=scene==='overview' && application;
  const label = phase==='start' && (access.dyou || workspaceRun()) ? (sandbox()?'d-you · Sandbox':t('Testumgebung','Test environment')) : mode();
  return `<div class="frame experience ${scene}">
    <div class="breadcrumb">${button('home',t('Alle Demos','All demos'),'back','plain')}
      <span>${c.sector}</span></div>
    <section class="store${application?' filled':''}">
      <div class="store-top"><div class="wordmark"><i></i>${c.brand}</div>
        <span class="mode">${label}</span></div>
      ${overview ? overviewResult() : `<div class="store-body">
        ${product(c)}
        <div class="process">
          <div class="steps">${[c.product,t('Nachweis','Proof'),application?t('Antrag','Application'):t('Ergebnis','Result')].map((s,i)=>
            `<span class="${i<2 || phase!=='start' ? 'past' : ''}">${s}</span>`).join('')}</div>
          <div aria-live="polite">${phase==='start'?intro(c):result(c)}</div>
        </div>
      </div>`}
    </section>
    <footer>${icon('shield')}<span>${scene==='supplier' && live ? t('Nur die Person wird über d-you geprüft. Firma und Vollmacht sind Beispieldaten.',
      'Only the person is verified via d-you. The company and mandate are sample data.') : c.benefit}</span></footer>
  </div>`;
}

function evidence() {
  if (scene==='overview') return overviewFields(sampleOverview);
  const rows = scene==='bank' ? bankFields(sample).map(([k,v])=>[k,esc(v)]) :
    scene==='shop' ? [[t('18 oder älter','18 or older'),ageProofs[choice]?t('Ja','Yes'):t('Nein','No')]] :
    [[t('Firma','Company'),supplier],[t('Registerkennung','Registry ID'),'DE-DEMO-0482'],
      [t('Vertretung','Representative'),live?t('Testperson · d-you','Test user · d-you'):'Erika Mustermann'],[t('Vollmacht bis','Authority up to'),money(mandates[choice])]];
  return facts(rows);
}

function consent() {
  const c = info()[scene];
  const individual = scene==='bank' || scene==='overview';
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

function methods() {
  if (!access.dyou) return '';
  return `<div class="methods" role="group" aria-label="${t('QR-Code auswählen','Choose QR type')}">
    ${button('direct',t('d-you Scanner','d-you scanner'),'','','aria-pressed="'+direct+'"')}
    ${button('camera',t('Kamera & Browser','Camera & browser'),'','','aria-pressed="'+!direct+'"')}
  </div>
  <p class="method-note">${direct ?
    t('Direkt in der d-you Sandbox scannen. Nur vor Ort mit Testdaten. Kein Eintrag in der Konsole.',
      'Scan inside d-you Sandbox. Use test data in person only. No console record.') :
    t('Mit der Smartphone-Kamera scannen oder den Link auf diesem Gerät öffnen.',
      'Scan with the phone camera or open the link on this device.')}</p>`;
}

function walletBody() {
  if (!live) return consent();
  if (busy) return `<h2 id="dialog-title">${t('Bitte warten …','Please wait…')}</h2>`;
  if (access.dyou && !workspaceRun() && !access.unlocked) return `
    <h2 id="dialog-title">${t('Demo freischalten','Unlock demo')}</h2>
    <p>${t('Verwenden Sie das zeitlich begrenzte Demo-Passwort von ACW. Geben Sie hier niemals Ihre Wallet-PIN ein.',
      'Use the temporary demo password from ACW. Never enter your wallet PIN here.')}</p>
    <form id="unlock" method="post">
      <label>${t('Demo-Passwort','Demo password')}
        <input id="pass" type="password" maxlength="64" required autocomplete="off" placeholder="XXXX-XXXX-XXXX"></label>
      <div role="alert" class="warning">${error===429?t('Zu viele Versuche. Bitte warten Sie eine Minute.','Too many attempts. Wait a minute.'):
        error?t('Passwort ungültig oder abgelaufen.','Incorrect or expired password.'):''}</div>
      <button class="primary" type="submit">${t('Freischalten','Unlock')}${icon('arrow')}</button>
    </form>
    <a class="setup-help" href="${guide()}" target="_blank" rel="noopener noreferrer">${t('d-you einrichten','Set up d-you')}</a>`;
  if (error) return `<h2 id="dialog-title">${t('Verbindung prüfen','Check your connection')}</h2>
    <p>${error===429?t('Zu viele aktive Prüfungen. Schließen Sie eine Sitzung oder warten Sie kurz.',
      'Too many active checks. Close a session or wait a moment.') :
      t('Der Dienst ist nicht erreichbar oder die Sitzung ist abgelaufen. Bitte prüfen Sie Ihre Verbindung und starten Sie die Demo bei Bedarf neu.',
      'The service is unavailable or the session has expired. Check the connection and restart the demo if needed.')}</p>
    <div class="controls">${button('retry',t('Erneut versuchen','Retry'),'reset')}
      ${button('leave',t('Demo verlassen','Exit demo'),'','secondary')}</div>`;
  const phone = sandbox() && !direct && smallScreen();
  if (!current?.ticket && !current?.qr) return `<h2 id="dialog-title">${sandbox()?t('Testausweis bereithalten','Have your test ID ready'):t('Testfall starten','Start a test case')}</h2>
    ${methods()}
    ${prefill && access.bank_full?`<label class="extra-fields"><input id="extended" type="checkbox" ${extended?'checked':''}>
      ${t('Anschrift, Staatsangehörigkeit und Geburtsort übernehmen','Include home address, nationality and place of birth')}</label>`:''}
    <p>${disclosure()}</p>
    ${workspaceRun() && presenter.hooks?`<p class="warning">${t('Der konfigurierte Webhook erhält den Sitzungsstatus.','The configured webhook will receive session status updates.')}</p>`:''}
    <div class="controls">${button('create',phone?t('Prüfung starten','Start check'):
      sandbox()?t('QR-Code erstellen','Create QR code'):t('Sitzung erstellen','Create session'))}</div>
    ${sandbox()?`<a class="setup-help" href="${guide()}" target="_blank" rel="noopener noreferrer">${t('d-you einrichten','Set up d-you')}</a>`:''}`;
  const heading = phone ? t('Auf dem Smartphone','Continue on your phone') : direct ? t('In d-you scannen','Scan in d-you') :
    sandbox()?t('Mit der Kamera scannen','Scan with Camera'):t('Testdaten teilen','Share test data');
  const image = sandbox() ? `<img id="qr" class="${direct?'direct':''}" src="${current.qr}" alt="${t('QR-Code für den Testausweis','QR code for the test ID')}">` : '';
  const instructions = direct ? t('Öffnen Sie auf Ihrem Smartphone den Scanner in der d-you Sandbox. Prüfen Sie A Complex World GmbH und die Testdaten, bevor Sie zustimmen. Teilen Sie den QR-Code nicht.',
    'On your phone, open the scanner in d-you Sandbox. Check A Complex World GmbH and the test data before approving. Keep the QR private.') :
    phone ? t('Im nächsten Tab „Auf diesem Gerät fortfahren“ und „d-you öffnen“ wählen. Nach der Freigabe zur Demo zurückkehren.',
      'In the new tab choose “Continue on this phone” and “Open d-you”. Return to the demo after approval.') :
      t('Auf dem iPhone die Kamera-App verwenden. In Safari „Auf diesem Gerät fortfahren“ und „d-you öffnen“ wählen.',
        'On iPhone, use Camera. In Safari choose “Continue on this phone”, then “Open d-you”.');
  return `<h2 id="dialog-title">${heading}</h2>
    ${phone?'':image}
    ${prefill || scene==='overview'?`<p class="prefill-warning">${t('Nach Freigabe erscheinen Ihre angeforderten Testdaten auf diesem Bildschirm.',
      'Approving will display the requested test details on this screen.')}</p>`:''}
    ${sandbox()?`<p>${instructions}</p>`:''}
    ${direct?'':`<a class="${phone?'primary':'secondary'}" target="_blank" rel="noopener noreferrer" href="${esc(current.url)}">${sandbox()?t('Auf diesem Gerät öffnen','Open on this device'):t('Im Simulator öffnen','Open in simulator')}${icon('arrow')}</a>`}
    ${phone?`<details class="other-phone"><summary>${t('Kamera-QR für ein zweites Gerät','Camera QR for another device')}</summary>${image}</details>`:''}
    <p class="fine pending">${icon('clock')}${t('Warten auf Freigabe bis','Waiting for consent until')}
      ${new Date(current.expires).toLocaleTimeString(english?'en-GB':'de-DE',{hour:'2-digit',minute:'2-digit'})}</p>
    ${access.dyou?button('switch',direct?t('Zu Kamera & Browser wechseln','Switch to camera & browser'):
      t('Zum d-you Scanner wechseln','Switch to d-you scanner'),'reset','secondary'):''}
    ${button('close',t('Sitzung abbrechen','Cancel session'),'',access.dyou?'cancel-check':'secondary')}`;
}

function drawDialog() {
  dialog.className=scene;
  dialog.innerHTML = `<div class="wallet-bar"><span>${icon('wallet')}${live?mode():'Wallet · Simulation'}</span>
    ${button('close','','close','dismiss','aria-label="'+t('Schließen','Close')+'" '+(busy?'disabled':''))}</div>
    <div class="wallet-body">${walletBody()}</div>`;
  if (!dialog.open) dialog.showModal();
  $('pass')?.focus();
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
  clearApplication();
  scene = cases.includes(key) ? key : null;
  phase='start';
  choice=0;
  quantity=1;
  live=false;
  direct=false;
  prefill=false;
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
  if (next!=='shared') clearApplication();
  if (current) current={reference:current.reference};
  dismissDialog();
  phase=next;
  draw();
  if (window.innerWidth < 760) document.querySelector(application?'.store':'.process').scrollIntoView({block:'start'});
}

function clearApplication() {
  clearInterval(expiryTimer);
  application=null;
}

function timeLeft() {
  const seconds=Math.max(0, Math.ceil((application.until-Date.now())/1000));
  return Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');
}

function checkExpiry() {
  if (!application) return;
  if (Date.now()>=application.until) return conclude('cleared');
  $('remaining').textContent=timeLeft();
}

function presentApplication(details) {
  application={...details,hidden:document.hidden,colour:'pine',until:Date.now()+120000};
  conclude('shared');
  expiryTimer=setInterval(checkExpiry,1000);
}

async function loadApplication(partial=false) {
  const {id,nonce}=current;
  conclude('loading');
  const waiting=current;
  try {
    const data=await api('/showcase/prefill',{id,nonce});
    if (waiting!==current) return;
    if (![data.given_name,data.family_name,data.birth_date].every(v=>typeof v==='string' && v.trim()) ||
        !/^\d{4}-\d{2}-\d{2}$/.test(data.birth_date) || !Number.isFinite(Date.parse(data.birth_date))) throw new Error();
    if ((scene==='overview' || extended) && (!Array.isArray(data.nationalities) ||
        incomplete(data)!==partial || !data.nationalities.every(v=>typeof v==='string' && /^[A-Z]{2}$/.test(v)))) throw new Error();
    if (scene==='overview') {
      if (Object.keys(data).length!==23 || !Object.keys(sampleOverview).every(key=>
        typeof data[key]===typeof sampleOverview[key])) throw new Error();
      return presentApplication(data);
    }
    if (extended && (![data.street_address,data.postal_code,data.locality,data.birth_place].every(v=>typeof v==='string' && v.trim()) ||
        typeof data.country!=='string' || !/^[A-Z]{2}$/.test(data.country))) throw new Error();
    if (!extended && data.nationalities) throw new Error();
    presentApplication(data);
  } catch {
    if (waiting===current) conclude('unavailable');
  }
}

// Only the console shortcut opts the bank demo into a workspace.
async function api(path, body, key) {
  const headers={'Accept':'application/json'};
  if (body) headers['Content-Type']='application/json';
  if (key) headers['Idempotency-Key']=key;
  if (path.startsWith('/v1/')) headers['X-Workspace-Id']=presenter.workspace;
  const response=await fetch(path,{method:body?'POST':'GET',headers,
    body:body?JSON.stringify(body):undefined,credentials:'same-origin',cache:'no-store',
    redirect:'error',signal:AbortSignal.timeout(15000)});
  if (!response.ok) throw Object.assign(new Error('ACW request failed'), {status:response.status});
  return response.json();
}

async function enablePresenter() {
  try {
    access=await api('/showcase/access');
    if (workspace) {
      const me=await api('/admin/me');
      if (me.workspaces.some(w=>w.id===workspace) && me.checks.includes('identity') &&
          ['eudi_sandbox','simulator'].includes(me.provider)) {
        presenter={workspace,provider:me.provider,hooks:me.webhooks_enabled && workspace==='ws_default'};
      }
    }
  } catch { /* Visitors can always rehearse with synthetic data. */ }
  if (!dialog.open && phase==='start') draw();
}

function handleStatus(result) {
  const {status} = result;
  if (result.provider!==(workspaceRun()?presenter.provider:'eudi_sandbox') || result.type!=='identity' ||
      (!workspaceRun() && (result.scenario!==scenario() || result.id!==current.id ||
        result.method!==(direct?'direct':'camera')))) throw new Error();
  if (status==='pending') return false;
  if (status==='sandbox_partial' && sandbox() && (scene==='overview' || (prefill && extended))) {
    loadApplication(true);
    return true;
  }
  const passed = status===(sandbox()?'sandbox_verified':'simulated');
  if (!passed) conclude(['expired','declined','failed','cancelled'].includes(status)?status:'failed');
  else if (prefill || scene==='overview') loadApplication();
  else if (workspaceRun()) conclude('done');
  else if (scene==='shop') {
    if (typeof result.age_ok!=='boolean') conclude('failed');
    else {
      choice=result.age_ok?0:1;
      conclude(result.age_ok?'shared':'blocked');
    }
  } else conclude(scene==='supplier'?'mandate':'shared');
  return true;
}

function failure(e) {
  error=e.status || true;
  if (!workspaceRun() && e.status===401) {
    access.unlocked=false;
    current=null;
  }
}

async function poll(session) {
  if (session!==current || !dialog.open || busy) return;
  try {
    // Only the overview and bank prefill can pick up details once, outside status.
    const result=workspaceRun()?await api('/flow/view',{ticket:session.ticket}):
      await api('/showcase/status',{id:session.id});
    if (session!==current || !dialog.open || busy) return;
    if (!handleStatus(result)) timer=setTimeout(()=>poll(session),2200);
  } catch (e) {
    if (session!==current || !dialog.open || busy) return;
    failure(e);
    drawDialog();
  }
}

async function create() {
  if ((!workspaceRun() && !access.unlocked) || !live || busy) return;
  // Retry with the same key even when the creation response was lost.
  current ??= workspaceRun()?{reference:'demo-bank-'+crypto.randomUUID()}:{nonce:crypto.randomUUID()};
  busy=true;
  error=false;
  drawDialog();
  try {
    const s=workspaceRun()?await api('/v1/verifications',{type:'identity',reference:current.reference},current.reference):
      await api('/showcase/start',{scenario:scenario(),nonce:current.nonce,method:direct?'direct':'camera'});
    if ((workspaceRun() && s.reference!==current.reference) || !/^vrf_[\w-]{24}$/.test(s.id)) throw new Error();
    current.id=s.id;
    if (handleStatus(s)) return;
    current.expires=s.expires_at;
    if (!direct) {
      const url=new URL(s.verification_url);
      const ticket=url.hash.slice(1);
      if (url.origin!==location.origin || url.pathname!=='/verify' || url.search || url.username || url.password ||
          !/^vrf_[\w-]{24}\.[a-f0-9]{64}$/.test(ticket) || !ticket.startsWith(s.id+'.')) throw new Error();
      if (!english) url.searchParams.set('lang','de');
      Object.assign(current,{ticket,url:url.href});
    }
    if (sandbox()) {
      const {qr}=direct?s:await api('/flow/qr',{ticket:current.ticket,language:english?'en':'de'});
      if (!/^data:image\/svg\+xml;base64,[A-Za-z0-9+/]+=*$/.test(qr)) throw new Error();
      current.qr=qr;
    }
  } catch (e) { failure(e); }
  finally { busy=false; }
  drawDialog();
  if (!error) poll(current);
}

async function closeWallet(switchMethod=false) {
  if (busy) return;
  clearTimeout(timer);
  if (live && current?.id) {
    busy=true;
    drawDialog();
    try {
      const result=workspaceRun()?await api('/v1/verifications/'+current.id+'/cancel',{}):
        await api('/showcase/cancel',{id:current.id});
      if (switchMethod && result.status==='cancelled') {
        current=null;
        direct=!direct;
        error=false;
      } else handleStatus(result);
    } catch (e) {
      failure(e);
    } finally { busy=false; }
    if (dialog.open) drawDialog();
  } else {
    dismissDialog();
    live=false;
    direct=false;
    prefill=false;
    current=null;
    error=false;
    draw();
  }
}

stage.addEventListener('click', event=>{
  const target=event.target.closest('button');
  const action=target?.dataset.action;
  if (application && Date.now()>=application.until) return conclude('cleared');
  if (application && target?.dataset.colour) {
    application.colour=target.dataset.colour;
    stage.querySelector('.card-preview').outerHTML=cardPreview();
    stage.querySelector('[data-colour][aria-pressed=true]').focus({preventScroll:true});
    return;
  }
  if (!action || dialog.open) return;
  if (cases.includes(action)) return show(action);
  if (action==='home') return show(null);
  if (action==='reset') return show(scene);
  if (action==='privacy' && application) {
    application.hidden=!application.hidden;
    refreshApplication();
    stage.querySelector('[data-action="privacy"]').focus({preventScroll:true});
    return;
  }
  if (action==='finish' && phase==='shared' && !incomplete(application)) return conclude('done');
  if (action==='mandate' && phase==='mandate') {
    choice=Number($('mandate').value);
    return conclude(mandates[choice]>=order?'shared':'blocked');
  }
  if (phase!=='start') return;
  if (action==='more' || action==='less') {
    quantity=Math.max(1,Math.min(6,quantity+(action==='more'?1:-1)));
    draw();
    stage.querySelector('[data-action="'+action+'"]:enabled')?.focus({preventScroll:true});
  }
  if (action==='simulate' || action==='live' || action==='prefill') {
    prefill=action==='prefill' && scene==='bank' && access.dyou;
    extended=prefill && !!access.bank_full;
    live=action==='live' || prefill;
    direct=live && access.dyou && !smallScreen();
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
dialog.addEventListener('submit',async e=>{
  e.preventDefault();
  if (busy || e.target.id!=='unlock') return;
  const password=$('pass').value;
  busy=true;
  drawDialog();
  try {
    const result=await api('/showcase/unlock',{password});
    access.unlocked=result.unlocked===true;
    error=false;
  } catch (e) { failure(e); }
  finally { busy=false; drawDialog(); }
});
dialog.addEventListener('change',e=>{
  if (e.target.id==='extended' && prefill && !current) {
    extended=e.target.checked;
    drawDialog();
    $('extended').focus({preventScroll:true});
    return;
  }
  if (e.target.name!=='profile') return;
  choice=Number(e.target.value);
  $('evidence').innerHTML=evidence();
});
dialog.addEventListener('click',e=>{
  const action=e.target.closest('button')?.dataset.action;
  if (busy) return;
  if (action==='close') return closeWallet();
  if (action==='switch') return closeWallet(true);
  if ((action==='camera'||action==='direct') && !current && access.dyou) {
    direct=action==='direct';
    drawDialog();
    dialog.querySelector('[aria-pressed=true]').focus({preventScroll:true});
    return;
  }
  if (action==='leave') { dismissDialog(); return show(null); }
  if (action==='create'||action==='retry') return create();
  if (live) return;
  if (action==='decline') conclude('declined');
  if (action==='share') {
    if (scene==='overview') return presentApplication(sampleOverview);
    if (scene==='bank') return presentApplication(sample);
    const accepted=scene==='shop'?ageProofs[choice]:mandates[choice]>=order;
    conclude(accepted?'shared':'blocked');
  }
});
function refreshApplication() {
  if (scene==='overview') {
    stage.querySelector('.pid-result').outerHTML=overviewResult();
    return;
  }
  stage.querySelector('.card-preview').outerHTML=cardPreview();
  stage.querySelector('.process [aria-live]').innerHTML=applicationForm();
}
document.addEventListener('visibilitychange',()=>{
  checkExpiry();
  if (document.hidden && application && !application.hidden) {
    application.hidden=true;
    refreshApplication();
  }
});
window.addEventListener('pagehide',()=>{
  if (application || phase==='loading') show(scene);
});
window.addEventListener('pageshow',e=>{ if (e.persisted) location.reload(); });
show(entry.get('demo'));
enablePresenter();
