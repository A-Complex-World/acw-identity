'use strict';

// All icons and illustrations are local. Never send verification metadata to third parties.
const symbols = {
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  external: 'M14 4h6v6m0-6L10 14m0-9H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-5',
  menu: 'M3 6h18M3 12h18M3 18h18',
  x: 'm6 6 12 12M6 18 18 6',
  plus: 'M12 5v14M5 12h14',
  chevrons: 'm8 9 4-4 4 4m-8 6 4 4 4-4',
  right: 'm9 6 6 6-6 6',
  stack: 'm12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  grid: 'M3 4a1 1 0 0 1 1-1h5a1 1 0 0 1 1 1v6H3zm11-1h6a1 1 0 0 1 1 1v6h-7zM3 14h7v7H4a1 1 0 0 1-1-1zm11 0h7v6a1 1 0 0 1-1 1h-6z',
  key: 'M15.5 9h.01M8 14l-5 5v3h4v-3h3l3.1-3.1A7 7 0 1 0 8 11z',
  book: 'M12 6Q8 3 2 5v15q6-2 10 1 4-3 10-1V5q-6-2-10 1v15',
  user: 'M4 21v-1a8 6 0 0 1 16 0v1M8 7a4 4 0 1 1 8 0 4 4 0 1 1-8 0Z',
  logout: 'M10 4H5a1 1 0 0 0-1 1v14a1 1 0 0 0 1 1h5m5-13 5 5-5 5M9 12h11',
  flask: 'M8 3h8m-6 0v7L4 19a1.4 1.4 0 0 0 1 2h14a1.4 1.4 0 0 0 1-2l-6-9V3M7 15h10',
  eye: 'M2 12q10-16 20 0-10 16-20 0Zm7 0a3 3 0 1 0 6 0 3 3 0 0 0-6 0Z',
  hide: 'm3 3 18 18m-4-4q-8 8-15-5l4-5m4-3q7-1 12 8l-2 3',
  id: 'M3 5h18a1 1 0 0 1 1 1v12a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1ZM6 10a2 2 0 1 0 4 0 2 2 0 1 0-4 0Zm-1 6q3-5 6 0m3-6h5m-5 4h3',
  shield: 'M12 2q4 3 8 3v7q0 6-8 10-8-4-8-10V5q4 0 8-3ZM8.5 12l2 2 5-5',
  check: 'm5 12 5 5L20 7',
  success: 'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0Zm6 0 3 3 5-6',
  clock: 'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0ZM12 6v6l4 2',
  stop: 'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0ZM5 5l14 14',
  search: 'M3 10a7 7 0 1 0 14 0 7 7 0 1 0-14 0ZM15 15l6 6',
  refresh: 'M20 5v6h-6M4 19v-6h6M5 9a8 8 0 0 1 15 1M4 14a8 8 0 0 0 15 1',
  copy: 'M9 9h12v12H9zM5 15H3V3h12v2',
  code: 'm7 7-5 5 5 5M17 7l5 5-5 5M14 3l-4 18',
  info: 'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0ZM12 11v5m0-9h.01',
};
const $ = selector => document.querySelector(selector);
const $$ = selector => [...document.querySelectorAll(selector)];
const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[ch]);
const icon = name => `<svg class="icon" aria-hidden="true" width="20" height="20" fill="none" stroke="currentColor"
  stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" viewBox="0 0 24 24"><path d="${symbols[name]}"/></svg>`;
const brand = `<svg width="34" height="34" viewBox="0 0 36 36" fill="none" aria-hidden="true">
  <rect width="36" height="36" rx="10" fill="#2555e7"/>
  <path d="M5 27 16 7h4l-2.5 9L11 27zM20 13l11 14h-6l-7-9zM17.5 22l3 5h-6z" fill="white"/>
  </svg><span><b>ACW</b> Identity</span>`;
function illustration(id) {
  return `<svg viewBox="0 0 480 360" fill="none" aria-hidden="true">
    <defs>
      <linearGradient id="card-${id}" x1="0" x2="1" y1="0" y2="1">
        <stop stop-color="#557fff"/><stop offset="1" stop-color="#143ad1"/>
      </linearGradient>
      <linearGradient id="back-${id}" x1="0" x2="1" y1="0" y2="1">
        <stop stop-color="#f8fbff"/><stop offset="1" stop-color="#d2e0ff"/>
      </linearGradient>
      <pattern id="grid-${id}" width="12" height="12" patternUnits="userSpaceOnUse"><circle cx="6" cy="6" r="1" fill="#2456e5" opacity=".22"/></pattern>
    </defs>
    <circle cx="242" cy="182" r="159" fill="url(#grid-${id})"/>
    <g stroke="#afc7ff">
      <circle cx="242" cy="182" r="150" opacity=".7"/>
      <circle cx="242" cy="182" r="116" opacity=".55"/>
      <path d="M44 241h22q12 0 12-12V129q0-12 12-12h92M288 219h85q13 0 13-13v-77q0-12 12-12h40" stroke-width="2" stroke-dasharray="4 5"/>
      <circle cx="42" cy="241" r="6" fill="white" stroke-width="3"/><circle cx="438" cy="117" r="6" fill="white" stroke-width="3"/>
    </g>
    <g transform="rotate(10 250 155)">
      <rect x="138" y="77" width="223" height="144" rx="20" fill="url(#back-${id})" stroke="white" stroke-width="3"/>
      <rect x="160" y="96" width="74" height="8" rx="4" fill="#a5beff"/>
    </g>
    <g class="front-card" transform="rotate(-9 229 192)">
      <rect x="106" y="114" width="244" height="157" rx="21" fill="url(#card-${id})"/>
      <path d="M108 233q93 19 199-119h22q21 0 21 21v115q0 21-21 21H127q-19 0-19-20z" fill="#173ac7" opacity=".22"/>
      <g fill="white">
        <rect x="130" y="143" width="65" height="73" rx="12" opacity=".17"/>
        <circle cx="162" cy="169" r="13"/>
        <path d="M141 203a21 17 0 0 1 42 0Z"/>
        <rect x="215" y="151" width="99" height="10" rx="5"/>
        <rect x="215" y="174" width="71" height="8" rx="4" opacity=".64"/>
        <rect x="215" y="195" width="84" height="8" rx="4" opacity=".64"/>
        <path d="M131 242h120" stroke="white" stroke-dasharray="3 5" stroke-width="12" opacity=".55"/>
      </g>
    </g>
    <g class="check-medal">
      <circle cx="327" cy="239" r="49" fill="#fff"/><circle cx="327" cy="239" r="40" fill="#dbf9f1"/>
      <path d="m309 239 12 12 24-25" stroke="#068562" stroke-linecap="round" stroke-linejoin="round" stroke-width="8"/>
    </g>
    <path d="m101 76 3-10 3 10 10 3-10 3-3 10-3-10-10-3zm293 174 3-9 3 9 9 3-9 3-3 9-3-9-9-3z" fill="#6a94fa"/>
  </svg>`;
}

$$('.brand').forEach(el => {el.innerHTML = brand;});
$$('[data-icon]').forEach(el => {el.innerHTML = icon(el.dataset.icon);});
$('.art').innerHTML = illustration('login');
const main = $('#main');
const modal = $('#modal');
const workspaceSelect = $('#workspace');
const paths = {sessions: 'Sessions', workspaces: 'Workspaces', keys: 'API keys', docs: 'API reference'};
const statuses = {
  pending: 'Pending', simulated: 'Simulated', sandbox_verified: 'Sandbox verified',
  declined: 'Declined', failed: 'Failed', expired: 'Expired', cancelled: 'Cancelled'
};
const decisions = {needs_review:'Needs review', approved:'Test approved', rejected:'Test rejected'};
const isSimulator = () => me.provider === 'simulator';
const providerLabel = name => name === 'simulator' ? 'Simulator' : 'EUDI sandbox';
const sessionType = name => ({identity:'Identity', age_over_18:'Age 18+', pid_name:'PID name'})[name];
const date = value => new Date(value).toLocaleString(undefined, {
  day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit'
});
const time = value => new Date(value).toLocaleTimeString(undefined, {
  hour: '2-digit', minute: '2-digit', second: '2-digit'
});
function badge(status) {
  return `<span class="badge ${esc(status)}">${esc(statuses[status] || status)}</span>`;
}
function note(text) { return `<aside class="note">${icon('info')}<div>${text}</div></aside>`; }
function heading(title, description, button = '') {
  return `<div class="page-heading"><div><h1>${title}</h1><p>${description}</p></div>${button}</div>`;
}
function button(action, symbol, label, cls = 'primary') {
  return `<button type="button" class="${cls}" data-action="${action}">${symbol ? icon(symbol) : ''}${label}</button>`;
}
let me, workspace, page, sessions, detail, secret;
let viewId = 0, dialogId = 0, listId = 0, toastTimer, polling = false;
function toast(message) {
  const box = $('#toast');
  clearTimeout(toastTimer);
  box.textContent = message;
  box.hidden = false;
  toastTimer = setTimeout(() => {box.hidden = true;}, 3400);
}

async function request(path, {body, createKey} = {}) {
  const headers = {Accept: 'application/json'};
  if (body) headers['Content-Type'] = 'application/json';
  if (createKey) headers['Idempotency-Key'] = createKey;
  if (path.startsWith('/v1/')) headers['X-Workspace-Id'] = workspace.id;
  const response = await fetch(path, {
    method: body ? 'POST' : 'GET', headers, credentials: 'same-origin', cache: 'no-store',
    body: body && JSON.stringify(body), signal: AbortSignal.timeout(25000)
  });
  const result = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && path !== '/admin/login') {
      signIn(me ? 'Your session expired. Please sign in again.' : '');
      throw new Error('Sign in to continue.');
    }
    const error = result?.detail;
    throw new Error(typeof error === 'string' ? error : `Request failed (${response.status}). Please try again.`);
  }
  return result;
}
function signIn(message = '') {
  viewId++;
  closeDialog();
  me = workspace = sessions = null;
  workspaceSelect.replaceChildren();
  $('#workspace-avatar').textContent = $('#current-name').textContent = '';
  main.replaceChildren();
  $('#app').hidden = $('#loading').hidden = true;
  $('#login').hidden = false;
  $('#login-form .error').textContent = message;
  $('#password').value = '';
  setPasswordVisible(false);
  $('#password').focus();
  document.title = 'Sign in · ACW Identity';
}
function setPasswordVisible(visible) {
  $('#password').type = visible ? 'text' : 'password';
  const btn = $('[data-action="show-password"]');
  btn.innerHTML = icon(visible ? 'hide' : 'eye');
  btn.setAttribute('aria-label', visible ? 'Hide password' : 'Show password');
}
function setWorkspace(id) {
  workspace = me.workspaces.find(w => w.id === id) || me.workspaces[0];
  workspaceSelect.innerHTML = me.workspaces.map(w => `<option value="${esc(w.id)}">${esc(w.name)}</option>`).join('');
  workspaceSelect.value = workspace.id;
  workspaceSelect.title = workspace.name;
  $('#workspace-avatar').textContent = workspace.name.slice(0, 2).toUpperCase();
  $('#current-name').textContent = workspace.name;
  $('#provider').textContent = providerLabel(me.provider);
  $('#showcase').href = '/showcase#workspace=' + encodeURIComponent(workspace.id);
}
async function start() {
  const data = await request('/admin/me');
  me = data;
  $('#demo-password').hidden = !data.demo_passwords;
  setWorkspace(workspace?.id);
  $('#loading').hidden = $('#login').hidden = true;
  $('#app').hidden = false;
  renderPage();
}
function menu(open) {
  $('#rail').classList.toggle('open', open);
  $('#menu-button').setAttribute('aria-expanded', open);
}
function navigate(name) {
  if (location.hash === `#${name}`) renderPage();
  else location.hash = name;
}
function renderPage() {
  if (!me) return;
  viewId++;
  closeDialog();
  menu(false);
  sessions = null;
  page = Object.hasOwn(paths, location.hash.slice(1)) ? location.hash.slice(1) : 'sessions';
  for (const link of $$('nav a')) {
    if (link.hash === `#${page}`) link.setAttribute('aria-current','page');
    else link.removeAttribute('aria-current');
  }
  $('#current-page').textContent = paths[page];
  document.title = `${paths[page]} · ACW Identity`;
  if (page === 'sessions') {
    main.innerHTML = '<div role="status">Loading sessions…</div>';
    loadSessions();
  } else if (page === 'workspaces') renderWorkspaces();
  else if (page === 'keys') renderKeys();
  else renderDocs();
  main.focus({preventScroll: true});
  window.scrollTo(0, 0);
}
/* Sessions */
async function loadSessions(manual = false) {
  const view = viewId, latest = ++listId;
  const refresh = $('[data-action="refresh"]');
  if (manual) refresh?.classList.add('spin');
  try {
    const data = await request('/v1/verifications');
    if (view !== viewId || latest !== listId) return;
    if (sessions?.items.length && data.items.length) {
      const changed = JSON.stringify(sessions) !== JSON.stringify(data);
      sessions = data;
      if (changed) {
        $('#stats').innerHTML = metrics();
        renderRows();
      }
    } else if (!sessions || sessions.items.length !== data.items.length) {
      sessions = data;
      renderSessions();
    }
    const error = $('#list-error');
    if (error) error.textContent = '';
    if (manual) toast('Sessions updated');
  } catch (error) {
    if (view !== viewId || latest !== listId) return;
    if (sessions) $('#list-error').textContent = `Unable to refresh sessions. ${error.message}`;
    else main.innerHTML = `${heading('Sessions', esc(error.message), button('refresh','refresh','Try again'))}`;
  } finally {refresh?.classList.remove('spin');}
}
function metrics() {
  const data = sessions.items;
  const pending = data.filter(s => s.status === 'pending').length;
  const passed = data.filter(s => ['simulated','sandbox_verified'].includes(s.status)).length;
  return [
    ['stack','Sessions',data.length,'blue'],
    ['clock','Pending',pending,'amber'],
    ['success','Completed',passed,'teal'],
    ['stop','Unsuccessful',data.length - pending - passed,'slate']
  ].map(([symbol, label, value, color]) => `<div class="metric">
    <div><span class="${color}">${icon(symbol)}</span>${label}</div><strong>${value}</strong></div>`).join('');
}
function renderSessions() {
  const create = button('new-session','plus','New session');
  const subtitle = isSimulator()
    ? 'Simulate identity and age checks with synthetic data.'
    : 'Test registered checks with sandbox wallet credentials.';
  if (!sessions.items.length) {
    main.innerHTML = heading('Sessions', subtitle) + `
      <div id="list-error" class="error" role="status"></div>
      <section class="hero">
        <div>
          <div class="eyebrow">${isSimulator() ? 'Built-in simulator' : 'EUDI sandbox'}</div>
          <h2>Run your first check</h2>
          <p>Create a session, open the verification link and ${isSimulator() ? 'try the simulated wallet' : 'use a compatible test wallet'}. Your results will appear here.</p>
          ${create}
        </div>
        <div class="hero-art">${illustration('hero')}</div>
      </section>
      <h2 class="section-title">Connect your application</h2>
      <section class="shortcuts">
        <a href="#keys"><span class="tile">${icon('key')}</span><div><h3>API keys</h3><p>Manage your workspace key.</p></div>${icon('arrow')}</a>
        <a href="#docs"><span class="tile">${icon('code')}</span><div><h3>API reference</h3><p>Start with a cURL example.</p></div>${icon('arrow')}</a>
      </section>`;
    return;
  }
  main.innerHTML = heading('Sessions', subtitle, create) + `
    <div id="list-error" class="error" role="status"></div>
    <section class="panel" aria-label="Session totals">
      <div id="stats">${metrics()}</div>
    </section>
    <section class="panel table-panel" aria-label="Sessions">
      <div class="filters">
        <label class="search">${icon('search')}<input id="query" type="search" placeholder="Search reference or ID" aria-label="Search reference or ID" autocomplete="off"></label>
        <select id="status-filter" aria-label="Filter by status"><option value="">All statuses</option>
          ${Object.entries({...statuses,...decisions}).map(([id,label]) => `<option value="${id}">${label}</option>`).join('')}</select>
        <button type="button" class="secondary" data-action="refresh" title="Refresh sessions" aria-label="Refresh sessions">${icon('refresh')}</button>
      </div>
      <table class="sessions-table">
        <thead><tr><th>Reference</th><th>Check</th><th>Status</th><th>Created</th><th aria-label="Open session"></th></tr></thead>
        <tbody id="rows"></tbody>
      </table>
      <div class="empty" id="no-results" hidden>No matching sessions. ${button('clear','','Clear filters','text-button')}</div>
      <div class="table-foot" id="result-count"></div>
    </section>`;
  $('#query').addEventListener('input',renderRows);
  $('#status-filter').addEventListener('change',renderRows);
  renderRows();
}
function renderRows() {
  const query = $('#query').value.toLowerCase().trim();
  const status = $('#status-filter').value;
  const filtered = sessions.items.filter(s =>
    (!status || s.status === status || s.review_decision === status) &&
    (!query || [s.reference, s.id].some(value => value.toLowerCase().includes(query))));
  const currentFocus = $('#rows button:focus')?.dataset.id;
  $('#rows').innerHTML = filtered.map(s => `<tr data-action="detail" data-id="${esc(s.id)}">
    <td><button class="row-link" data-action="detail" data-id="${esc(s.id)}">${esc(s.reference)}</button>
      <small>${esc(providerLabel(s.provider))}</small></td>
    <td>${sessionType(s.type)}</td><td>${badge(s.status)}${s.review_decision ? `<small class="review-state">${esc(decisions[s.review_decision])}</small>` : ''}</td><td>${date(s.created_at)}</td>
    <td>${icon('right')}</td></tr>`).join('');
  if (currentFocus) $$('#rows button').find(el => el.dataset.id === currentFocus)?.focus({preventScroll:true});
  $('#no-results').hidden = filtered.length !== 0;
  let count = `${filtered.length} of ${sessions.items.length} sessions`;
  if (sessions.total > sessions.items.length) count += ` · Totals and filters cover the newest ${sessions.items.length} of ${sessions.total}.`;
  $('#result-count').textContent = count;
}

/* Workspaces and API documentation */
function renderWorkspaces() {
  main.innerHTML = heading('Workspaces','Each workspace has separate sessions and its own API key.',
    button('new-workspace','plus','New workspace')) + `
    <section class="panel workspace-list">${me.workspaces.map(w => `<div class="workspace-row">
      <span class="avatar">${esc(w.name.slice(0,2).toUpperCase())}</span>
      <div><h3>${esc(w.name)}</h3><small>Created ${date(w.created_at)}</small></div>
      ${w.id === workspace.id ? `<span class="active-label">${icon('check')} Active</span>` :
        `<button class="secondary" data-action="switch" data-id="${esc(w.id)}" aria-label="Switch to ${esc(w.name)}">Switch</button>`}
    </div>`).join('')}</section>
    ${note('The operator account can access every workspace. For application access, use the API key of a single workspace.')}`;
}
function renderKeys() {
  const exists = !!workspace.key_hint;
  main.innerHTML = heading('API keys','Authenticate requests from your application server.') + `
    <section class="panel padded">
      <div class="key-heading"><span class="tile">${icon('key')}</span><div><h2>${esc(workspace.name)}</h2>
        <p>Workspace key</p></div></div>
      <div class="key-row">${exists ? `<code>${esc(workspace.key_hint)}</code>` : '<span>No key issued yet.</span>'}
        ${button('key', exists ? 'refresh' : 'plus', exists ? 'Rotate key' : 'Generate key')}</div>
      <p class="hint">A new key is shown once. Keep it on your server and out of client code, logs and source control.</p>
    </section>
    <a class="next" href="#docs">Read the API reference ${icon('arrow')}</a>`;
}
function example(title, content, id) {
  return `<section class="snippet">
    <div class="snippet-bar"><span>${title}</span>
      <button class="icon-button" data-action="copy" data-target="${id}" aria-label="Copy ${title}" title="Copy">${icon('copy')}</button></div>
    <pre tabindex="0"><code id="${id}">${esc(content)}</code></pre></section>`;
}
function renderDocs() {
  const base = me.base_url.replace(/\/$/, '');
  const create = `curl -X POST '${base}/v1/verifications' \\
  -H "Authorization: Bearer $ACW_API_KEY" \\
  -H 'Content-Type: application/json' \\
  -d '{"reference":"test_123","type":"${me.checks[0]}"}'`;
  const get = `curl "${base}/v1/verifications/$SESSION_ID" \\
  -H "Authorization: Bearer $ACW_API_KEY"`;
  const callback = me.webhooks_enabled && workspace.id === 'ws_default';
  main.innerHTML = heading('API reference', 'Create a session and read the outcome from your server.',
    `<a href="/openapi.json" target="_blank" rel="noopener" class="secondary">OpenAPI JSON ${icon('external')}</a>`) + `
    <div class="docs">
      ${note(`${isSimulator() ? 'Simulator results are synthetic.' : 'Use only EUDI sandbox credentials.'} A completed session is never a production KYC decision.`)}
      <h2>1. Create a session</h2>
      <p>Store the <a href="#keys">workspace key</a> in your server environment as <code>ACW_API_KEY</code>.
        Use an opaque test reference. Available types include <code>${esc(me.checks.join(", "))}</code>.</p>
      ${example('Create session', create, 'create-code')}
      <p>For retries, send the same unique <code>Idempotency-Key</code> header with the same request body.</p>
      <h2>2. Open the link</h2>
      <p>Read the <code>verification_url</code> in the response and open it in a browser.
        This private link expires after ten minutes. Save the response <code>id</code> as <code>SESSION_ID</code>.</p>
      <h2>3. Retrieve the outcome</h2>
      ${example('Get session', get, 'get-code')}
      <p>While <code>status</code> is <code>pending</code>, poll every few seconds.
        ${isSimulator() ? 'Successful tests return <code>simulated</code>.' : 'Successful wallet tests return <code>sandbox_verified</code>.'}
        Test claims are available in <code>result.claims</code> for up to five minutes after completion.</p>
      <p>Other final statuses include <code>declined</code>, <code>failed</code>, <code>expired</code> and <code>cancelled</code>.
        Use <code>POST /v1/verifications/{id}/cancel</code> with <code>{}</code> to cancel a pending session.</p>
      <h2>4. Review an identity case</h2>
      <p>After a successful identity test, open the session in the console to record a KYC review.
        Read the decision and history with <code>GET /v1/verifications/{id}/review</code>.
        Only an operator can change a review.</p>
      <h2>Webhooks</h2>
      <p>${callback ? 'Server-side webhook delivery is enabled for the default workspace. Refer to the deployment guide for signature checks.' :
        'Use polling for this workspace. The server supports one configured webhook destination for the default workspace.'}</p>
    </div>`;
}

/* Dialogs use native focus trapping and Escape handling. */
function closeDialog() {
  dialogId++;
  if (modal.open) modal.close();
  modal.replaceChildren();
  modal.className = '';
  detail = secret = null;
}
function showDialog(title, body, cls = '') {
  closeDialog();
  modal.className = cls;
  modal.innerHTML = `<div class="modal-header"><h2 id="modal-heading">${title}</h2>
    <button class="icon-button" data-action="close" aria-label="Close">${icon('x')}</button></div>
    <div class="modal-body">${body}<div class="error" role="alert"></div></div>
    <div class="feedback" role="status"></div>`;
  modal.showModal();
}
function actions(label, danger = false) {
  return `<div class="actions">${button('close','','Cancel','secondary')}
    <button type="submit" class="${danger ? 'danger' : 'primary'}">${label}</button></div>`;
}
function newSession() {
  const ref = `test_${crypto.randomUUID().slice(0,8)}`;
  showDialog('New session', `<form id="new-session">
    <label for="reference">Reference</label>
    <input autofocus id="reference" name="reference" required maxlength="80" pattern="[A-Za-z0-9._:\\-]{1,80}" value="${ref}" autocomplete="off" spellcheck="false">
    <p class="hint">Use a test ID with letters, digits or . _ : -</p>
    <fieldset><legend>Verification type</legend>
      <label class="choice"><input type="radio" name="type" value="identity" checked>${icon('id')}<span>Identity<small>Given name, family name and date of birth</small></span></label>
      <label class="choice"><input type="radio" name="type" value="age_over_18">${icon('shield')}<span>Age 18+<small>Request proof of age only</small></span></label>
      <label class="choice"><input type="radio" name="type" value="pid_name">${icon('id')}<span>PID name<small>Organisation credential demo · given and family names only</small></span></label>
    </fieldset>
    ${note(`${providerLabel(me.provider)} · Use synthetic data only.`)}
    ${actions('Create session')}</form>`);
  for (const input of document.querySelectorAll('#new-session input[name="type"]')) {
    if (!me.checks.includes(input.value)) input.closest('label').remove();
  }
  $('#new-session input[name="type"]').checked = true;
  $('#reference').select();
}
function newWorkspace() {
  showDialog('New workspace', `<form id="new-workspace">
    <label for="workspace-name">Workspace name</label>
    <input id="workspace-name" name="name" required autofocus maxlength="60" placeholder="Test integration" autocomplete="off">
    <p class="hint">You’ll receive a separate API key for this workspace.</p>
    ${actions('Create workspace')}</form>`);
}
function keyConfirmation() {
  const rotate = !!workspace.key_hint;
  showDialog(rotate ? 'Rotate API key?' : 'Generate API key?', `<form id="key-form">
    <p>${rotate ? `This immediately revokes the existing key for <strong>${esc(workspace.name)}</strong>. Applications using that key will need to switch to the new key.` :
    `Create a server key for <strong>${esc(workspace.name)}</strong>. You can view the full key only once.`}</p>
    ${actions(rotate ? 'Rotate key' : 'Generate key',rotate)}</form>`);
}
async function demoPassword(action) {
  const current = dialogId;
  const data = await request('/admin/demo-password', action ? {body:{action}} : {});
  if (current !== dialogId || !me) return;
  if (action === 'revoke') {
    closeDialog();
    return toast('Guest access revoked. Pending guest checks cancelled.');
  }
  const active = data.expires_at;
  if (data.password) {
    showDialog('Guest demo password', `
      <p>Share <strong>${esc(location.origin)}/showcase</strong> and this password privately. It expires at ${date(active)}. You can only copy it now.</p>
      <div class="secret-field"><code id="secret">••••••••••••••</code>
        <button data-action="reveal" class="icon-button" aria-label="Show demo password">${icon('eye')}</button></div>
      <div class="actions">${button('copy-key','copy','Copy password','secondary')}${button('close','','Done')}</div>`, 'key-reveal');
    secret = data.password;
    return;
  }
  showDialog('Demo password', `
    <p>Guests can scan d-you sandbox codes in the enabled demos for two hours. They cannot open the console or see workspace data.</p>
    ${active ? note('One password is active across this installation until ' + date(active) +
      '. Replacing or revoking it signs guests out and cancels pending guest checks.') : ''}
    <div class="actions">${active ? button('revoke-demo','','Revoke','danger') : button('close','','Cancel','secondary')}
    ${button('issue-demo','key',active ? 'Replace password' : 'Create password')}</div>`);
}
function showKey(data) {
  const index = me.workspaces.findIndex(w => w.id === data.workspace.id);
  if (index >= 0) me.workspaces[index] = data.workspace;
  else me.workspaces.push(data.workspace);
  setWorkspace(data.workspace.id);
  renderPage();
  showDialog('Save your API key', `
    <p>This key grants access to <strong>${esc(workspace.name)}</strong>. Store it securely now. It cannot be retrieved after you close this window.</p>
    <div class="secret-field"><code id="secret">••••••••••••••••••••••••</code>
      <button data-action="reveal" class="icon-button" aria-label="Show API key">${icon('eye')}</button></div>
    <div class="actions">${button('copy-key','copy','Copy key','secondary')}${button('close','','Done')}</div>`, 'key-reveal');
  secret = data.api_key;
}
function formatClaim(value) {
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';
  return typeof value === 'string' ? value : JSON.stringify(value);
}
function detailsBody(s) {
  const claims = Object.entries(s.result?.claims || {});
  const reviewable = s.type === 'identity' && ['simulated','sandbox_verified'].includes(s.status);
  const pending = s.status === 'pending';
  const link = s.verification_url && new URL(s.verification_url, location.origin);
  const safeLink = link?.origin === location.origin ? link.href : null;
  const warnings = {
    simulated: 'Simulated outcome using synthetic data.',
    sandbox_verified: 'Verified in the EUDI sandbox only.',
    declined: 'The request was declined.',
    failed: 'The check could not be completed.',
    expired: 'The verification link has expired.',
    cancelled: 'The session was cancelled.'
  };
  return `<div class="detail-title"><h3>${esc(s.reference)}</h3>${badge(s.status)}</div>
    ${pending && safeLink ? `<section class="verification-link">
      <h3>Verification link</h3>
      ${s.provider === 'eudi_sandbox' ? `<div class="handoff">
        <img id="phone-qr" width="216" height="216" hidden alt="Scan to open this session on your phone">
        <p>Use your phone’s <strong>Camera app</strong>. On iPhone, skip Code Scanner in Control Center. Open the link in your default browser and share only your sandbox PID.</p>
      </div>` : '<p>Open the simulator to share or decline test data.</p>'}
      <div class="link-buttons">
        <a href="${esc(safeLink)}" target="_blank" rel="noopener noreferrer" class="primary">Open link ${icon('external')}</a>
        <button class="secondary" data-action="copy-link">${icon('copy')} Copy link</button>
      </div></section>` : note(esc(warnings[s.status] || 'Waiting for an update.') +
        (reviewable ? ' <button class="jump" data-action="review">Go to KYC review</button>' : ''))}
    <dl class="facts">
      <dt>Session ID</dt><dd><code id="session-id">${esc(s.id)}</code>
        <button class="icon-button" data-action="copy" data-target="session-id" title="Copy ID" aria-label="Copy session ID">${icon('copy')}</button></dd>
      <dt>Check</dt><dd>${sessionType(s.type)}</dd>
      <dt>Provider</dt><dd>${esc(providerLabel(s.provider))}</dd>
      <dt>Created</dt><dd>${date(s.created_at)}</dd>
      ${pending ? `<dt>Expires</dt><dd>${date(s.expires_at)}</dd>` : ''}
    </dl>
    <section class="subsection"><h3>Requested claims</h3>
      <div class="claims">${s.required_claims.map(claim => `<code>${esc(claim)}</code>`).join('')}</div>
    </section>
    ${claims.length ? `<section class="subsection" id="claims-data"><h3>Temporary test data</h3><p class="hint">Available until ${time(s.result.available_until)}</p><dl class="facts">
      ${claims.map(([key,value]) => `<dt>${esc(key.replaceAll('_',' '))}</dt><dd>${esc(formatClaim(value))}</dd>`).join('')}
    </dl></section>` : ''}
    ${reviewable ? '<div id="review-panel" tabindex="-1"></div>' : ''}
    <section class="subsection"><h3>Activity</h3>
      <ol class="timeline">${s.events.map(event => `<li>
        <span>${esc(event.status === 'pending' ? 'Session created' : statuses[event.status] || event.status)}</span>
        <time title="${date(event.at)}">${time(event.at)}</time></li>`).join('')}</ol>
    </section>
    ${pending ? `<div class="drawer-actions">
      <span class="live">Auto-refresh on</span>${button('confirm-cancel','','Cancel session','text-button warn')}</div>` : ''}`;
}
async function loadDetail(id, first = true) {
  if (first) showDialog('Session details','<div id="detail" role="status">Loading session…</div>', 'drawer');
  const current = dialogId;
  try {
    const updated = await request(`/v1/verifications/${encodeURIComponent(id)}`);
    if (current !== dialogId) return;
    if (JSON.stringify(updated) !== JSON.stringify(detail)) {
      $('#detail').innerHTML = detailsBody(updated);
      detail = updated;
      const qr = $('#phone-qr');
      if (qr) {
        const ticket = new URL(updated.verification_url, location.origin).hash.slice(1);
        request('/flow/qr', {body: {ticket}}).then(data => {
          if (qr.isConnected && data.qr?.startsWith('data:image/svg+xml;base64,')) {
            qr.src = data.qr;
            qr.hidden = false;
          }
        }).catch(() => {
          if (qr.isConnected) qr.nextElementSibling.textContent = 'QR unavailable. Open the link on your phone instead.';
        });
      }
      if ($('#review-panel') && window.mountAcwReview) {
        window.mountAcwReview($('#review-panel'), updated, workspace.id);
      }
      clearExpiredClaims();
      if (updated.status !== 'pending') loadSessions();
    }
    $('.modal-body .error').textContent = '';
  } catch (error) {
    if (current !== dialogId) return;
    if (first) $('#detail').textContent = '';
    $('.modal-body .error').textContent = error.message;
  }
}
function clearExpiredClaims() {
  const result = detail?.result;
  if (result?.available_until && Date.now() >= Date.parse(result.available_until)) {
    result.claims = null;
    $('#claims-data')?.remove();
  }
}
function confirmCancel() {
  const id = detail.id;
  showDialog('Cancel session?', `<form id="cancel-session" data-id="${esc(id)}">
    <p>The verification link for <strong>${esc(detail.reference)}</strong> will stop working.</p>
    <div class="actions">
      <button type="button" class="secondary" data-action="detail" data-id="${esc(id)}">Go back</button>
      <button type="submit" class="danger">Cancel session</button>
    </div></form>`);
}
function feedback(message) {
  if (modal.open) $('.feedback').textContent = message;
  else toast(message);
}
async function copy(value) {
  const current = dialogId;
  try {
    await navigator.clipboard.writeText(value);
    if (current !== dialogId) return;
    feedback('Copied to clipboard');
  } catch {
    if (current !== dialogId) return;
    // The operator may have blocked the Clipboard API.
    if (!modal.open) return toast('Clipboard unavailable. Select the text to copy it.');
    const box = $('.feedback');
    box.textContent = 'Clipboard unavailable. Copy the selected text manually.';
    const input = document.createElement('input');
    input.type = 'text';
    input.readOnly = true;
    input.value = value;
    input.setAttribute('aria-label','Copy text manually');
    box.append(input);
    input.select();
  }
}
async function submitDialog(form) {
  const busy = form.querySelector('[type=submit]');
  if (busy.disabled) return;
  const current = dialogId;
  busy.disabled = true;
  $('.modal-body .error').textContent = '';
  try {
    const body = Object.fromEntries(new FormData(form));
    switch (form.id) {
      case 'new-session': {
        const payload = JSON.stringify(body);
        if (form.dataset.payload !== payload) {
          form.dataset.payload = payload;
          form.dataset.key = crypto.randomUUID();
        }
        const data = await request('/v1/verifications', {body, createKey: form.dataset.key});
        if (me && page === 'sessions') loadSessions();
        if (current === dialogId) loadDetail(data.id);
        break;
      }
      case 'cancel-session': {
        const id = form.dataset.id;
        await request(`/v1/verifications/${encodeURIComponent(id)}/cancel`, {body:{}});
        if (current === dialogId) loadDetail(id);
        break;
      }
      case 'new-workspace':
      case 'key-form': {
        const create = form.id === 'new-workspace';
        if (create) {
          body.name = body.name.trim();
          if (!body.name) throw new Error('Enter a workspace name.');
        }
        const url = create ? '/admin/workspaces' : `/admin/workspaces/${encodeURIComponent(workspace.id)}/rotate`;
        const data = await request(url, {body});
        if (current === dialogId) showKey(data);
        break;
      }
    }
  } catch (error) {
    if (current === dialogId) $('.modal-body .error').textContent = error.message;
  } finally {busy.disabled = false;}
}
const busyDialog = () => !!modal.querySelector('form:not(#review-panel form) [type=submit]:disabled');
modal.addEventListener('submit', event => {
  if (event.target.closest('#review-panel')) return;
  event.preventDefault();
  submitDialog(event.target);
});
modal.addEventListener('cancel', event => {
  event.preventDefault();
  if (!busyDialog()) closeDialog();
});
modal.addEventListener('click', event => {
  if (event.target !== modal || secret || busyDialog()) return;
  const {left, top, right, bottom} = modal.getBoundingClientRect();
  if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) closeDialog();
});
$('#login-form').addEventListener('submit', async event => {
  event.preventDefault();
  const submit = $('#login-form [type=submit]');
  if (submit.disabled) return;
  $('#login-form .error').textContent = '';
  submit.disabled = true;
  try {
    await request('/admin/login', {body:{password:$('#password').value}});
    $('#password').value = '';
    setPasswordVisible(false);
    await start();
  } catch (error) {
    $('#login-form .error').textContent = error.message;
    $('#password').focus();
  } finally {submit.disabled = false;}
});
workspaceSelect.addEventListener('change', () => {setWorkspace(workspaceSelect.value); renderPage();});
document.addEventListener('click', async event => {
  if (event.target.closest('#review-panel')) return;
  if (!event.target.closest('#rail') || event.target.closest('nav a')) menu(false);
  const el = event.target.closest('[data-action]');
  if (!el || el.disabled || busyDialog()) return;
  try {
    switch (el.dataset.action) {
      case 'show-password': setPasswordVisible($('#password').type === 'password'); break;
      case 'logout':
        await request('/admin/logout',{body:{}});
        signIn();
        break;
      case 'menu': menu(!$('#rail').classList.contains('open')); break;
      case 'new-session': newSession(); break;
      case 'demo-password': menu(false); await demoPassword(); break;
      case 'issue-demo': case 'revoke-demo':
        el.disabled = true;
        try { await demoPassword(el.dataset.action === 'issue-demo' ? 'issue' : 'revoke'); }
        finally { el.disabled = false; }
        break;
      case 'new-workspace': newWorkspace(); break;
      case 'refresh': loadSessions(true); break;
      case 'clear': $('#query').value = $('#status-filter').value = ''; renderRows(); break;
      case 'detail': loadDetail(el.dataset.id); break;
      case 'confirm-cancel': confirmCancel(); break;
      case 'review':
        $('#review-panel')?.focus({preventScroll:true});
        $('#review-panel')?.scrollIntoView({block:'start'});
        break;
      case 'switch': setWorkspace(el.dataset.id); navigate('sessions'); break;
      case 'key': keyConfirmation(); break;
      case 'copy-key': copy(secret); break;
      case 'copy-link': copy(detail.verification_url); break;
      case 'copy': copy(document.getElementById(el.dataset.target).textContent); break;
      case 'reveal': {
        const reveal = $('#secret').textContent !== secret;
        $('#secret').textContent = reveal ? secret : '••••••••••••••••••••••••';
        el.innerHTML = icon(reveal ? 'hide' : 'eye');
        const label = secret.startsWith('acw_test_') ? 'API key' : 'demo password';
        el.setAttribute('aria-label', (reveal ? 'Hide ' : 'Show ') + label);
        $('.feedback').replaceChildren();
        break;
      }
      case 'close': closeDialog(); break;
    }
  } catch (error) {feedback(error.message);}
});
$('.skip').addEventListener('click', event => {event.preventDefault(); main.focus();});
window.addEventListener('hashchange', renderPage);
window.addEventListener('acw-case-changed', () => { if (me && page==='sessions') loadSessions(); });
window.addEventListener('pageshow', event => {if (event.persisted) location.reload();});
document.addEventListener('keydown', event => {if (event.key === 'Escape') menu(false);});
let lastSync = Date.now();
async function poll(force = false) {
  clearExpiredClaims();
  if (polling || document.hidden || !me || page !== 'sessions') return;
  polling = true;
  try {
    if (detail?.status === 'pending') await loadDetail(detail.id, false);
    else if (!modal.open && sessions && (force || Date.now() - lastSync >= 12000)) {
      lastSync = Date.now();
      await loadSessions();
    }
  } finally {polling = false;}
}
document.addEventListener('visibilitychange', () => poll(true));
setInterval(poll, 3000);
start().catch(error => {
  if ($('#login').hidden) signIn(error.message);
});
