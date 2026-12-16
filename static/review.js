(() => {
  'use strict';
  const checks = {sanctions: 'Sanctions', pep: 'PEP status', ownership: 'Beneficial ownership', purpose: 'Business purpose'};
  const labels = {
    pending: 'Pending', complete: 'Reviewed', flagged: 'Flagged',
    unrated: 'Unrated', standard: 'Standard', elevated: 'Elevated',
    needs_review: 'Needs review', approved: 'Test approved', rejected: 'Test rejected',
    running: 'Screening in progress', no_hit: 'No candidate at the selected threshold',
    candidate: 'Possible match · manual investigation required', error: 'Screening failed · create a new test to retry'
  };
  function add(tag, parent, text, className) {
    const node = document.createElement(tag);
    if (text) node.textContent = text;
    if (className) node.className = className;
    parent.append(node);
    return node;
  }
  function select(parent, name, title, choices, current) {
    const label = add('label', parent, title, 'rv-field');
    const el = add('select', label);
    el.name = name;
    choices.forEach(key => el.add(new Option(labels[key], key, false, current === key)));
    return el;
  }
  window.mountAcwReview = (node, session, workspaceId) => {
    const path = '/v1/verifications/' + encodeURIComponent(session.id) + '/review';
    const deadline = Date.parse(session.result?.available_until || '');
    const headers = {'X-Workspace-Id': workspaceId, 'Content-Type': 'application/json'};
    const section = add('section', node, '', 'subsection');
    const heading = add('div', section, '', 'rv-heading');
    add('h3', heading, 'KYC review');
    const badge = add('span', heading, 'Test only', 'rv-badge');
    const body = add('div', section, 'Loading review…');
    const notice = add('div', section, '', 'rv-notice');
    notice.role = 'status';
    let busy = false, expiryTimer;
    async function request(data = null, endpoint = '', draft = null) {
      if (busy) return;
      busy = true;
      notice.textContent = data ? 'Saving…' : '';
      const fields = body.querySelector('fieldset');
      if (fields) fields.disabled = true;
      try {
        const response = await fetch(path + endpoint, {method: data ? 'POST' : 'GET',
          headers, body: data ? JSON.stringify(data) : null, credentials: 'same-origin', cache: 'no-store'});
        const result = await response.json();
        if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Reopen this session to retry.');
        if (!node.isConnected) return;
        render(result, draft);
        if (data) window.dispatchEvent(new Event("acw-case-changed"));
        notice.textContent = data ? (endpoint ? 'Screening result recorded.' : 'Review saved.') : '';
      } catch (error) {
        if (!data) body.replaceChildren();
        notice.textContent = error.message || 'Review unavailable. Reopen this session.';
      } finally {
        if (fields) fields.disabled = false;
        busy = false;
      }
    }
    function render(state, draft) {
      body.replaceChildren();
      clearTimeout(expiryTimer);
      const current = draft || state.latest || {};
      const locked = state.decision !== 'needs_review';
      badge.textContent = locked ? labels[state.decision] : 'Test only · Needs review';
      const provider = state.screening === 'not_run'
        ? (state.screening_enabled ? 'OpenSanctions screening required for test approval.' : 'Manual test only. No external screening configured.')
        : 'OpenSanctions · ' + labels[state.screening];
      add('p', body, provider, 'rv-description');
      if (locked) {
        add('p', body, 'This decision closes the test case. It does not authorize customer onboarding.', 'rv-description');
      } else {
        const form = add('form', body);
        const box = add('fieldset', form);
        const grid = add('div', box, '', 'rv-grid');
        for (const [name, title] of Object.entries(checks)) {
          select(grid, name, title, ['pending','complete','flagged'], current[name]);
        }
        select(grid, 'risk', 'Risk level', ['unrated','standard','elevated'], current.risk);
        const decision = select(grid, 'decision', 'Decision', ['needs_review','approved','rejected'], 'needs_review');
        const reason = add('p', box, '', 'rv-description');
        const save = add('button', box, 'Save review', 'primary');
        save.type = 'submit';
        const values = () => Object.fromEntries(new FormData(form));
        let send, confirm;
        if (state.screening_enabled && state.screening === 'not_run' && state.evidence_available) {
          const disclosure = add('label', box, '', 'rv-confirm');
          confirm = add('input', disclosure);
          confirm.type = 'checkbox';
          add('span', disclosure, 'I confirm these are synthetic data. Send the test name and birth date to OpenSanctions. API charges may apply.');
          send = add('button', box, 'Run external screening', 'secondary');
          send.type = 'button';
          send.onclick = () => request({revision: state.revision, send_test_data: true}, '/screen', values());
        }
        function update() {
          const expired = !state.evidence_available || Date.now() >= deadline;
          const fields = values();
          if (send) send.disabled = !confirm.checked || expired;
          let block = '';
          if (state.flagged || fields.risk === 'elevated' || Object.values(fields).includes('flagged'))
            block = 'Saving a flag or elevated risk blocks approval for this test.';
          else if (expired) block = 'Test attributes expired. Start a new session for approval.';
          else if (state.screening === 'error') block = 'External screening failed. Approval is blocked.';
          else if ((state.screening_enabled || state.screening !== 'not_run') && state.screening !== 'no_hit')
            block = 'Complete screening before test approval.';
          else if (Object.keys(checks).some(k => fields[k] !== 'complete') || fields.risk !== 'standard')
            block = 'Test approval needs all four checks reviewed and standard risk.';
          decision.options[1].disabled = !!block;
          if (block && decision.value === 'approved') decision.value = 'needs_review';
          reason.textContent = decision.value !== 'needs_review'
            ? 'Saving this decision will close the test case.' : block || 'Ready for an operator decision.';
          save.textContent = {needs_review: 'Save review', rejected: 'Reject test case', approved: 'Approve test case'}[decision.value];
        }
        form.onchange = update;
        form.onsubmit = event => {
          event.preventDefault();
          request({...values(), revision: state.revision});
        };
        update();
        if (state.evidence_available && deadline > Date.now()) {
          expiryTimer = setTimeout(() => { if (node.isConnected) update(); }, deadline - Date.now() + 40);
        }
      }
      if (!state.history.length) return;
      const details = add('details', body);
      add('summary', details, 'Review history (' + state.history.length + ')');
      for (const entry of [...state.history].reverse()) {
        const row = add('div', details, '', 'rv-entry');
        const stamp = new Date(entry.at).toLocaleString();
        add('div', row, stamp + ' · ' + labels[entry.screening || entry.decision]);
        if (entry.decision) {
          const summary = Object.entries(checks).map(([k, title]) => title + ' – ' + labels[entry[k]]);
          add('small', row, labels[entry.risk] + ' risk · ' + summary.join(' · '));
        }
      }
    }
    request();
  };
})();
