'use strict';

const byId = id => document.getElementById(id);
const scenarioSelect = byId('scenario-select');
const workflowSelect = byId('workflow-select');
const editor = byId('scenario-json');
let examples = [];
let currentReport = null;
let currentArchive = null;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function clearResults(message = '') {
  currentReport = null;
  currentArchive = null;
  byId('results').hidden = true;
  byId('result-cards').replaceChildren();
  byId('run-status').textContent = message;
  byId('error').hidden = true;
}

function setWorkflows(domain) {
  const example = examples.find(item => item.id === domain);
  if (!example || workflowSelect.dataset.domain === domain) return;
  workflowSelect.replaceChildren(new Option('All workflows', 'all'));
  for (const name of example.workflows) workflowSelect.add(new Option(name, name));
  workflowSelect.dataset.domain = domain;
}

function loadExample() {
  const example = examples.find(item => item.id === scenarioSelect.value);
  editor.value = JSON.stringify(example.scenario, null, 2);
  setWorkflows(example.id);
  byId('case-description').textContent = example.id === 'orders'
    ? 'Cancel the Desk lamp. Keep the Notebook and USB cable active.'
    : 'Resume an evaluation twice. Keep one result per sample, with the original dataset and model.';
  clearResults();
}

function keyOf(record, keys) { return JSON.stringify(keys.map(key => record[key])); }

function resultCard(result) {
  const card = element('article', undefined, 'result-card');
  card.append(element('h3', result.workflow));
  card.append(element('span', result.passed ? 'PASS' : 'FAIL', `state${result.passed ? '' : ' failed'}`));
  card.append(element('p', result.replies.length ? result.replies.at(-1) : 'No reply', 'reply'));
  card.append(element('p', `Reply check: ${result.reply_passed ? 'PASS' : 'FAIL'} / ${result.repeat} execution${result.repeat === 1 ? '' : 's'}`, 'small'));
  const keys = result.domain === 'orders' ? ['order_id', 'item_id'] : ['dataset_id', 'model_id', 'sample_id'];
  const valueField = result.domain === 'orders' ? 'status' : 'result';
  const expected = new Map(result.expected.map(row => [keyOf(row, keys), row]));
  const actual = new Map();
  for (const row of result.after) {
    const key = keyOf(row, keys);
    if (!actual.has(key)) actual.set(key, []);
    actual.get(key).push(row);
  }
  const table = element('table');
  const head = element('thead');
  const heading = element('tr');
  for (const label of ['Record', 'Expected', 'Saved']) heading.append(element('th', label));
  head.append(heading);
  table.append(head);
  const body = element('tbody');
  for (const identity of [...new Set([...expected.keys(), ...actual.keys()])].sort()) {
    const wanted = expected.get(identity);
    const saved = actual.get(identity) || [];
    const record = wanted || saved[0];
    const matches = wanted && saved.length === 1 && Object.keys(wanted).every(key => wanted[key] === saved[0][key]);
    const row = element('tr', undefined, matches ? undefined : 'changed');
    const label = element('td', record[keys.at(-1)]);
    label.append(element('small', record.name || keys.slice(0, -1).map(key => record[key]).join(' / ')));
    row.append(label, element('td', wanted ? wanted[valueField] : 'absent'));
    const value = element('td', saved.length ? saved.map(item => item[valueField]).join(', ') : 'missing');
    if (saved.length > 1) value.append(element('small', `${saved.length} records`));
    row.append(value);
    body.append(row);
  }
  table.append(body);
  const wrapper = element('div', undefined, 'table-wrap');
  wrapper.append(table);
  card.append(wrapper);
  const findings = element('ul', undefined, 'failures');
  for (const failure of result.failures) {
    const item = element('li');
    item.append(element('code', `${Object.values(failure.key).join('/')}.${failure.field}`), element('br'));
    item.append(document.createTextNode(`Expected ${JSON.stringify(failure.expected)}; saved ${JSON.stringify(failure.actual)}.`));
    findings.append(item);
  }
  if (result.error) findings.append(element('li', result.error));
  if (findings.children.length) card.append(findings);
  else card.append(element('p', 'Saved records match the expected result.', 'small'));
  const details = element('details');
  details.append(element('summary', 'View complete records'));
  details.append(element('pre', JSON.stringify({before: result.before, expected: result.expected, saved: result.after}, null, 2)));
  card.append(details);
  return card;
}

function showResults(payload) {
  currentReport = payload.report;
  currentArchive = payload.archive_base64;
  const results = payload.report.results;
  const passed = results.filter(result => result.passed).length;
  byId('result-summary').textContent = `${passed} passed / ${results.length - passed} failed`;
  byId('result-cards').replaceChildren(...results.map(resultCard));
  byId('results').hidden = false;
  byId('run-status').textContent = 'Run complete. Results are shown below.';
}

function download(content, filename, type) {
  const url = URL.createObjectURL(new Blob([content], {type}));
  const link = element('a');
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

byId('download-json').addEventListener('click', () => {
  if (currentReport) download(JSON.stringify(currentReport, null, 2), 'report.json', 'application/json');
});
byId('download-archive').addEventListener('click', () => {
  if (currentArchive) download(Uint8Array.from(atob(currentArchive), character => character.charCodeAt(0)), 'agent-rehearsal-run.zip', 'application/zip');
});
scenarioSelect.addEventListener('change', loadExample);
workflowSelect.addEventListener('change', () => clearResults('Workflow changed. Run checks to update the results.'));
byId('reset-button').addEventListener('click', loadExample);
editor.addEventListener('input', () => {
  clearResults('Case changed. Run checks to update the results.');
  byId('case-description').textContent = 'Using the edited JSON case below.';
  try { setWorkflows(JSON.parse(editor.value).domain); } catch { /* Show parse errors on submit. */ }
});

byId('case-form').addEventListener('submit', async event => {
  event.preventDefault();
  clearResults();
  const runButton = byId('run-button');
  const controls = [runButton, scenarioSelect, workflowSelect, editor, byId('reset-button')];
  try {
    let scenario;
    try { scenario = JSON.parse(editor.value); } catch { throw new Error('The scenario is not valid JSON. Check the editor and try again.'); }
    const example = examples.find(item => item.id === scenario.domain);
    if (!example) throw new Error('The domain must be orders or research.');
    const workflows = workflowSelect.value === 'all' ? example.workflows : [workflowSelect.value];
    controls.forEach(control => { control.disabled = true; });
    runButton.textContent = 'Running…';
    byId('run-status').textContent = 'Running workflows and checking saved records…';
    const response = await fetch('/api/run', {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({scenario, workflows}), signal: AbortSignal.timeout(20000),
    });
    let payload;
    try { payload = await response.json(); } catch { throw new Error('The server is unavailable. Try again shortly.'); }
    if (!response.ok) throw new Error(payload.error || 'The server could not run this case.');
    showResults(payload);
  } catch (error) {
    byId('run-status').textContent = '';
    byId('error').textContent = error.name === 'TimeoutError' ? 'The request timed out. Try again or run this case locally.' : error.message;
    byId('error').hidden = false;
  } finally {
    controls.forEach(control => { control.disabled = false; });
    runButton.textContent = 'Run checks';
  }
});

async function initialize() {
  try {
    const response = await fetch('/api/run');
    if (!response.ok) throw new Error('Could not load the scenarios. Reload the page to try again.');
    examples = (await response.json()).scenarios;
    scenarioSelect.replaceChildren(...examples.map(item => new Option(item.scenario.name, item.id)));
    loadExample();
    scenarioSelect.disabled = false;
    workflowSelect.disabled = false;
    byId('run-button').disabled = false;
  } catch {
    byId('case-description').textContent = 'The runner is unavailable. Reload the page to try again.';
  }
}
initialize();
