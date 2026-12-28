import {request} from './api.js';

const byId = id => document.getElementById(id);
const files = ['index.html', 'styles.css', 'app.js'];
const blank = () => Object.fromEntries(files.map(name => [name, '']));
const examples = {
  portfolio: 'Build a student portfolio with a bio, projects, contact and a working dark theme toggle.',
  festival: 'Build a college arts festival page with a schedule and filter buttons for different events.',
  flashcards: 'Build a study flashcards page with a reveal button, keyboard controls, and a next card action.'
};
const modelNotes = {
  Fast: 'One build call, with a repair if needed.',
  Balanced: 'Build, review and revise before saving.',
  Deep: 'Plan, review and recheck with extra calls when findings warrant them.'
};
const finalStates = new Set(['succeeded', 'failed', 'cancelled', 'interrupted']);
const modal = byId('modal');
const modalContent = byId('modal-content');
const state = {
  setup: {}, prefs: {}, projects: [], project: null, saved: blank(), draft: blank(), draftBase: null,
  selected: [], job: null, seq: 0, poll: null, preview: null, image: null, acting: false, launching: false,
  authenticated: false, connecting: false, navigation: 0, headDamaged: false
};

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function show(id, visible = true) { byId(id).hidden = !visible; }
function say(text) {
  byId('notice').textContent = text;
  show('notice', !!text);
}
function fail(error) {
  if (error.status === 401 && state.authenticated) {
    state.authenticated = false;
    show('auth');
    show('home', false);
    show('workspace', false);
    show('navigation', false);
    state.preview = null;
    resetFrame();
    if (modal.open) modal.close();
    clearTimeout(state.poll);
    byId('code').focus();
  }
  const area = modal.open ? byId('modal-error') : byId('error');
  area.textContent = error.message;
  area.hidden = false;
}
function action(fn) {
  return async event => {
    show('error', false);
    show('modal-error', false);
    try { await fn(event); } catch (error) { fail(error); }
  };
}
function on(id, event, fn) { byId(id).addEventListener(event, action(fn)); }
function button(text, fn, primary = false) {
  const node = el('button', text, primary ? 'primary' : undefined);
  node.type = 'button';
  node.addEventListener('click', action(fn));
  return node;
}
function dialog(title, content = []) {
  byId('modal-title').textContent = title;
  show('modal-error', false);
  modalContent.replaceChildren(...content);
  if (!modal.open) modal.showModal();
}
function verifyAction(title, text, label, fn) {
  dialog(title, [el('p', text), button(label, async () => { await fn(); if (modal.open) modal.close(); }, true)]);
}
const busy = () => state.job && !finalStates.has(state.job.status);
const dirty = () => files.some(name => state.draft[name] !== state.saved[name]);
const projectPath = () => '/projects/' + state.project.id;
const revisionPath = () => projectPath() + '/revisions/' + state.project.head_revision_id;
const draftKey = project => 'aiduo.draft.' + project;

function modelOptions(select, value) {
  select.replaceChildren(...(state.setup.models || []).map(model => new Option(model.name, model.name)));
  if ([...select.options].some(item => item.value === value)) select.value = value;
  if (!select.options.length) select.add(new Option('Install a local model', ''));
}
function modelReadiness() {
  const models = state.setup.models || [];
  const previousBuilder = byId('builder').value;
  const previousCritic = byId('critic').value;
  modelOptions(byId('builder'), previousBuilder || state.prefs.builder);
  const availableCritic = models.some(model => model.name === state.prefs.critic);
  modelOptions(byId('critic'), previousCritic || (availableCritic ? state.prefs.critic : byId('builder').value));
  byId('health').textContent = !state.setup.ollama ? 'Ollama disconnected' :
    !models.length ? 'No local model' : !state.setup.browser ? 'Chromium needed' : 'Local runtime detected';
  byId('role-hint').textContent = models.length && byId('builder').value === byId('critic').value ?
    'One-model mode uses the installed model in separate calls.' : '';
  controls();
}
function controls() {
  const locked = !!busy() || state.launching;
  const committed = Boolean(state.project?.head_revision_id);
  const ready = state.setup.ollama && state.setup.browser && byId('builder').value;
  byId('build').disabled = locked || state.headDamaged || !ready || !byId('prompt').value.trim();
  byId('build').textContent = committed ? 'Build changes' : 'Build website';
  for (const id of ['rename', 'delete', 'mode', 'builder', 'critic', 'open-preview', 'editor']) byId(id).disabled = locked;
  byId('open-preview').disabled = locked || !committed || state.headDamaged;
  byId('save').disabled = locked || !dirty() || state.headDamaged;
  byId('diff').disabled = !dirty();
  byId('discard-edit').disabled = locked || !dirty();
  byId('viewport').disabled = locked || state.acting;
  byId('stop').disabled = state.job?.status === 'cancelling';
  show('stop', !!busy());
  show('retry', !!state.job && ['failed', 'cancelled', 'interrupted'].includes(state.job.status));
  show('candidate-actions', !!state.job?.candidate_available);
  if (committed) byId('export').href = '/api/v1' + revisionPath() + '/export';
  else byId('export').removeAttribute('href');
  show('export', committed && !state.headDamaged);
  byId('mode-hint').textContent = modelNotes[byId('mode').value];
  const changed = files.filter(name => state.saved[name] !== state.draft[name]);
  byId('editor-status').textContent = changed.length
    ? 'Unsaved changes in ' + changed.join(', ') + (state.draftBase !== state.project?.head_revision_id ? '. The saved revision has changed.' : '.')
    : 'No unsaved changes.';
  for (const item of byId('file').options) item.textContent = changed.includes(item.value) ? item.value + ' •' : item.value;
}
function persistDraft() {
  if (!state.project) return;
  try {
    const key = draftKey(state.project.id);
    if (!dirty() && !byId('prompt').value) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, JSON.stringify({
      base: state.draftBase, files: dirty() ? state.draft : null, prompt: byId('prompt').value
    }));
  } catch {
    say('This browser could not retain the draft after a reload. Keep this tab open.');
  }
}
function priorDraft(project) {
  try { return JSON.parse(sessionStorage.getItem(draftKey(project))); }
  catch { return null; }
}
function editor() {
  byId('editor').value = state.draft[byId('file').value] ?? '';
  controls();
}
function validateView(report) {
  const output = byId('checks-status');
  output.dataset.status = report?.status || '';
  output.textContent = report ? 'Status: ' + report.status : 'Checks appear after a build or save.';
  const entries = (report?.checks || []).map(check => {
    const li = el('li', check.status.toUpperCase() + ' · ' + (check.path ? check.path + ' · ' : '') + check.message);
    li.dataset.status = check.status;
    return li;
  });
  for (const viewport of report?.viewports || []) {
    entries.push(el('li', `${viewport.width} × ${viewport.height} · ${viewport.visible ? 'Visible content' : 'No visible body text'} · ${Math.max(0, viewport.overflow)} px horizontal overflow`));
  }
  byId('checks-list').replaceChildren(...entries);
}
function tab(name) {
  for (const item of byId('tabs').querySelectorAll('button')) {
    item.setAttribute('aria-pressed', String(item.dataset.tab === name));
    show(item.dataset.tab, item.dataset.tab === name);
  }
}
async function settingsRefresh() {
  state.prefs = await request('/settings');
  document.documentElement.dataset.theme = state.prefs.theme;
  byId('mode').value = state.prefs.mode;
  state.setup = await request('/setup');
  modelReadiness();
}
async function init() {
  if (state.connecting) return;
  state.connecting = true;
  try {
    await request('/session');
    state.authenticated = true;
    show('auth', false);
    show('navigation');
    show('error', false);
    await settingsRefresh();
    if (state.project) await openProject(state.project.id);
    else if (state.prefs.last_project) {
      try { await openProject(state.prefs.last_project); }
      catch (error) { if (error.status !== 404) throw error; await home(); }
    } else await home();
    if (!state.setup.ollama || !state.setup.browser || !state.setup.models?.length) await openSettings();
  } catch (error) {
    if (error.status !== 401) fail(error);
    show('auth');
    byId('code').focus();
  } finally { state.connecting = false; }
}
async function home() {
  persistDraft();
  const nav = ++state.navigation;
  await closePreview();
  const projects = await request('/projects');
  if (nav !== state.navigation) return;
  state.projects = projects;
  show('home');
  show('workspace', false);
  renderProjects();
}
function renderProjects() {
  const query = byId('search-projects').value.trim().toLowerCase();
  const matches = state.projects.filter(project => project.title.toLowerCase().includes(query));
  byId('project-list').replaceChildren(...matches.map(project => {
    const node = button(project.title, () => openProject(project.id));
    node.append(el('small', new Date(project.updated_at).toLocaleDateString(), 'muted'));
    return node;
  }));
  if (!matches.length) byId('project-list').append(el('p', query ? 'No projects match this search.' : 'Create a portfolio, festival page, or a website of your own.', 'muted'));
}
async function openProject(id, prompt = null) {
  persistDraft();
  const nav = ++state.navigation;
  await closePreview();
  const project = await request('/projects/' + id);
  let entry = null;
  let damaged = null;
  if (project.head_revision_id) {
    try { entry = await request('/projects/' + id + '/revisions/' + project.head_revision_id); }
    catch (error) {
      if (error.status !== 409) throw error;
      damaged = error;
    }
  }
  const jobs = await request('/projects/' + id + '/jobs');
  if (nav !== state.navigation) return;
  const previous = priorDraft(id);
  state.project = project;
  state.headDamaged = !!damaged;
  state.job = null;
  state.seq = 0;
  clearTimeout(state.poll);
  state.selected = [];
  state.saved = entry ? Object.fromEntries(entry.files.map(file => [file.path, file.content])) : blank();
  state.draft = previous?.files ?? {...state.saved};
  state.draftBase = previous?.files ? previous.base : project.head_revision_id;
  byId('open-title').textContent = project.title;
  byId('prompt').value = prompt ?? previous?.prompt ?? '';
  byId('events').replaceChildren();
  byId('run-status').textContent = 'Ready when you are.';
  byId('revision-footer').textContent = damaged ? 'Saved revision needs recovery' : entry ? 'Saved ' + new Date(entry.created_at).toLocaleString() : 'No saved revision yet';
  validateView(entry?.validation);
  editor();
  renderSelected();
  resetFrame();
  show('home', false);
  show('workspace');
  tab('preview-pane');
  await request('/settings', 'PATCH', {last_project: id});
  if (nav !== state.navigation) return;
  if (damaged) fail(damaged);
  else if (jobs.length && jobs[0].status !== 'succeeded') await follow(jobs[0].id);
}
async function refreshHead(clearDraft) {
  const id = state.project.id;
  const current = await request(projectPath());
  if (state.project?.id !== id) return;
  const entry = await request('/projects/' + id + '/revisions/' + current.head_revision_id);
  if (state.project?.id !== id) return;
  const hadDraft = dirty();
  state.project = current;
  state.headDamaged = false;
  state.saved = Object.fromEntries(entry.files.map(file => [file.path, file.content]));
  if (clearDraft || !hadDraft) {
    state.draft = {...state.saved};
    state.draftBase = current.head_revision_id;
  }
  persistDraft();
  editor();
  validateView(entry.validation);
  resetFrame();
  byId('revision-footer').textContent = 'Saved ' + new Date(entry.created_at).toLocaleString();
}
function progress(job, events) {
  for (const item of events) {
    const li = el('li', item.message);
    byId('events').append(li);
  }
  const timeline = byId('events');
  timeline.scrollTop = timeline.scrollHeight;
  const end = finalStates.has(job.status) ? Date.parse(job.updated_at) : Date.now();
  const elapsed = Math.max(0, Math.round((end - Date.parse(job.created_at)) / 1000));
  const label = job.status[0].toUpperCase() + job.status.slice(1);
  const text = label + ' · ' + elapsed + ' s';
  if (byId('run-status').textContent !== text) byId('run-status').textContent = text;
}
async function startRun(path, payload, clearDraft = false, reopen = false) {
  if (state.launching || busy()) return;
  const previous = byId('run-status').textContent;
  const project = state.project.id;
  state.launching = true;
  byId('run-status').textContent = 'Submitting run…';
  controls();
  try {
    const run = await request(path, 'POST', payload);
    if (state.project?.id !== project) return;
    state.preview = null;
    resetFrame();
    state.launching = false;
    await follow(run.job_id, clearDraft, reopen);
  } catch (error) {
    if (state.project?.id === project) byId('run-status').textContent = previous;
    throw error;
  } finally {
    state.launching = false;
    controls();
  }
}
async function follow(id, clearDraft = false, reopen = false, historical = false) {
  clearTimeout(state.poll);
  state.seq = 0;
  state.job = {id, status: 'queued'};
  byId('events').replaceChildren();
  byId('run-status').textContent = 'Queued';
  controls();
  const poll = async () => {
    try {
      const job = await request('/jobs/' + id);
      const events = await request('/jobs/' + id + '/events?after=' + state.seq);
      if (state.job?.id !== id || state.project?.id !== job.project_id) return;
      state.job = job;
      if (events.length) state.seq = events.at(-1).seq;
      if (job.status === 'succeeded' && !historical && state.project.head_revision_id !== job.revision_id) {
        await refreshHead(clearDraft);
      }
      progress(job, events);
      controls();
      if (finalStates.has(job.status)) {
        validateView(job.validation);
        if (job.status === 'succeeded') {
          if (!historical) say('Revision saved and checked.');
          if (reopen) { tab('preview-pane'); await openPreview(); }
        } else if (job.error) {
          fail(job.error);
          if (job.validation?.checks?.length) tab('checks-pane');
        }
      } else {
        state.poll = setTimeout(poll, 550);
      }
    } catch (error) {
      fail(error);
      if (state.authenticated && state.job?.id === id && [0, 429, 500, 503].includes(error.status)) state.poll = setTimeout(poll, 1700);
    }
  };
  await poll();
}

function renderSelected() {
  byId('selected-skills').replaceChildren(...state.selected.map(row => el('span', row.name, 'chip')));
}
function skillMeta(row) {
  return el('p', `${row.source === 'bundled' ? 'Bundled' : 'Imported'} · ${row.version} · ${row.license} · ${row.enabled ? 'Enabled' : row.installed ? 'Disabled' : 'Available'}`, 'muted');
}
async function skillCatalog(kind = 'catalog') {
  const rows = kind === 'recommend'
    ? await request('/skills/recommend', 'POST', {prompt: byId('prompt').value, project_type: ''})
    : await request('/skills');
  const title = {catalog: 'Skills', recommend: 'Suggested skills', select: 'Choose skills'}[kind];
  const search = el('input');
  search.type = 'search';
  search.placeholder = 'Search skills';
  search.setAttribute('aria-label', 'Search skills');
  const result = el('div', undefined, 'stack');
  const update = () => {
    const query = search.value.trim().toLowerCase();
    result.replaceChildren(...rows.filter(row => (row.name + ' ' + row.tags.join(' ')).toLowerCase().includes(query))
      .map(row => {
        const card = el('article', undefined, 'skill-entry');
        card.append(el('h3', row.name), el('p', row.description), skillMeta(row));
        if (row.reason) card.append(el('p', row.reason));
        card.append(button('Review ' + row.name, () => reviewSkill(row, kind)));
        return card;
      }));
    if (!result.childElementCount) result.append(el('p', 'No matching skills.'));
  };
  search.addEventListener('input', update);
  update();
  const intro = el('p', 'Website Builder and Code Review start enabled. Select up to three reviewed skills for each run. Imported Markdown is advisory text.', 'muted');
  dialog(title, [intro, search, ...(kind === 'catalog' ? [button('Import Markdown', importSkill)] : []), result]);
}
function reviewSkill(row, kind) {
  const path = '/skills/' + row.id + '/' + row.version;
  const choices = el('div', undefined, 'actions');
  choices.append(button('Back to skills', () => skillCatalog(kind)));
  const selected = state.selected.some(item => item.id === row.id && item.version === row.version);
  if (kind !== 'catalog' && row.enabled) {
    choices.append(button(selected ? 'Remove from this run' : 'Use in this run', () => {
      if (selected) state.selected = state.selected.filter(item => item.id !== row.id);
      else {
        const rest = state.selected.filter(item => item.id !== row.id);
        if (rest.length >= 3) throw Error('Choose up to three skills per run.');
        state.selected = [...rest, row];
      }
      renderSelected();
      return skillCatalog(kind);
    }, true));
  }
  if (!row.installed && row.source === 'bundled') {
    choices.append(button('Install skill', async () => {
      const installed = await request('/skills/install', 'POST', {id: row.id, version: row.version});
      reviewSkill(installed, kind);
    }, true));
  } else if (row.installed) {
    choices.append(button(row.enabled ? 'Disable skill' : 'Enable skill', async () => {
      const updated = await request(path, 'PATCH', {enabled: !row.enabled});
      if (!updated.enabled) {
        state.selected = state.selected.filter(item => item.id !== row.id || item.version !== row.version);
        renderSelected();
      }
      reviewSkill(updated, kind);
    }));
    if (row.source === 'bundled') choices.append(button('Reset bundled copy', async () => {
      reviewSkill(await request('/skills/install', 'POST', {id: row.id, version: row.version}), kind);
    }));
    else choices.append(button('Remove imported skill', () => {
      dialog('Remove imported skill', [el('p', 'Remove this version from the catalog? Past run records retain the version and checksum.'),
        button('Keep skill', () => reviewSkill(row, kind)), button('Confirm removal', async () => {
          await request(path, 'DELETE', {confirm: true});
          state.selected = state.selected.filter(item => item.id !== row.id || item.version !== row.version);
          renderSelected();
          await skillCatalog(kind);
        }, true)]);
    }));
  }
  dialog(row.name, [skillMeta(row), el('p', 'SHA-256 ' + row.checksum, 'muted'), el('pre', row.markdown), choices]);
}
function importSkill() {
  const picker = el('input');
  picker.type = 'file';
  picker.accept = '.md,text/markdown';
  picker.setAttribute('aria-label', 'Markdown skill file');
  const inspect = button('Review Markdown', async () => {
    const file = picker.files[0];
    if (!file || !file.name.toLowerCase().endsWith('.md') || file.size > 65536) throw Error('Choose a Markdown file up to 64 KiB.');
    const markdown = new TextDecoder('utf-8', {fatal: true}).decode(await file.arrayBuffer());
    const row = await request('/skills/inspect', 'POST', {markdown});
    dialog('Review import', [el('p', 'Review third-party instructions and license before installing.'), skillMeta(row),
      el('p', 'SHA-256 ' + row.checksum, 'muted'), el('pre', row.markdown), button('Install reviewed skill', async () => {
        reviewSkill(await request('/skills/import', 'POST', {markdown}), 'catalog');
      }, true)]);
  });
  dialog('Import Markdown', [el('p', 'Choose a compatible SKILL.md saved on this device.'), picker, inspect]);
}
async function openSettings() {
  state.setup = await request('/setup');
  state.prefs = await request('/settings');
  modelReadiness();
  const info = el('div', undefined, 'stack');
  info.append(el('p', `Python ${state.setup.python} · Chromium ${state.setup.browser ? 'installed' : 'missing'} · Ollama ${state.setup.ollama_version || 'unavailable'}`),
    el('p', 'Your files are stored in ' + state.setup.data_dir),
    el('p', `${(state.setup.data_bytes / 2 ** 20).toFixed(1)} MiB of workspace data · ${(state.setup.free_bytes / 2 ** 30).toFixed(1)} GiB free`, 'muted'),
    el('p', 'Files and prompts stay here. Initial downloads use the providers below. They can be several gigabytes.'));
  for (const text of state.setup.warnings) info.append(el('p', text));
  info.append(el('pre', state.setup.commands.join('\n')));
  const links = el('div', undefined, 'actions');
  for (const [name, href] of [
    ['Ollama downloads', 'https://ollama.com/download'],
    ['Disable Ollama cloud features', 'https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features']
  ]) {
    const link = el('a', name);
    link.href = href;
    link.target = '_blank';
    link.rel = 'noopener noreferrer';
    links.append(link);
  }
  info.append(links);
  const form = el('form', undefined, 'stack');
  const select = (label, key, options) => {
    const box = el('select');
    box.name = key;
    for (const value of options) box.add(new Option(String(value), String(value)));
    box.value = String(state.prefs[key]);
    if (box.selectedIndex < 0 && box.options.length) box.selectedIndex = 0;
    const field = el('label', label + ' ');
    field.append(box);
    form.append(field);
    return box;
  };
  const models = (state.setup.models || []).map(item => item.name);
  const builder = select('Default builder', 'builder', models);
  const critic = select('Default reviewer', 'critic', models);
  const mode = select('Default mode', 'mode', Object.keys(modelNotes));
  const theme = select('Theme', 'theme', ['light', 'dark']);
  const profile = select('Context profile (tokens)', 'profile', [4096, 8192]);
  const timeout = el('input');
  timeout.type = 'number'; timeout.min = '15'; timeout.max = '600'; timeout.value = state.prefs.timeout;
  const timeoutLabel = el('label', 'Model step timeout in seconds ');
  timeoutLabel.append(timeout);
  const keepAlive = select('Same-model memory retention in seconds', 'keep_alive', [0, 15, 30, 60]);
  form.append(timeoutLabel, el('p', 'Larger contexts and retained models use more memory. On 8 GB start with 4096 tokens and immediate unload.', 'muted'),
    el('button', 'Save settings', 'primary'));
  form.addEventListener('submit', action(async event => {
    event.preventDefault();
    state.prefs = await request('/settings', 'PATCH', {
      ...(builder.value ? {builder: builder.value, critic: critic.value} : {}),
      mode: mode.value, theme: theme.value, profile: Number(profile.value),
      timeout: Number(timeout.value), keep_alive: Number(keepAlive.value)
    });
    document.documentElement.dataset.theme = state.prefs.theme;
    modelOptions(byId('builder'), state.prefs.builder);
    modelOptions(byId('critic'), state.prefs.critic);
    byId('mode').value = state.prefs.mode;
    modelReadiness();
    modal.close();
    say('Settings saved.');
  }));
  const diagnostics = button('Diagnostics', async () => {
    const logs = await request('/diagnostics');
    dialog('Diagnostics', [el('p', 'Only technical codes and timestamps are retained.'), el('pre', logs.length
      ? logs.map(row => row.timestamp + ' · ' + row.code).join('\n') : 'No saved diagnostic events.'),
    button('Clear diagnostics', () => verifyAction('Clear diagnostics', 'Remove the saved diagnostic events?', 'Clear events', async () => {
      await request('/diagnostics', 'DELETE', {confirm: true}); say('Diagnostic events cleared.');
    }))]);
  });
  dialog('Settings and setup', [info, button('Refresh setup', openSettings), form, diagnostics,
    button('Unpair browser', async () => {
      persistDraft();
      await request('/session/logout', 'POST');
      fail({status: 401, message: 'Browser unpaired. Restart AI Duo for a new pairing code.'});
    })]);
}
async function history() {
  const [revisions, jobs] = await Promise.all([request(projectPath() + '/revisions'), request(projectPath() + '/jobs')]);
  const list = [el('h3', 'Saved revisions')];
  for (const revision of revisions) {
    const card = el('article', undefined, 'history-entry');
    card.append(el('p', revision.summary), el('small', revision.origin + ' · ' + new Date(revision.created_at).toLocaleString(), 'muted'));
    const actions = el('div', undefined, 'actions');
    const download = el('a', 'Download ZIP', 'button');
    download.href = '/api/v1' + projectPath() + '/revisions/' + revision.id + '/export';
    download.download = 'ai-duo-site.zip';
    const inspect = button('Inspect files', async () => {
      const saved = await request(projectPath() + '/revisions/' + revision.id);
      inspectFiles(saved.files, 'Revision ' + revision.id.slice(0, 8));
    });
    actions.append(inspect, download);
    if (revision.id !== state.project.head_revision_id && !busy()) actions.append(button('Restore', () =>
      verifyAction('Restore revision', 'Validate and restore this snapshot as a new revision. Session drafts remain editable.', 'Restore revision', async () => {
        await startRun(projectPath() + '/restore', {revision_id: revision.id, expected_head: state.project.head_revision_id});
      })));
    card.append(actions);
    list.push(card);
  }
  if (!revisions.length) list.push(el('p', 'No saved revisions.'));
  list.push(el('h3', 'Run history'));
  for (const job of jobs) list.push(button(`${job.kind} · ${job.status} · ${new Date(job.created_at).toLocaleString()}`, async () => {
    if (busy() && state.job.id !== job.id) throw Error('Wait for the current run before opening another.');
    modal.close();
    await follow(job.id, false, false, true);
  }));
  if (!jobs.length) list.push(el('p', 'No runs yet.'));
  dialog('Project history', list);
}
function inspectFiles(source, title) {
  const blocks = [];
  for (const file of source) blocks.push(el('h3', file.path), el('pre', file.content));
  dialog(title, blocks);
}

function resetFrame() {
  if (state.image) URL.revokeObjectURL(state.image);
  state.image = null;
  byId('preview-frame').removeAttribute('src');
  show('preview-frame', false);
  show('preview-inputs', false);
  show('refresh-preview', false);
  show('close-preview', false);
  show('open-preview');
  show('preview-empty');
  byId('preview-empty').textContent = state.project?.head_revision_id ? 'Open the saved website in the isolated preview.' : 'Build or save a website to open its preview here.';
}
async function closePreview() {
  const item = state.preview;
  state.preview = null;
  resetFrame();
  if (item) {
    try { await request('/previews/' + item.id, 'DELETE'); }
    catch (error) { if (![401, 404].includes(error.status)) throw error; }
  }
}
async function paintFrame(item, refocus = false) {
  const image = await request('/previews/' + item.id + '/frame', 'GET', undefined, true);
  if (state.preview?.id !== item.id) return;
  if (state.image) URL.revokeObjectURL(state.image);
  state.image = URL.createObjectURL(image);
  const picture = byId('preview-frame');
  picture.src = state.image;
  show('preview-empty', false);
  for (const id of ['preview-frame', 'preview-inputs', 'refresh-preview', 'close-preview']) show(id);
  show('open-preview', false);
  byId('preview-feedback').textContent = item.checks.length ? item.checks.join(' ') : 'Preview ready. Click or tap the screenshot, then send text or a key.';
  if (refocus) picture.focus();
}
async function openPreview() {
  if (state.acting) return;
  const project = state.project.id;
  const revision = state.project.head_revision_id;
  state.acting = true;
  show('open-preview', false);
  byId('preview-empty').textContent = 'Opening isolated Chromium…';
  controls();
  try {
    const item = await request('/previews', 'POST', {project_id: project, revision_id: revision, viewport: byId('viewport').value});
    if (state.project?.id !== project || byId('workspace').hidden || busy()) {
      await request('/previews/' + item.id, 'DELETE');
      return;
    }
    state.preview = item;
    await paintFrame(item);
  } catch (error) {
    resetFrame();
    throw error;
  } finally {
    state.acting = false;
    controls();
  }
}
async function previewInput(payload, focus = false) {
  if (!state.preview || state.acting) return;
  const current = state.preview;
  state.acting = true;
  controls();
  byId('preview-feedback').textContent = 'Updating preview…';
  try {
    const result = await request('/previews/' + current.id + '/input', 'POST', payload);
    if (state.preview?.id !== current.id) return;
    state.preview = result;
    await paintFrame(result, focus);
  } catch (error) {
    if ([404, 503].includes(error.status)) {
      state.preview = null;
      resetFrame();
    } else byId('preview-feedback').textContent = error.message;
    throw error;
  } finally { state.acting = false; controls(); }
}

on('pair', 'submit', async event => {
  event.preventDefault();
  await request('/session/pair', 'POST', {code: byId('code').value.trim()});
  byId('code').value = '';
  await init();
});
on('projects-nav', 'click', home);
on('skills-nav', 'click', () => skillCatalog());
on('settings-nav', 'click', openSettings);
on('help-nav', 'click', () => dialog('Help', [byId('help-template').content.cloneNode(true)]));
on('modal-close', 'click', () => modal.close());
on('search-projects', 'input', renderProjects);
on('create', 'submit', async event => {
  event.preventDefault();
  const created = await request('/projects', 'POST', {title: byId('project-title').value});
  byId('project-title').value = '';
  await openProject(created.id, examples[byId('example').value] || '');
  byId('prompt').focus();
});
on('prompt', 'input', () => { persistDraft(); controls(); });
on('mode', 'change', controls);
for (const id of ['builder', 'critic']) on(id, 'change', modelReadiness);
on('recommend', 'click', () => skillCatalog('recommend'));
on('choose-skills', 'click', () => skillCatalog('select'));
on('rename', 'click', () => {
  const name = el('input');
  name.setAttribute('aria-label', 'New project name');
  name.value = state.project.title;
  dialog('Rename project', [name, button('Save name', async () => {
    state.project = await request(projectPath(), 'PATCH', {title: name.value, expected_head: state.project.head_revision_id});
    byId('open-title').textContent = state.project.title;
    modal.close();
    say('Project renamed.');
  }, true)]);
});
on('delete', 'click', () => verifyAction('Delete project', 'Delete this project, its drafts, and every saved revision from this workspace?', 'Delete project', async () => {
  const id = state.project.id;
  await request(projectPath(), 'DELETE', {confirm: true, expected_head: state.project.head_revision_id});
  try { sessionStorage.removeItem(draftKey(id)); } catch { /* Browser storage unavailable. */ }
  state.project = null;
  state.preview = null;
  state.job = null;
  await home();
  say('Project deleted.');
}));
on('history', 'click', history);
on('build-form', 'submit', async event => {
  event.preventDefault();
  persistDraft();
  await startRun(projectPath() + '/jobs', {
    base_revision: state.project.head_revision_id, prompt: byId('prompt').value, mode: byId('mode').value,
    builder: byId('builder').value, critic: byId('critic').value,
    skills: state.selected.map(({id, version}) => ({id, version}))
  }, false, true);
});
on('stop', 'click', async () => {
  await request('/jobs/' + state.job.id + '/cancel', 'POST');
  byId('stop').disabled = true;
});
async function retry(useCandidate) {
  await startRun('/jobs/' + state.job.id + '/retry', {use_candidate: useCandidate}, false, true);
}
on('retry', 'click', () => retry(false));
on('retry-candidate', 'click', () => retry(true));
on('inspect-candidate', 'click', async () => inspectFiles(await request('/jobs/' + state.job.id + '/candidate'), 'Failed draft source'));
on('discard-candidate', 'click', () => verifyAction('Discard failed draft', 'Remove the retained draft from this run?', 'Discard draft', async () => {
  await request('/jobs/' + state.job.id + '/candidate', 'DELETE', {confirm: true});
  state.job.candidate_available = false;
  controls();
}));
for (const item of byId('tabs').querySelectorAll('button')) item.addEventListener('click', () => tab(item.dataset.tab));
on('file', 'change', editor);
on('editor', 'input', () => { state.draft[byId('file').value] = byId('editor').value; persistDraft(); controls(); });
on('save', 'click', async () => {
  await startRun(projectPath() + '/manual-save', {
    base_revision: state.draftBase, files: files.map(path => ({path, content: state.draft[path]}))
  }, true);
});
on('diff', 'click', () => {
  const blocks = [];
  for (const name of files.filter(path => state.draft[path] !== state.saved[path])) {
    blocks.push(el('h3', name), el('p', 'Last saved'), el('pre', state.saved[name]), el('p', 'Unsaved'), el('pre', state.draft[name]));
  }
  const stale = state.draftBase !== state.project.head_revision_id;
  if (stale) blocks.push(button('Use current revision as base', () => {
    state.draftBase = state.project.head_revision_id;
    persistDraft(); controls(); modal.close();
  }));
  dialog('Compare source', blocks);
});
on('discard-edit', 'click', () => verifyAction('Discard unsaved edits', 'Return the editor to the current saved revision?', 'Discard edits', async () => {
  state.draft = {...state.saved};
  state.draftBase = state.project.head_revision_id;
  persistDraft();
  editor();
}));
on('open-preview', 'click', openPreview);
on('close-preview', 'click', closePreview);
on('refresh-preview', 'click', () => previewInput({action: 'refresh'}));
on('viewport', 'change', () => previewInput({action: 'resize', viewport: byId('viewport').value}));
on('scroll-up', 'click', () => previewInput({action: 'scroll', dx: 0, dy: -420}));
on('scroll-down', 'click', () => previewInput({action: 'scroll', dx: 0, dy: 420}));
on('send-key', 'click', () => previewInput({action: 'key', key: byId('page-key').value}));
on('type-form', 'submit', async event => {
  event.preventDefault();
  await previewInput({action: 'type', text: byId('preview-text').value});
  byId('preview-text').value = '';
});
on('preview-frame', 'pointerup', event => {
  if (!state.preview) return;
  const rect = byId('preview-frame').getBoundingClientRect();
  const [width, height] = state.preview.viewport === 'mobile' ? [390, 844] : [1280, 800];
  const x = Math.min(width - 1, Math.max(0, Math.floor((event.clientX - rect.left - byId('preview-frame').clientLeft) / byId('preview-frame').clientWidth * width)));
  const y = Math.min(height - 1, Math.max(0, Math.floor((event.clientY - rect.top - byId('preview-frame').clientTop) / byId('preview-frame').clientHeight * height)));
  return previewInput({action: event.pointerType === 'touch' ? 'tap' : 'click', x, y}, true);
});
byId('preview-frame').addEventListener('wheel', action(event => {
  if (document.activeElement !== byId('preview-frame')) return;
  event.preventDefault();
  const dy = Math.max(-1200, Math.min(1200, Math.round(event.deltaY)));
  return previewInput({action: 'scroll', dx: 0, dy});
}), {passive: false});
window.addEventListener('beforeunload', event => { if (dirty()) { persistDraft(); event.preventDefault(); event.returnValue = ''; } });
setInterval(async () => {
  if (!state.authenticated || busy() || document.hidden || modal.open) return;
  try {
    state.setup = await request('/setup');
    modelReadiness();
  } catch (error) { if (error.status === 401) fail(error); }
}, 12000);
init();
