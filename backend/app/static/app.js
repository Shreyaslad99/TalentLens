let currentUser = null;
let currentPage = 1;

function getCookie(name) {
  const match = document.cookie.match(new RegExp('(?:^|; )' + name + '=([^;]*)'));
  return match ? decodeURIComponent(match[1]) : '';
}

function showToast(msg, isError = false) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = isError ? 'toast error' : 'toast';
  setTimeout(() => { el.className = 'toast hidden'; }, 4000);
}

async function api(url, opts = {}) {
  const method = (opts.method || 'GET').toUpperCase();
  const headers = Object.assign({}, opts.headers || {});
  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const csrf = getCookie('csrf_token');
    if (csrf) headers['X-CSRF-Token'] = csrf;
  }
  const resp = await fetch(url, { ...opts, headers, credentials: 'same-origin' });
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const data = await resp.json();
      detail = data.detail || JSON.stringify(data);
    } catch (_) {}
    throw new Error(detail);
  }
  const ct = resp.headers.get('content-type') || '';
  if (ct.includes('application/json')) return resp.json();
  return resp;
}

function openModal(title, html) {
  document.getElementById('modal-title').textContent = title;
  document.getElementById('modal-body').innerHTML = html;
  document.getElementById('modal').classList.remove('hidden');
}

function closeModal() {
  document.getElementById('modal').classList.add('hidden');
}

document.getElementById('modal-close').onclick = closeModal;

function escapeHtml(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

async function refreshAuth() {
  try {
    const session = await api('/api/auth/session');
    currentUser = session.authenticated ? session.user : null;
  } catch (_) {
    currentUser = null;
  }
  renderWorkspace();
}

function renderWorkspace() {
  const authBar = document.getElementById('auth-status');
  const authSection = document.getElementById('auth-section');
  const candWs = document.getElementById('candidate-workspace');
  const adminWs = document.getElementById('admin-workspace');

  if (!currentUser) {
    authBar.innerHTML = '<span class="muted">Not signed in</span>';
    authSection.classList.remove('hidden');
    candWs.classList.add('hidden');
    adminWs.classList.add('hidden');
    loadPublicPreview();
    return;
  }

  authBar.innerHTML = `
    <span class="badge">${escapeHtml(currentUser.role)}</span>
    <span>${escapeHtml(currentUser.email)}</span>
    <button id="logout-btn" class="btn small">Logout</button>
  `;
  document.getElementById('logout-btn').onclick = async () => {
    await api('/api/auth/logout', { method: 'POST' });
    currentUser = null;
    renderWorkspace();
  };

  authSection.classList.add('hidden');
  if (currentUser.role === 'admin') {
    candWs.classList.add('hidden');
    adminWs.classList.remove('hidden');
    loadAdminJobs();
    loadSettings();
  } else {
    adminWs.classList.add('hidden');
    candWs.classList.remove('hidden');
    loadCandidateJobs();
    loadMyApplications();
  }
}

async function loadPublicPreview() {
  const jobs = await api('/api/jobs/public');
  const box = document.getElementById('public-jobs-preview');
  box.innerHTML = jobs.length
    ? jobs.map(j => `
      <div class="card">
        <div class="row-between"><strong>${escapeHtml(j.title)}</strong><span class="badge open">${escapeHtml(j.location)}</span></div>
        <p class="muted">${escapeHtml(j.public_summary)}</p>
        ${(j.skills || []).length ? `<div class="row-gap">${j.skills.map(s => `<span class="badge">${escapeHtml(s)}</span>`).join('')}</div>` : ''}
      </div>
    `).join('')
    : '<p class="muted">No open jobs posted yet.</p>';
}

// Auth Tabs & Forms
document.querySelectorAll('[data-auth-tab]').forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll('[data-auth-tab]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const tab = btn.dataset.authTab;
    document.getElementById('login-form').classList.toggle('hidden', tab !== 'login');
    document.getElementById('register-form').classList.toggle('hidden', tab !== 'register');
  };
});

document.getElementById('login-form').onsubmit = async (e) => {
  e.preventDefault();
  try {
    const idVal = document.getElementById('login-identifier').value.trim();
    const password = document.getElementById('login-password').value;
    await api('/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ identifier: idVal, password }),
    });
    showToast('Signed in');
    await refreshAuth();
  } catch (err) {
    showToast(err.message, true);
  }
};

document.getElementById('register-form').onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api('/api/auth/register', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email: document.getElementById('reg-email').value.trim(),
        password: document.getElementById('reg-password').value,
        consent: document.getElementById('reg-consent').checked,
      }),
    });
    showToast('Account created');
    await refreshAuth();
  } catch (err) {
    showToast(err.message, true);
  }
};

// Candidate Navigation & Actions
document.querySelectorAll('[data-cand-view]').forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll('[data-cand-view]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const v = btn.dataset.candView;
    ['jobs', 'apps', 'selfcheck'].forEach(k => {
      document.getElementById(`cand-view-${k}`).classList.toggle('hidden', k !== v);
    });
    if (v === 'apps') loadMyApplications();
  };
});

async function loadCandidateJobs() {
  const jobs = await api('/api/jobs/public');
  const box = document.getElementById('cand-jobs-list');
  box.innerHTML = jobs.length
    ? jobs.map(j => `
      <div class="card stack">
        <div class="row-between"><strong>${escapeHtml(j.title)}</strong><span class="badge open">${escapeHtml(j.location)}</span></div>
        <p class="muted">${escapeHtml(j.public_summary)}</p>
        ${(j.skills || []).length ? `<div class="row-gap">${j.skills.map(s => `<span class="badge">${escapeHtml(s)}</span>`).join('')}</div>` : ''}
        <button class="btn primary small" onclick="openApplyModal(${j.id}, '${escapeHtml(j.title)}')">Apply / Re-apply</button>
      </div>
    `).join('')
    : '<p class="muted">No open jobs currently.</p>';
}

window.openApplyModal = (jobId, title) => {
  openModal(`Apply: ${title}`, `
    <form id="apply-form" class="stack">
      <label>Resume (PDF or DOCX, max 5 MB)
        <input type="file" id="apply-file" accept=".pdf,.docx" required />
      </label>
      <label class="checkbox-row">
        <input type="checkbox" id="apply-consent" required />
        <span>I consent to resume storage and privacy-masked evaluation.</span>
      </label>
      <button type="submit" class="btn primary">Submit Application</button>
    </form>
  `);
  document.getElementById('apply-form').onsubmit = async (e) => {
    e.preventDefault();
    try {
      const fd = new FormData();
      fd.append('job_id', String(jobId));
      fd.append('consent', document.getElementById('apply-consent').checked ? 'true' : 'false');
      fd.append('file', document.getElementById('apply-file').files[0]);
      const res = await api('/api/applications/apply', { method: 'POST', body: fd });
      closeModal();
      showToast(`Application #${res.application_id}: ${res.status}`);
      loadMyApplications();
    } catch (err) {
      showToast(err.message, true);
    }
  };
};

async function loadMyApplications() {
  const rows = await api('/api/applications/me');
  document.getElementById('cand-apps-tbody').innerHTML = rows.length
    ? rows.map((r, idx) => `
      <tr>
        <td>${idx + 1}</td>
        <td>${escapeHtml(r.job_title)}</td>
        <td><span class="badge">${escapeHtml(r.status)}</span></td>
        <td>${escapeHtml(new Date(r.last_change).toLocaleString())}</td>
      </tr>
    `).join('')
    : '<tr><td colspan="4" class="muted">No applications yet.</td></tr>';
}

document.getElementById('selfcheck-form').onsubmit = async (e) => {
  e.preventDefault();
  try {
    const fd = new FormData();
    fd.append('jd_text', document.getElementById('sc-jd').value);
    fd.append('consent', document.getElementById('sc-consent').checked ? 'true' : 'false');
    const fileInput = document.getElementById('sc-file');
    const pasted = document.getElementById('sc-resume-text').value.trim();
    if (fileInput.files.length > 0) {
      fd.append('file', fileInput.files[0]);
    } else if (pasted) {
      fd.append('resume_text', pasted);
    } else {
      return showToast('Upload a file or paste resume text', true);
    }
    const res = await api('/api/candidates/self-check', { method: 'POST', body: fd });
    const box = document.getElementById('selfcheck-result');
    box.classList.remove('hidden');
    box.innerHTML = `
      <div class="row-gap">
        <span class="badge strong">Overall: ${res.overall_score}%</span>
        <span class="badge">Semantic: ${res.semantic_score}%</span>
        <span class="badge">Skills: ${res.skill_coverage}%</span>
        <span class="badge">Must-Have: ${escapeHtml(res.must_have_ratio)}</span>
        <span class="muted">Remaining this hour: ${res.remaining_checks_this_hour}</span>
      </div>
      <div><strong>Matched skills:</strong> ${escapeHtml((res.skill_breakdown.matched_skills || []).join(', ') || 'None')}</div>
      <div><strong>Missing skills:</strong> ${escapeHtml((res.skill_breakdown.missing_skills || []).join(', ') || 'None')}</div>
      <div><strong>Improvement tips:</strong><ul>${(res.improvement_tips || []).map(t => `<li>${escapeHtml(t)}</li>`).join('')}</ul></div>
      <div class="stack">${(res.requirement_evidence || []).map(ev => `
        <div class="card">
          <div class="row-between"><span>${escapeHtml(ev.requirement)}</span><span class="badge ${ev.label}">${ev.label} (${Math.round(ev.score * 100)}%)</span></div>
        </div>
      `).join('')}</div>
      <details><summary>Masked Resume Preview</summary><pre class="box">${escapeHtml(res.masked_preview)}</pre></details>
    `;
  } catch (err) {
    showToast(err.message, true);
  }
};

document.getElementById('delete-my-data-btn').onclick = async () => {
  if (!confirm('Permanently delete your account, applications, and uploaded resumes?')) return;
  try {
    await api('/api/candidates/me/data', { method: 'DELETE' });
    showToast('Your data has been deleted');
    currentUser = null;
    renderWorkspace();
  } catch (err) {
    showToast(err.message, true);
  }
};

// Admin Navigation & Jobs
document.querySelectorAll('[data-admin-view]').forEach(btn => {
  btn.onclick = () => {
    document.querySelectorAll('[data-admin-view]').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const v = btn.dataset.adminView;
    ['ranked', 'jobs', 'settings'].forEach(k => {
      document.getElementById(`admin-view-${k}`).classList.toggle('hidden', k !== v);
    });
    if (v === 'settings') { loadSettings(); loadAuditLogs(); }
    if (v === 'ranked') loadRanked();
  };
});

async function loadAdminJobs() {
  const jobs = await api('/api/jobs/');
  const sel = document.getElementById('rank-job-select');
  const prev = sel.value;
  sel.innerHTML = jobs.map(j => `<option value="${j.id}">#${j.id} ${escapeHtml(j.title)} (${j.status})</option>`).join('');
  if (prev && jobs.some(j => String(j.id) === prev)) sel.value = prev;

  document.getElementById('admin-jobs-list').innerHTML = jobs.map(j => `
    <div class="card stack">
      <div class="row-between"><strong>#${j.id} ${escapeHtml(j.title)}</strong><span class="badge ${j.status}">${j.status}</span></div>
      <div class="muted">${escapeHtml(j.location)} — ${escapeHtml(j.public_summary)}</div>
      <div class="row-gap">
        ${j.status === 'draft' ? `<button class="btn small primary" onclick="changeJobStatus(${j.id}, 'open')">Open Job</button>` : ''}
        ${j.status === 'open' ? `<button class="btn small danger" onclick="changeJobStatus(${j.id}, 'closed')">Close Job</button>` : ''}
        ${j.status === 'closed' ? `<button class="btn small primary" onclick="changeJobStatus(${j.id}, 'open')">Reopen Job</button>` : ''}
      </div>
    </div>
  `).join('');

  if (jobs.length) loadRanked();
}

window.changeJobStatus = async (jobId, statusVal) => {
  try {
    await api(`/api/jobs/${jobId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status: statusVal }),
    });
    showToast(`Job #${jobId} -> ${statusVal}`);
    loadAdminJobs();
  } catch (err) {
    showToast(err.message, true);
  }
};

document.getElementById('btn-suggest-skills').onclick = async () => {
  try {
    const jd_text = document.getElementById('job-private').value || document.getElementById('job-public').value;
    const res = await api('/api/jobs/suggest-skills', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ jd_text }),
    });
    document.getElementById('job-skills-json').value = JSON.stringify(res.suggestions, null, 2);
    showToast(`Suggested ${res.suggestions.length} skills`);
  } catch (err) {
    showToast(err.message, true);
  }
};

document.getElementById('create-job-form').onsubmit = async (e) => {
  e.preventDefault();
  try {
    const skills = JSON.parse(document.getElementById('job-skills-json').value || '[]');
    await api('/api/jobs/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        title: document.getElementById('job-title').value,
        location: document.getElementById('job-location').value,
        public_summary: document.getElementById('job-public').value,
        private_jd: document.getElementById('job-private').value,
        status: document.getElementById('job-status').value,
        skills,
      }),
    });
    showToast('Job created');
    e.target.reset();
    document.getElementById('job-skills-json').value = '[]';
    loadAdminJobs();
  } catch (err) {
    showToast(err.message, true);
  }
};

function buildRankedQueryParams() {
  const p = new URLSearchParams();
  p.set('sort_by', document.getElementById('rank-sort-by').value);
  p.set('sort_dir', document.getElementById('rank-sort-dir').value);
  const st = document.getElementById('rank-status').value;
  if (st) p.set('status', st);
  const q = document.getElementById('rank-search').value.trim();
  if (q) p.set('search', q);
  if (document.getElementById('rank-missing-mh').checked) p.set('missing_must_have_only', 'true');
  if (document.getElementById('rank-flagged-only').checked) p.set('flagged_only', 'true');
  p.set('page', String(currentPage));
  p.set('page_size', '20');
  return p.toString();
}

async function loadRanked() {
  const jobId = document.getElementById('rank-job-select').value;
  if (!jobId) return;
  try {
    const data = await api(`/api/admin/jobs/${jobId}/ranked?${buildRankedQueryParams()}`);
    document.getElementById('ranked-tbody').innerHTML = data.items.length
      ? data.items.map(it => `
        <tr>
          <td><input type="checkbox" class="cand-select" value="${it.application_id}" /></td>
          <td>${it.rank ?? '—'}</td>
          <td>${escapeHtml(it.candidate_email)}</td>
          <td><span class="badge">${escapeHtml(it.status)}</span></td>
          <td><span class="badge ${it.analysis_state}">${it.analysis_state}</span></td>
          <td>${it.overall_score ?? '—'}</td>
          <td>${it.semantic_score ?? '—'}</td>
          <td>${it.skill_coverage ?? '—'}</td>
          <td>${escapeHtml(it.must_have_ratio ?? '—')}</td>
          <td>${it.flags.length ? `<span class="badge warning">${it.flags.length} flag(s)</span>` : '—'}</td>
          <td><button class="btn small" onclick="openAppDetail(${it.application_id})">Inspect</button></td>
        </tr>
      `).join('')
      : '<tr><td colspan="11" class="muted">No matching applications.</td></tr>';
    document.getElementById('ranked-pagination').innerHTML = `
      <span class="muted">Total: ${data.total} (Page ${data.page})</span>
      <div class="row-gap">
        <button class="btn small" ${currentPage <= 1 ? 'disabled' : ''} onclick="currentPage--; loadRanked();">Prev</button>
        <button class="btn small" ${data.page * data.page_size >= data.total ? 'disabled' : ''} onclick="currentPage++; loadRanked();">Next</button>
      </div>
    `;
  } catch (err) {
    showToast(err.message, true);
  }
}

document.getElementById('btn-refresh-ranked').onclick = () => { currentPage = 1; loadRanked(); };
document.getElementById('rank-job-select').onchange = () => { currentPage = 1; loadRanked(); };

function getSelectedIds() {
  return Array.from(document.querySelectorAll('.cand-select:checked')).map(el => Number(el.value));
}

document.getElementById('btn-analyze-all').onclick = async () => {
  const jobId = document.getElementById('rank-job-select').value;
  if (!jobId) return;
  try {
    const res = await api(`/api/admin/jobs/${jobId}/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ force: true }),
    });
    showToast(`Queued ${res.queued} applications`);
    setTimeout(loadRanked, 400);
  } catch (err) { showToast(err.message, true); }
};

document.getElementById('btn-analyze-selected').onclick = async () => {
  const jobId = document.getElementById('rank-job-select').value;
  const ids = getSelectedIds();
  if (!jobId || !ids.length) return showToast('Select at least 1 application', true);
  try {
    const res = await api(`/api/admin/jobs/${jobId}/analyze`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ application_ids: ids, force: true }),
    });
    showToast(`Queued ${res.queued} selected`);
    setTimeout(loadRanked, 400);
  } catch (err) { showToast(err.message, true); }
};

document.getElementById('btn-compare').onclick = async () => {
  const jobId = document.getElementById('rank-job-select').value;
  const ids = getSelectedIds();
  if (!jobId || ids.length < 2 || ids.length > 3) {
    return showToast('Select 2 to 3 candidates to compare', true);
  }
  try {
    const data = await api(`/api/admin/jobs/${jobId}/compare`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ application_ids: ids }),
    });
    openModal(`Compare Candidates (${data.job_title})`, `
      <div class="table-wrap"><table>
        <thead><tr><th>Metric</th>${data.candidates.map(c => `<th>#${c.application_id} ${escapeHtml(c.candidate_email)}</th>`).join('')}</tr></thead>
        <tbody>
          <tr><td>Status</td>${data.candidates.map(c => `<td>${escapeHtml(c.status)}</td>`).join('')}</tr>
          <tr><td>Overall</td>${data.candidates.map(c => `<td><strong>${c.overall_score ?? '—'}</strong></td>`).join('')}</tr>
          <tr><td>Semantic</td>${data.candidates.map(c => `<td>${c.semantic_score ?? '—'}</td>`).join('')}</tr>
          <tr><td>Skills</td>${data.candidates.map(c => `<td>${c.skill_coverage ?? '—'}</td>`).join('')}</tr>
          <tr><td>Must-Have</td>${data.candidates.map(c => `<td>${escapeHtml(c.must_have_ratio ?? '—')}</td>`).join('')}</tr>
          <tr><td>Missing Must-Have</td>${data.candidates.map(c => `<td>${escapeHtml((c.skill_breakdown.missing_must_have || []).join(', ') || 'None')}</td>`).join('')}</tr>
          <tr><td>Flags</td>${data.candidates.map(c => `<td>${c.flags.map(f => escapeHtml(f.code)).join(', ') || 'None'}</td>`).join('')}</tr>
        </tbody>
      </table></div>
      <h3>Per-Requirement Comparison</h3>
      <div class="table-wrap"><table>
        <thead><tr><th>Requirement</th>${data.candidates.map(c => `<th>${escapeHtml(c.candidate_email)}</th>`).join('')}</tr></thead>
        <tbody>
          ${(data.requirement_rows || []).map(row => `
            <tr>
              <td>${escapeHtml(row.requirement)}</td>
              ${row.results.map(cell => `<td><span class="badge ${cell.label}">${cell.label} (${cell.score !== null ? Math.round(cell.score * 100) + '%' : '—'})</span><div class="muted">${escapeHtml(cell.closest_line)}</div></td>`).join('')}
            </tr>
          `).join('')}
        </tbody>
      </table></div>
    `);
  } catch (err) { showToast(err.message, true); }
};

document.getElementById('btn-export-csv').onclick = () => {
  const jobId = document.getElementById('rank-job-select').value;
  if (!jobId) return;
  window.location.href = `/api/admin/jobs/${jobId}/export.csv?${buildRankedQueryParams()}`;
};

window.openAppDetail = async (appId) => {
  try {
    const d = await api(`/api/admin/applications/${appId}`);
    openModal(`Application #${d.application_id} — ${d.candidate_email}`, `
      <div class="muted">${escapeHtml(d.decision_policy)}</div>
      <div class="row-between">
        <div class="row-gap">
          <span class="badge strong">Overall: ${d.overall_score ?? '—'}</span>
          <span class="badge">Semantic: ${d.semantic_score ?? '—'}</span>
          <span class="badge">Skills: ${d.skill_coverage ?? '—'}</span>
          <span class="badge">Must-Have: ${escapeHtml(d.must_have_ratio ?? '—')}</span>
        </div>
        <a class="btn small primary" href="/api/admin/applications/${appId}/resume">Download Resume</a>
      </div>
      <div class="row-gap">
        <select id="detail-status-sel">
          ${['Received','Under review','Shortlisted','Not selected','Interview','Offered','Rejected','Hired'].map(s => `<option ${s === d.status ? 'selected' : ''}>${s}</option>`).join('')}
        </select>
        <button class="btn small" onclick="updateAppStatus(${appId})">Update Status</button>
        <button class="btn small danger right" onclick="deleteApp(${appId})">Delete Application</button>
      </div>
      <div><strong>Matched skills:</strong> ${escapeHtml((d.skill_breakdown.matched_skills || []).join(', ') || 'None')}</div>
      <div><strong>Missing must-have:</strong> ${escapeHtml((d.skill_breakdown.missing_must_have || []).join(', ') || 'None')}</div>
      <div><strong>Extra skills:</strong> ${escapeHtml((d.skill_breakdown.extra_skills || []).join(', ') || 'None')}</div>
      <div><strong>Flags (informational only):</strong> ${d.flags.length ? d.flags.map(f => `<div><span class="badge ${f.severity}">${escapeHtml(f.code)}</span> ${escapeHtml(f.reason)}</div>`).join('') : 'None'}</div>
      <div><strong>NER Entities (admin-only, not scored):</strong> Employers: ${escapeHtml((d.ner_entities.employers || []).join(', ') || '—')} | Locations: ${escapeHtml((d.ner_entities.locations || []).join(', ') || '—')}</div>
      <div class="stack"><strong>Requirement Evidence:</strong>${(d.requirement_evidence || []).map(ev => `
        <div class="card">
          <div class="row-between"><strong>${escapeHtml(ev.requirement)}</strong><span class="badge ${ev.label}">${ev.label} (${Math.round(ev.score * 100)}%)</span></div>
          ${(ev.top_evidence || []).slice(0, 2).map(line => `<div class="muted">[${escapeHtml(line.section)}] ${escapeHtml(line.text)} (${Math.round(line.rerank_probability * 100)}%)</div>`).join('')}
        </div>
      `).join('')}</div>
      <details><summary>Masked Resume Text (used for scoring)</summary><pre class="box">${escapeHtml(d.masked_text || '')}</pre></details>
      <details><summary>Original Resume Text (admin-only)</summary><pre class="box">${escapeHtml(d.resume_text || '')}</pre></details>
    `);
  } catch (err) { showToast(err.message, true); }
};

window.updateAppStatus = async (appId) => {
  try {
    const fd = new FormData();
    fd.append('new_status', document.getElementById('detail-status-sel').value);
    await api(`/api/applications/status/${appId}`, { method: 'PATCH', body: fd });
    showToast('Status updated');
    loadRanked();
  } catch (err) { showToast(err.message, true); }
};

window.deleteApp = async (appId) => {
  if (!confirm(`Delete application #${appId} and its resume files?`)) return;
  try {
    await api(`/api/admin/applications/${appId}`, { method: 'DELETE' });
    closeModal();
    showToast('Application deleted');
    loadRanked();
  } catch (err) { showToast(err.message, true); }
};

async function loadSettings() {
  try {
    const s = await api('/api/admin/settings');
    document.getElementById('set-sem-w').value = s.semantic_weight;
    document.getElementById('set-sk-w').value = s.skill_weight;
    document.getElementById('set-strong').value = s.strong_threshold;
    document.getElementById('set-partial').value = s.partial_threshold;
    document.getElementById('set-tier').value = s.model_tier;
    document.getElementById('set-retention').value = s.retention_days;
    document.getElementById('set-lexicon').value = JSON.stringify(s.skill_lexicon, null, 2);
  } catch (_) {}
}

document.getElementById('settings-form').onsubmit = async (e) => {
  e.preventDefault();
  try {
    await api('/api/admin/settings', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        semantic_weight: Number(document.getElementById('set-sem-w').value),
        skill_weight: Number(document.getElementById('set-sk-w').value),
        strong_threshold: Number(document.getElementById('set-strong').value),
        partial_threshold: Number(document.getElementById('set-partial').value),
        model_tier: document.getElementById('set-tier').value,
        retention_days: Number(document.getElementById('set-retention').value),
        skill_lexicon: JSON.parse(document.getElementById('set-lexicon').value),
      }),
    });
    showToast('Settings saved');
  } catch (err) { showToast(err.message, true); }
};

document.getElementById('btn-purge-retention').onclick = async () => {
  try {
    const res = await api('/api/admin/retention/purge', { method: 'POST' });
    showToast(`Purged ${res.purged_count} expired applications`);
    loadAuditLogs();
  } catch (err) { showToast(err.message, true); }
};

async function loadAuditLogs() {
  try {
    const logs = await api('/api/admin/audit-logs?limit=40');
    document.getElementById('audit-logs-list').innerHTML = logs.map(l => `
      <div class="card">
        <div class="row-between"><strong>${escapeHtml(l.action)}</strong><span class="muted">${escapeHtml(new Date(l.created_at).toLocaleString())}</span></div>
        <div class="muted">Actor: ${escapeHtml(l.actor_role || 'system')} (${l.actor_user_id ?? '—'}) | Target: ${escapeHtml(l.target_type || '—')} #${escapeHtml(l.target_id || '—')}</div>
      </div>
    `).join('');
  } catch (_) {}
}

document.getElementById('btn-refresh-audit').onclick = loadAuditLogs;

refreshAuth();
