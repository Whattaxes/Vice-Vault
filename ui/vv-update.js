// Vice Vault (not part of Save Garage by NotHGM). GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
// Vice Vault's update bar (engine/vvupdate.py). Asks once at start, and every 6 hours, whether a newer version is out;
// when one is, a bar at the top says so with the release notes. Ask first: nothing is downloaded until Update is pressed.
// The installed Windows app then downloads the signed installer, checks it, and restarts into the new version; the zip
// copy gets a link to the release page instead.
(() => {
  'use strict';
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
  const SKIP = 'vice-vault-skip-version';
  let bar = null, busy = false;
  const skipped = () => { try { return localStorage.getItem(SKIP) || ''; } catch { return ''; } };
  async function get(force) {
    try { const r = await fetch('/api/vv-update' + (force ? '?force=1' : ''), {credentials: 'same-origin'}); return r.ok ? r.json() : null; } catch { return null; }
  }
  function show(u, msg) {
    if (!u || u.status !== 'available' && u.status !== 'downloading' && u.status !== 'installing') { bar?.remove(); bar = null; return; }
    if (u.latest === skipped() && !msg) return;
    if (!bar) { bar = document.createElement('div'); bar.className = 'vv-update'; bar.setAttribute('role', 'status'); document.body.prepend(bar); }
    const notes = (u.notes || '').trim();
    const action = u.canInstall
      ? `<button type="button" class="btn small primary" data-vvu="install" ${busy ? 'disabled' : ''}>${busy ? (u.status === 'installing' ? 'Restarting…' : `Downloading… ${u.progress ? Math.round(u.progress / 1048576) + ' MB' : ''}`) : 'Update now'}</button>`
      : (u.page ? `<a class="btn small primary" href="${esc(u.page)}" target="_blank" rel="noopener">Download</a>` : '');
    bar.innerHTML = `<div class="vv-update-row"><span class="vv-update-t">NEW VERSION</span>
      <span>Vice Vault <b>${esc(u.latest)}</b> is out (you have ${esc(u.current)}).</span>
      ${notes ? `<details><summary>What's new</summary><pre>${esc(notes)}</pre></details>` : ''}
      <span class="vv-update-acts">${action}<button type="button" class="btn small quiet" data-vvu="later" ${busy ? 'disabled' : ''}>Later</button></span></div>
      ${msg ? `<p class="vv-update-msg">${esc(msg)}</p>` : u.canInstall ? '<p class="vv-update-msg">Your saves and settings are kept. Vice Vault closes, installs the update and opens again.</p>' : ''}`;
  }
  document.addEventListener('click', async e => {
    const b = e.target.closest('[data-vvu]');
    if (!b || busy) return;
    if (b.dataset.vvu === 'later') { try { localStorage.setItem(SKIP, (await get())?.latest || ''); } catch { /* private mode */ } bar?.remove(); bar = null; return; }
    busy = true;
    show(await get());
    try {
      const r = await fetch('/api/vv-update/install', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: '{}', credentials: 'same-origin'});
      const d = await r.json().catch(() => ({}));
      if (!r.ok) { busy = false; show(await get(), `The update didn't start: ${d.detail || d.error || r.status}. Nothing was changed.`); return; }
    } catch { /* the engine may already be closing */ }
    // the download runs in the engine: follow it until the engine closes for the installer, or says what went wrong
    const poll = setInterval(async () => {
      const u = await get();
      if (!u) {                                   // the engine has closed: the launcher installs the update now
        clearInterval(poll);
        if (bar) bar.innerHTML = '<div class="vv-update-row"><span class="vv-update-t">UPDATING</span><span>Installing the update. Vice Vault opens again on its own in about a minute.</span></div>';
        setTimeout(() => { try { window.close(); } catch { /* the launcher closes it */ } }, 3000);
        return;
      }
      if (u.status === 'available' && u.error) { clearInterval(poll); busy = false; show(u, `The update didn't install: ${u.error}. Nothing was changed.`); return; }
      show(u, u.status === 'installing' ? 'Checked and ready. Vice Vault is closing to install the update, and opens again on its own.' : '');
    }, 1000);
  });
  const run = async () => { const u = await get(); if (u && u.enabled) show(u); };
  setTimeout(run, 4000);
  setInterval(run, 6 * 3600 * 1000);
})();
