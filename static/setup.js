'use strict';

let english = new URLSearchParams(location.hash.slice(1)).get('lang')==='en';
const t = (de,en) => english?en:de;
const external = (url,label) =>
  `<a href="${url}" target="_blank" rel="noopener noreferrer">${label} <span aria-hidden="true">↗</span></a>`;

function render() {
  const home = '/showcase' + (english?'#lang=en':'');
  document.documentElement.lang = english?'en':'de';
  document.title = t('d-you einrichten','Set up d-you') + ' · ACW Identity';
  history.replaceState(null,'',location.pathname+(english?'#lang=en':''));
  document.getElementById('bar').innerHTML = `<div class="frame bar-inner">
    <a class="brand" href="${home}"><img src="/static/acwcube.svg" alt="" width="30" height="34">ACW <span>Identity</span></a>
    <div class="languages" role="group" aria-label="Sprache / Language">
      <button lang="de" aria-pressed="${!english}">DE</button>
      <button lang="en" aria-pressed="${english}">EN</button>
    </div></div>`;
  document.getElementById('guide').innerHTML = `
    <a class="backlink" href="${home}">← &nbsp; ${t('Alle Demos','All demos')}</a>
    <div class="eyebrow"><i></i>${t('Anleitung · Testumgebung','Setup guide · Sandbox')}</div>
    <h1>${t('d-you einrichten','Set up d-you')}<em>.</em></h1>
    <p class="lead">${t('Für die QR-Demo zeigen Sie den Code auf Ihrem Mac oder PC an. Auf Ihrem Smartphone brauchen Sie die d-you Sandbox mit einem simulierten Ausweis. Halten Sie das Demo-Passwort Ihres Gastgebers bereit.',
      'For the QR demo, display the code on your Mac or PC. Use d-you Sandbox with a simulated ID on your phone. Have the demo password from your host ready.')}</p>
    <section>
      <h2><span>01</span>${t('Sandbox-App installieren','Install the sandbox app')}</h2>
      <div class="stores">
        <div><h3>iPhone</h3>
          <p>${t('Installieren Sie TestFlight und öffnen Sie dann die Einladung auf dem iPhone. Wählen Sie „Installieren“.','Install TestFlight, then open the invitation on your iPhone and choose Install.')}</p>
          ${external('https://apps.apple.com/de/app/testflight/id899247664','Apple TestFlight')}
          ${external('https://testflight.apple.com/join/a2Qxrr2C','d-you Sandbox · iOS')}
        </div>
        <div><h3>Android</h3>
          <p>${t('Melden Sie sich mit Ihrem Google-Konto an. Treten Sie bei Bedarf dem Test bei und installieren Sie die Sandbox über Google Play.',
            'Sign in with your Google account. Join the test if needed, then install the sandbox from Google Play.')}</p>
          ${external('https://play.google.com/apps/testing/org.sprind.wallet.sandbox',t('Am Test teilnehmen','Join the test'))}
          ${external('https://play.google.com/store/apps/details?id=org.sprind.wallet.sandbox','d-you Sandbox · Android')}
        </div>
      </div>
      <p class="fine">${t('Falls der Test voll ist oder der Zugriff fehlt, wenden Sie sich an den Gastgeber. Das ACW-Passwort gilt nur für die Demo.',
        'If testing is full or access is restricted, contact your host. The ACW password only unlocks the demo.')}</p>
    </section>
    <section>
      <h2><span>02</span>${t('Testausweis hinzufügen','Add a test ID')}</h2>
      <p class="notice">${t('Verwenden Sie ausschließlich Testdaten. Scannen Sie keinen echten Ausweis und geben Sie keine echte Ausweis-PIN ein.',
        'Use test data only. Never scan a real ID card or enter your real card PIN.')}</p>
      <ol>
        <li>${t('Öffnen Sie d-you Sandbox und aktivieren Sie die Ausweissimulation („Simulate ID card“). Fehlt diese Option, stoppen Sie hier und prüfen Sie die App-Version.',
          'Open d-you Sandbox and enable “Simulate ID card”. If the option is missing, stop here and check the app version.')}</li>
        <li>${t('Wählen Sie „Digitalen Ausweis hinzufügen“. Bestätigen Sie für die simulierte Karte, dass Sie den Ausweis und die Karten-PIN haben.',
          'Select “Add digital ID”. Confirm that you have the simulated card and know its PIN.')}</li>
        <li>${t('Prüfen Sie die Beispieldaten. Verwenden Sie für die simulierte Karte eine frei gewählte sechsstellige Test-PIN und starten Sie den simulierten Scan.',
          'Check the sample data. Enter a made-up six-digit test PIN for the simulated card and start the simulated scan.')}</li>
        <li>${t('Legen Sie in der Wallet einen eigenen Code für die Freigabe fest. Sobald der Testausweis sichtbar ist, sind Sie bereit.',
          'Set your own approval code in the wallet. When the test ID appears, you are ready.')}</li>
      </ol>
    </section>
    <section>
      <h2><span>03</span>${t('Eine Demo ausprobieren','Try a demo')}</h2>
      <ol>
        <li>${t('Wählen Sie „Ausweis ansehen → Mit d-you prüfen“ für alle 23 Angaben oder „Antrag mit d-you ausfüllen“ für das Bankbeispiel. Die freigegebenen Testdaten erscheinen auf dem Bildschirm, auf dem Sie die Anfrage gestartet haben. Mit „Nur Identität prüfen“ bleiben die Daten beim Kontoantrag verborgen. Geben Sie bei Bedarf das Demo-Passwort ein.',
          'Choose “View test ID → Verify with d-you” for all 23 fields or “Fill in with d-you” for the bank example. The shared test details appear on the screen that started the request. “Verify identity only” keeps them hidden in the bank demo. Enter the demo password if prompted.')}</li>
        <li>${t('Am Computer ist „d-you Scanner“ vorausgewählt. Wählen Sie „QR-Code erstellen“ und scannen Sie den Code direkt in der d-you Sandbox. Verwenden Sie nur einen vor Ort selbst gestarteten Code. Er gilt höchstens drei Minuten.',
          'On a computer, “d-you scanner” is selected by default. Choose “Create QR code” and scan inside d-you Sandbox. Only scan a code you started in person. It lasts up to three minutes.')}</li>
        <li>${t('Prüfen Sie A Complex World GmbH, Zweck und Testdaten in d-you. Bestätigen Sie nur dort. Die Demo zeigt das Ergebnis automatisch.',
          'Check A Complex World GmbH, the purpose and test data in d-you. Approve only in the wallet. The demo updates automatically.')}</li>
      </ol>
      <h3 class="alternative">${t('Kamera & Browser','Camera & browser')}</h3>
      <p>${t('Falls der App-Scanner den Code nicht erkennt, wählen Sie „Zu Kamera & Browser wechseln“ und erstellen Sie einen neuen QR-Code. Scannen Sie ihn mit der Kamera-App. Auf dem iPhone verwenden Sie Safari und vermeiden den Codescanner im Kontrollzentrum.',
        'If the scanner cannot read the code, choose “Switch to camera & browser” and create a fresh QR code. Scan it with Camera. On iPhone, use Safari and avoid Code Scanner in Control Center.')}</p>
      <p>${t('Bereits am Smartphone? Wählen Sie „Kamera & Browser“, „Prüfung starten“ und „Auf diesem Gerät öffnen“. Tippen Sie im Browser auf „Auf diesem Gerät fortfahren“ und „d-you öffnen“. Kehren Sie nach der Freigabe in denselben Browser zurück.',
        'On your phone, choose “Camera & browser”, “Start check” and “Open on this device”. In the browser, choose “Continue on this phone” and “Open d-you”. After approval return to the same browser.')}</p>
      <a class="primary" href="${home}">${t('Zu den Demos','Go to demos')} →</a>
    </section>
    <details><summary>${t('Safari meldet eine ungültige Adresse oder die Rückkehr schlägt fehl','Safari reports an invalid address or the return fails')}</summary>
      <p>${t('Öffnen Sie d-you Sandbox direkt und prüfen Sie, ob der Testausweis vorhanden ist. Bei einem Startfehler nutzen Sie den alternativen d-you-Link. Nach einem abgelaufenen oder bereits verwendeten Link starten Sie mit einem neuen QR-Code.',
        'Open d-you Sandbox directly and check that the test ID is present. Try the alternate d-you link if launch fails. For an expired or used link, start again with a fresh QR code.')}</p>
    </details>
    <aside><h3>${t('Die reguläre d-you Wallet','The standard d-you wallet')}</h3>
      <p>${t('Informationen zur regulären App und zur Verfügbarkeit finden Sie beim Bund. Für diese Demos verwenden Sie bitte die Sandbox oben.',
        'See the official pages for the standard app and availability. Use the sandbox above for these demos.')}</p>
      ${external('https://d-you.gov.de/'+(english?'en':''),'d-you')}
      ${external('https://d-you.gov.de/'+(english?'en/first-steps':'erste-schritte'),t('Erste Schritte','First steps'))}
      ${external('https://identity-docs.scrive.com/guides/providers/eudi-wallet/testing',t('Testausweis · Anleitung von Scrive (EN)','Test ID · Scrive guide'))}
    </aside>`;
}
document.getElementById('bar').addEventListener('click',e=>{
  if (!e.target.matches('button[lang]')) return;
  english=e.target.lang==='en';
  render();
  document.querySelector('[aria-pressed=true]').focus({preventScroll:true});
});
render();
