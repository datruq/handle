const role = location.pathname === '/client' ? 'client' : 'broker';
const broker = role === 'broker';
const el = id => document.getElementById(id);
const brl = new Intl.NumberFormat('en-BR', { style: 'currency', currency: 'BRL' });
const money = value => brl.format(value / 100);
const date = value => value ? new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' }).format(new Date(value)) : '—';
const safe = value => String(value ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const fold = value => String(value).normalize('NFD').replace(/\p{Diacritic}/gu, '').toLowerCase();
const titles = {
  request: 'Extension requested', approved: 'Extension approved', declined: 'Extension declined',
  message: 'Message', followup: 'Insurer follow-up', handoff: 'Ownership changed',
  receipt: 'Receipt received', receipt_confirmed: 'Payment confirmed with insurer',
  receipt_partial: 'Partial payment', receipt_wrong: 'Wrong installment',
  slip_request: 'New payment slip requested', slip_ready: 'New payment slip available',
};
const options = {
  message: 'Add a message', request: 'Request an extension', receipt: 'Submit a receipt',
  slip_request: 'Request a new payment slip', followup: 'Log insurer follow-up',
  approved: 'Record insurer approval', declined: 'Record insurer decline',
  handoff: 'Transfer ownership', receipt_confirmed: 'Confirm payment with insurer',
  receipt_partial: 'Flag partial payment', receipt_wrong: 'Flag wrong installment', slip_ready: 'Provide new payment slip',
};

let state, selected, page = 1;
const pageSize = 12;

async function api(path = '', data) {
  const response = await fetch('/api/' + role + path, data === undefined ? {} : {
    method: 'POST',
    headers: data instanceof File ? undefined : { 'Content-Type': 'application/json' },
    body: data instanceof File ? data : JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error);
  return result;
}

function announce(text) {
  el('alert').textContent = text;
  el('alert').hidden = !text;
}

async function apply(path, payload, message) {
  try {
    state = await api(path, payload);
    announce(message);
    render();
    return true;
  } catch (error) {
    announce(error.message);
    return false;
  }
}

function reviewItems(rows, type) {
  return rows.slice(0, 250).map(row => {
    const changes = (row.changes || []).map(change => {
      if (typeof change === 'string') return change;
      const format = change.field === 'amount' ? money : change.field === 'due' ? date : String;
      return change.label + ' from ' + format(change.before) + ' to ' + format(change.after);
    });
    const descriptor = {
      held: (row.issues || []).join(' '),
      missing: 'Previously open and overdue. Verify with the insurer.',
      changed: changes.join(' · '),
    }[type];
    const location = type === 'held' ? ' · Row ' + row.sourceRow : '';
    return '<li><strong>' + safe(row.policy || 'Unidentified installment') + ' · ' + safe(row.installment ?? '—') +
      '</strong><span>' + safe(row.groupName) + safe(location) + '</span><p>' + safe(descriptor) + '</p></li>';
  }).join('');
}

function detailList(label, rows, type) {
  if (!rows.length) return '<p class="empty">' + label + ' · 0</p>';
  const limit = rows.length > 250 ? '<p class="empty">Showing the first 250 entries.</p>' : '';
  return '<details><summary>' + label + ' <span>' + rows.length + '</span></summary>' + limit +
    '<ul class="review-list">' + reviewItems(rows, type) + '</ul></details>';
}

function dueWindow(row) {
  if (row.status !== 'Open' || row.underReview || row.amount <= 0) return null;
  const cut = new Date(state.today);
  cut.setUTCDate(cut.getUTCDate() + 30);
  if (row.due < state.today) return 'overdue';
  return row.due <= cut.toISOString().slice(0, 10) ? 'upcoming' : null;
}

const openCredit = row => row.amount < 0 && row.status === 'Open' && !row.underReview;
const underReview = row => row.underReview ||
  (row.status === 'Open' && state.cases[row.key]?.receipt === 'receipt');

function totals() {
  const overdue = state.rows.filter(row => dueWindow(row) === 'overdue');
  const upcoming = state.rows.filter(row => dueWindow(row) === 'upcoming');
  const credits = state.rows.filter(openCredit);
  const aggregate = rows => rows.reduce((sum, row) => sum + row.amount, 0);
  return [
    ['Overdue', money(aggregate(overdue)), overdue.length + ' open installments'],
    ['Due in the next 30 days', money(aggregate(upcoming)), upcoming.length + ' open installments'],
    ['Credits', money(-aggregate(credits)), credits.length + ' refund entries'],
  ].map(([label, amount, note]) => '<article><span>' + label + '</span><strong>' + safe(amount) +
    '</strong><small>' + note + '</small></article>').join('');
}

function digest() {
  const items = state.rows.flatMap(row => {
    const item = state.cases[row.key];
    const labels = [];
    if (item?.receipt === 'receipt') labels.push('Receipt awaiting verification');
    if (item?.slip === 'slip_request') labels.push('New payment slip requested');
    if (item?.attention) labels.push(item.attention);
    if (row.status === 'Open' && !row.underReview && row.amount > 0 && row.due === state.today) labels.push('Due today');
    if (!labels.length) return [];
    return '<li><button class="row-link" data-key="' + safe(row.key) + '">' + safe(row.policy) + '</button>' +
      ' · ' + safe(row.company) + ' · ' + safe(labels.join(', ')) +
      (item?.owner ? ' · Owner: ' + safe(item.owner) : '') + '</li>';
  });
  return '<details class="digest"><summary>8 a.m. team digest preview</summary><p>' + safe(date(state.today)) +
    ' · Brasília time · Preview only</p>' + (items.length ? '<ul>' + items.join('') + '</ul>' :
      '<p>No receipts, payment-slip requests, or installments requiring attention today.</p>') + '</details>';
}

function render() {
  el('role-label').textContent = broker ? 'Meridian Insurance Brokers' : 'Client portal · Grupo Atlântica';
  el('snapshot').textContent = state.published ? 'Published workbook · ' + date(state.published) : 'Awaiting the first published workbook';
  const review = el('review');
  if (broker && (state.staged || state.review)) {
    const staged = state.staged;
    const data = staged || state.review;
    const heading = staged ? 'Review workbook before publishing' : 'Published workbook exceptions';
    const subtitle = staged ? date(staged.date) + ' · ' + data.valid + ' accepted installment rows across all groups' :
      'Items requiring insurer or workbook verification';
    review.innerHTML = '<section class="review"><header class="section-head"><div><h2>' + heading + '</h2><p>' +
      safe(subtitle) + '</p></div>' + (staged ? '<button class="primary" id="publish">Publish update</button>' : '') +
      '</header>' + (staged ? detailList('Changed or new installments', data.changed, 'changed') : '') +
      detailList('Held back', data.held, 'held') + detailList('Missing overdue installments', data.missing, 'missing') + '</section>';
    const button = el('publish');
    if (button) button.onclick = async () => {
      button.disabled = true;
      if (!await apply('/publish', {}, 'Workbook published. Existing installment conversations were retained.')) button.disabled = false;
    };
  } else {
    review.innerHTML = '';
  }
  el('metrics').innerHTML = totals();
  el('digest').innerHTML = broker ? digest() : '';
  renderRows();
}

function renderRows() {
  const term = fold(el('search').value.trim());
  const wanted = el('status').value;
  const ordered = [...state.rows].sort((a, b) => {
    const focus = row => Number(Boolean(state.cases[row.key]));
    return focus(b) - focus(a) || a.due.localeCompare(b.due) || a.policy.localeCompare(b.policy);
  });
  const filters = {
    overdue: row => dueWindow(row) === 'overdue',
    upcoming: row => dueWindow(row) === 'upcoming',
    pending: row => row.status === 'Open' && state.cases[row.key]?.pending,
    credits: openCredit, review: underReview,
  };
  const matching = ordered.filter(row => {
    const matchesStatus = !wanted || (filters[wanted] ? filters[wanted](row) : row.status === wanted);
    return matchesStatus && fold([row.policy, row.company, row.insurer, row.line, row.installment].join(' ')).includes(term);
  });
  const pages = Math.max(1, Math.ceil(matching.length / pageSize));
  page = Math.min(pages, page);
  el('ledger-count').textContent = matching.length + ' installments';
  el('page-label').textContent = page + ' of ' + pages;
  el('prev').disabled = page === 1;
  el('next').disabled = page === pages;
  const rows = matching.slice((page - 1) * pageSize, page * pageSize);
  el('rows').innerHTML = rows.map(row => {
    const item = state.cases[row.key];
    const status = row.underReview ? 'Under review' : underReview(row) ? 'Receipt under review' :
      row.amount < 0 ? 'Credit' : row.status;
    const detail = item?.attention || (item?.pending && row.status === 'Open' ? 'Extension pending' : '');
    return '<tr><td><button class="row-link" data-key="' + safe(row.key) + '">' + safe(row.policy) +
      '</button><small>' + safe(row.insurer) + ' · ' + (row.installment === 0 ? 'Single payment' : 'Installment ' + row.installment) +
      '</small></td><td>' + safe(row.company) + '<small>' + safe(row.line) + '</small></td><td>' +
      safe(date(row.due)) + '</td><td>' + safe(money(row.amount)) + '</td><td><span class="pill" data-status="' +
      safe(status) + '">' + safe(status) + '</span>' + (detail ? '<small class="attention">' + safe(detail) + '</small>' : '') + '</td></tr>';
  }).join('') || '<tr><td class="empty" colspan="5">No installments match these filters.</td></tr>';
}

function actions(row, item) {
  const allowed = ['message'];
  if (broker && item) allowed.push('handoff');
  if (row.status !== 'Open') return allowed;
  if (broker) {
    if (item?.pending) allowed.push('followup');
    if (item?.pending && !row.underReview) allowed.push('approved', 'declined');
    if (item?.receipt === 'receipt') allowed.push('receipt_confirmed', 'receipt_partial', 'receipt_wrong');
    if (item?.slip === 'slip_request') allowed.push('slip_ready');
  } else {
    if (!item?.pending && !row.underReview) allowed.push('request');
    if (item?.receipt !== 'receipt') allowed.push('receipt');
    if (item?.slip !== 'slip_request') allowed.push('slip_request');
  }
  return allowed;
}

function extensionHandoff(item) {
  const handoff = item.extensionHandoff;
  if (!handoff?.escalateOn) return '';
  const next = {
    'Follow up today': 'Follow up with the insurer today.',
    'Escalate to Alex': 'Escalate to Alex today.',
  }[item.attention] || 'Check for an insurer response.';
  const entries = [
    ['Why the client requested it', handoff.reason || 'Client reason is unrecorded. Check the client thread.'],
    ['What we asked the insurer', handoff.followup
      ? date(handoff.followup.on) + ' · ' + handoff.followup.text
      : 'Request details are unrecorded. Check the outgoing message or insurer portal.'],
    ['Next action', item.attention === 'Escalate to Alex' ? next :
      next + ' If still pending, escalate on ' + date(handoff.escalateOn) + '.'],
  ];
  return '<section aria-labelledby="handoff-title"><h3 id="handoff-title">Extension handoff</h3>' +
    '<dl class="handoff">' + entries.map(([label, value]) =>
      '<div><dt>' + safe(label) + '</dt><dd>' + safe(value) + '</dd></div>').join('') + '</dl></section>';
}

function assistantPanel(row) {
  if (!broker || !row.assistant) return '';
  const cargo = row.assistant === 'cargo'
    ? '<p class="assistant-sample"><strong>Sample client message</strong> ' + safe(state.assistantSample) + '</p>' : '';
  return '<section class="assistant" id="case-assistant" aria-labelledby="assistant-title">' +
    '<div class="assistant-heading"><h3 id="assistant-title">Case Assistant</h3><span class="agent-pill">Agent</span></div>' +
    '<p>Use mock case notes. Attachments stay out of the AI request.</p>' +
    cargo + '<div class="assistant-actions"><button type="button" data-assistant-action="brief">Brief me</button>' +
    '<button type="button" data-assistant-action="draft">Draft a client update</button>' +
    (cargo ? '<button type="button" data-assistant-action="cargo">Compare candidate installments</button>' : '') +
    '</div><p class="assistant-status" role="status" hidden></p><div class="assistant-result" hidden></div></section>';
}

async function runAssistant(panel, row, history, action) {
  const status = panel.querySelector('.assistant-status');
  const output = panel.querySelector('.assistant-result');
  const buttons = panel.querySelectorAll('[data-assistant-action]');
  buttons.forEach(button => { button.disabled = true; });
  panel.setAttribute('aria-busy', 'true');
  output.hidden = true;
  status.hidden = false;
  status.textContent = 'Preparing your response…';
  try {
    const response = await api('/assistant', { key: row.key, action });
    if (!panel.isConnected) return;
    const labels = {
      client_facts: 'What you can tell the client', next_action: 'Next action', verify: 'What still needs verification',
      message: 'Draft client update', comparison: 'Why the match is unresolved', clarifying_question: 'Question to ask',
    };
    const sources = new Map(response.evidence.map(source => [source.id, source]));
    const citation = source => {
      const event = history[source.event];
      const label = event ? titles[event.type] + ' · ' + date(event.on) : source.label;
      return '<button type="button" class="assistant-source" data-source="' + safe(source.id) + '">' +
        safe(label) + '</button>';
    };
    output.innerHTML = '<p class="assistant-review">AI-generated · Review against the case before using.</p>' +
      (action === 'cargo' ? '<h4>Candidate installments</h4><div class="assistant-sources">' +
        response.evidence.map(citation).join('') + '</div>' : '') +
      response.sections.map(section => '<div class="assistant-section"><h4>' + safe(labels[section.id]) + '</h4><p>' +
        safe(section.text) + '</p><div class="assistant-sources">' +
        section.sources.map(id => citation(sources.get(id))).join('') + '</div></div>').join('');
    output.onclick = event => {
      const button = event.target.closest('[data-source]');
      if (!button) return;
      const source = sources.get(button.dataset.source);
      if (source.caseKey && source.caseKey !== row.key) {
        openCase(source.caseKey);
        return;
      }
      const target = source.event === undefined ? el('case-ledger-source') : el('case-event-' + source.event);
      target?.focus();
    };
    output.hidden = false;
    status.textContent = response.remaining + ' shared demo requests left.';
  } catch (error) {
    if (panel.isConnected) status.textContent = error.message;
  } finally {
    buttons.forEach(button => { button.disabled = false; });
    panel.removeAttribute('aria-busy');
  }
}

function openCase(key) {
  selected = key;
  const row = state.rows.find(entry => entry.key === key);
  if (!row) return;
  const item = state.cases[key] || {};
  const history = item.history || [];
  const owner = item.owner || 'Júlia Martins';
  const protocol = item.extensionHandoff?.protocol;
  const pending = item.pending ? '<strong>' + safe(date(item.pending)) + '</strong><small>Awaiting insurer decision</small>' :
    '<strong>None pending</strong>';
  el('case-content').innerHTML = '<div class="case-head"><div><p class="eyebrow">' + safe(row.insurer) +
    '</p><h2 id="case-title">' + safe(row.policy) + '</h2><p>' + safe(row.company) +
    ' · ' + (row.installment === 0 ? 'Single payment' : 'Installment ' + row.installment) +
    ' · ' + safe(money(row.amount)) + ' · ' + safe(row.status) +
    '</p></div><button id="close-case" aria-label="Close case">Close</button></div>' +
    (row.underReview ? '<p class="notice">Under review · Showing the last published installment values.</p>' : '') +
    (broker ? '<p class="owner">Owner: ' + safe(owner) +
     (item.attention ? ' · <strong>' + safe(item.attention) + '</strong>' : '') + '</p>' : '') +
    '<div class="case-summary" id="case-ledger-source" tabindex="-1"><div><span>Approved due date</span><strong>' + safe(date(row.due)) +
    '</strong>' + (protocol ? '<small>Protocol ' + safe(protocol) + '</small>' : '') +
    '</div><div><span>Requested date</span>' + pending + '</div><div><span>Documented approvals</span><strong>' +
    (item.approvals || 0) + '</strong><small>Total extension history requires insurer confirmation</small></div></div>' +
    (broker ? extensionHandoff(item) : '') +
    assistantPanel(row) +
    '<h3>Installment history</h3><ol class="timeline">' + (history.length ? history.map((event, index) =>
      '<li id="case-event-' + index + '" tabindex="-1"><div><strong>' + safe(titles[event.type]) + '</strong><small>' +
      safe(event.by) + ' · ' + safe(date(event.on)) +
      '</small></div>' + (event.date ? '<p>' + safe(date(event.date)) + '</p>' : '') +
      (event.text ? '<p>' + safe(event.text) + '</p>' : '') + (event.protocol ? '<small>Protocol ' + safe(event.protocol) +
       '</small>' : '') + (event.attachment ? '<a download="' + safe(event.filename) + '" href="' +
       safe(event.attachment) + '">Download PDF</a>' : '') + '</li>').join('') :
      '<li class="empty">No activity yet.</li>') + '</ol>' +
    '<form id="case-form"><label>Action<select id="case-action">' + actions(row, item).map(option =>
      '<option value="' + option + '">' + options[option] + '</option>').join('') +
    '</select></label><label id="date-field" hidden>Extension date <input id="case-date" type="date"></label>' +
    '<label id="protocol-field" hidden>Insurer protocol <input id="protocol" maxlength="200"></label>' +
    '<label id="pdf-field" hidden>PDF attachment <input id="case-pdf" type="file" accept="application/pdf,.pdf"></label>' +
    (broker ? '<label id="owner-field" hidden>New owner <select id="case-owner"><option value="">Choose a broker</option>' +
      state.brokerOwners.filter(name => name !== owner).map(name =>
        '<option value="' + safe(name) + '">' + safe(name) + '</option>').join('') + '</select></label>' : '') +
    '<label id="text-field"><span id="case-text-label">Details</span> <textarea id="case-text" rows="2" maxlength="2000"></textarea></label>' +
    '<p id="case-error" role="alert" class="case-error"></p><button class="primary" id="save-case" type="submit">Save activity</button></form>';
  const dialog = el('case-dialog');
  if (!dialog.open) dialog.showModal();
  el('close-case').onclick = () => dialog.close();
  el('case-action').onchange = syncFields;
  el('case-form').onsubmit = saveCase;
  const assistant = el('case-assistant');
  if (assistant) assistant.onclick = event => {
    const button = event.target.closest('[data-assistant-action]');
    if (button && !button.disabled) runAssistant(assistant, row, history, button.dataset.assistantAction);
  };
  syncFields();
}

function syncFields() {
  const action = el('case-action').value;
  el('date-field').hidden = !['request', 'approved'].includes(action);
  el('protocol-field').hidden = !['approved', 'declined'].includes(action);
  el('pdf-field').hidden = !['receipt', 'slip_ready'].includes(action);
  if (broker) {
    el('owner-field').hidden = action !== 'handoff';
    el('case-owner').required = action === 'handoff';
  }
  el('text-field').hidden = action === 'handoff';
  el('case-text').required = action === 'followup';
  el('case-text-label').textContent = {
    followup: 'What did you ask the insurer?',
    request: 'Why are you requesting an extension?',
  }[action] || 'Details';
}

async function saveCase(event) {
  event.preventDefault();
  const button = el('save-case');
  button.disabled = true;
  try {
    const action = el('case-action').value;
    const file = el('case-pdf').files[0];
    const payload = { key: selected, action, text: el('case-text').value, date: el('case-date').value, protocol: el('protocol').value };
    if (action === 'handoff') payload.owner = el('case-owner').value;
    if (['receipt', 'slip_ready'].includes(action)) {
      if (!file || file.size > 2_000_000) throw new Error('Select a PDF under 2 MB.');
      payload.pdf = await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result.split(',')[1]);
        reader.onerror = () => reject(new Error('The PDF could not be read.'));
        reader.readAsDataURL(file);
      });
    }
    state = await api('/case', payload);
    render();
    openCase(selected);
    el('case-error').textContent = 'Activity saved.';
  } catch (error) {
    el('case-error').textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

el(role + '-link').setAttribute('aria-current', 'page');
el('upload-control').hidden = !broker;
el('upload').onchange = async event => {
  const file = event.target.files[0];
  if (file) await apply('/upload', file, 'Workbook staged. Review the changes before publishing.');
  event.target.value = '';
};
function openSelectedRow(event) {
  const button = event.target.closest('[data-key]');
  if (button) openCase(button.dataset.key);
}
el('rows').onclick = openSelectedRow;
el('digest').onclick = openSelectedRow;
el('search').oninput = el('status').onchange = () => { page = 1; if (state) renderRows(); };
el('prev').onclick = () => { page--; renderRows(); };
el('next').onclick = () => { page++; renderRows(); };
api().then(result => { state = result; render(); }).catch(error => announce(error.message));
