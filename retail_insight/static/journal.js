'use strict';
const vault = (() => {
  const slot = 'ri-encrypted-journal-v2';
  const fields = {
    incident: 'Incident date and time',
    caseName: 'Case name',
    people: 'People involved',
    witnesses: 'Witnesses',
    observations: 'Direct observations',
    quotes: 'Exact quotations',
    interpretations: 'Personal interpretations',
    evidence: 'Evidence references',
    response: 'Management responses',
    assistance: 'Requested assistance',
    numbers: 'Case numbers',
    followup: 'Follow-up date',
    policy: 'Related policies',
    status: 'Status',
    correction: 'Correction or follow-up to entry',
  };
  const encode = (s) => new TextEncoder().encode(s),
    b64 = (a) => {
      let s = '';
      for (const b of new Uint8Array(a)) s += String.fromCharCode(b);
      return btoa(s);
    },
    bytes = (s) => Uint8Array.from(atob(s), (b) => b.charCodeAt(0)),
    random = (n) => crypto.getRandomValues(new Uint8Array(n));
  let key,
    salt,
    records = [],
    timer,
    generation = 0,
    original = null;
  function lock() {
    clearTimeout(timer);
    key = null;
    salt = null;
    records = [];
    generation++;
    original = null;
    if (document.getElementById('journal')) locked();
  }
  function touch() {
    if (key) {
      clearTimeout(timer);
      timer = setTimeout(lock, 180000);
    }
  }
  for (const event of ['keydown', 'pointerdown', 'input', 'scroll'])
    addEventListener(event, touch, { passive: true });
  addEventListener('pagehide', lock);
  addEventListener('storage', (e) => {
    if (e.key === slot || !e.key) lock();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) lock();
  });
  async function derive(pass, salt) {
    const raw = await crypto.subtle.importKey('raw', encode(pass), 'PBKDF2', false, ['deriveKey']);
    return crypto.subtle.deriveKey(
      { name: 'PBKDF2', salt, iterations: 600000, hash: 'SHA-256' },
      raw,
      { name: 'AES-GCM', length: 256 },
      false,
      ['encrypt', 'decrypt'],
    );
  }
  async function persist(list) {
    const g = generation,
      iv = random(12);
    const raw = encode(JSON.stringify(list));
    if (raw.length > 1800000) throw Error('Journal full. Export a backup first.');
    const data = await crypto.subtle.encrypt(
      { name: 'AES-GCM', iv, additionalData: encode('Retail Insight 2') },
      key,
      raw,
    );
    if (g !== generation || localStorage.getItem(slot) !== original)
      throw Error('Journal changed. Unlock again.');
    const value = JSON.stringify({
      version: 2,
      salt: b64(salt),
      iv: b64(iv),
      ciphertext: b64(data),
    });
    localStorage.setItem(slot, value);
    original = value;
    records = list;
    touch();
  }
  async function unlock(backup = null) {
    const g = generation,
      pass = $('pass').value,
      prev = localStorage.getItem(slot),
      source = backup ?? prev;
    if (pass.length < 12) throw Error('Use at least 12 characters.');
    $('pass').value = '';
    let k,
      s,
      rows = [];
    try {
      const obj = source === null ? null : JSON.parse(source);
      if (
        source !== null &&
        (obj?.version !== 2 || bytes(obj.salt).length !== 16 || bytes(obj.iv).length !== 12)
      )
        throw Error();
      s = obj ? bytes(obj.salt) : random(16);
      k = await derive(pass, s);
      if (obj) {
        const data = await crypto.subtle.decrypt(
          { name: 'AES-GCM', iv: bytes(obj.iv), additionalData: encode('Retail Insight 2') },
          k,
          bytes(obj.ciphertext),
        );
        rows = JSON.parse(new TextDecoder().decode(data));
        if (
          !Array.isArray(rows) ||
          !rows.every(
            (r) =>
              typeof r.incident === 'string' &&
              typeof r.caseName === 'string' &&
              Object.values(r).every((x) => typeof x === 'string'),
          )
        )
          throw Error();
      }
    } catch {
      throw Error('Passphrase or encrypted backup is invalid. No changes made.');
    }
    if (g !== generation) return;
    if (backup && prev && !confirm('Replace this browser’s journal with the verified backup?'))
      return;
    key = k;
    salt = s;
    original = prev;
    records = rows;
    try {
      if (backup || !prev) await persist(rows);
      touch();
      draw();
    } catch (e) {
      lock();
      throw e;
    }
  }
  function backup() {
    download('journal.encrypted.json', localStorage.getItem(slot));
  }
  function locked() {
    const dest = $('journal');
    if (!dest) return;
    if (!crypto.subtle) {
      dest.innerHTML = alertBox('A secure browser context is required. Journal unavailable.');
      return;
    }
    const exists = !!localStorage.getItem(slot);
    dest.innerHTML =
      box(
        '<h2>' +
          (exists ? 'Unlock journal' : 'Create an encrypted journal') +
          '</h2>' +
          small(
            'One encrypted vault per browser profile on this site. Use a private device. Locking is automatic when hidden or after 3 minutes of inactivity. Unsaved edits will close.',
          ) +
          alertBox(
            'There is no passphrase recovery. Clearing site data or losing access to this app can make records inaccessible. Keep an encrypted backup.',
          ) +
          field(
            'pass',
            'Passphrase (12+ characters)',
            '',
            'password',
            'autocomplete="off" minlength="12"',
          ) +
          '<div class="row">' +
          btn('unlock', exists ? 'Unlock' : 'Create journal', 'main') +
          (exists ? btn('backup', 'Encrypted backup') : '') +
          '</div>',
      ) +
      detail(
        'Restore encrypted backup',
        small(
          'Enter the backup passphrase above, select the backup, then restore. A failed check leaves your current journal unchanged.',
        ) +
          field('backupFile', 'Encrypted JSON', '', 'file', 'accept=".json"') +
          btn('restoreBackup', 'Restore backup'),
      );
    on('unlock', () => unlock());
    on('backup', backup);
    on('restoreBackup', async () => {
      const f = $('backupFile').files[0];
      if (!f || f.size > 3000000) throw Error('Select an encrypted journal backup.');
      await unlock(await f.text());
    });
  }
  function draw() {
    const rows = records.slice().sort((a, b) => a.incident.localeCompare(b.incident));
    $('journal').innerHTML =
      `<div class="row noprint">${btn('lock', 'Lock now', 'main')}${btn('backup', 'Encrypted backup')}</div>${small('Unlocked locally · ' + records.length + ' entries')}` +
      detail(
        'Add incident or correction',
        '<form autocomplete="off" id="incidentForm">' +
          Object.entries(fields)
            .map(([k, v]) => {
              if (k === 'correction')
                return select('j_' + k, v, ['', ...records.map((r) => r.id + ' · ' + r.caseName)]);
              return field(
                'j_' + k,
                v,
                k === 'status' ? 'Open' : '',
                k === 'incident'
                  ? 'datetime-local'
                  : k === 'followup'
                    ? 'date'
                    : [
                          'observations',
                          'quotes',
                          'interpretations',
                          'response',
                          'assistance',
                        ].includes(k)
                      ? 'area'
                      : 'text',
                ['incident', 'caseName', 'observations'].includes(k)
                  ? 'required maxlength="5000"'
                  : 'maxlength="5000"',
              );
            })
            .join('') +
          '<button class="main">Encrypt and save</button></form>',
        !rows.length,
      ) +
      '<h2>Chronology</h2><div class="noprint">' +
      btn('indexJournal', 'Find in unlocked entries') +
      '<div id="journalFind"></div></div><div id="timeline">' +
      rows
        .map((x) =>
          box(
            `<h3>${esc(x.caseName)} · ${esc(x.incident.replace('T', ' '))}</h3>${small(x.id + ' · created ' + x.created)}${Object.entries(
              fields,
            )
              .filter(([k]) => x[k] && !['incident', 'caseName'].includes(k))
              .map(([k, v]) => `<p class="preserve"><strong>${esc(v)}</strong><br>${esc(x[k])}</p>`)
              .join('')}`,
          ),
        )
        .join('') +
      '</div>' +
      detail(
        'Export and delete',
        alertBox('Printing and plaintext exports expose readable personal information.') +
          '<div class="row">' +
          btn('plain', 'Export plaintext') +
          btn('print', 'Print chronology') +
          btn('erase', 'Delete local journal', 'danger') +
          '</div>',
      );
    on('indexJournal', () => {
      let index = rows.map((r) => Object.values(r).join(' ').toLowerCase());
      $('journalFind').innerHTML =
        field('journalFilter', 'Filter in this tab', '', 'search', 'autocomplete="off"') +
        small('The temporary index clears when you lock the journal.');
      $('journalFilter').oninput = () => {
        const terms = val('journalFilter').toLowerCase().split(/\s+/);
        Array.from($('timeline').children).forEach(
          (el, i) => (el.hidden = !terms.every((t) => index[i].includes(t))),
        );
      };
      $('journalFilter').focus();
    });
    on(
      'incidentForm',
      async () => {
        const r = { created: new Date().toISOString(), id: 'E' + (records.length + 1) };
        for (const k in fields) r[k] = val('j_' + k);
        if (!r.caseName || !r.observations)
          throw Error('Enter a case name and direct observations.');
        await persist([...records, r]);
        draw();
        toast('Encrypted on this device');
      },
      'submit',
    );
    on('lock', lock);
    on('backup', backup);
    on('plain', () => {
      if (confirm('Export an unencrypted copy?')) download('journal-plaintext.json', rows);
    });
    on('print', () => window.print());
    on('erase', () => {
      if (confirm('Permanently remove this journal from this browser?')) {
        localStorage.removeItem(slot);
        lock();
      }
    });
  }
  return { lock, locked };
})();
window.vault = vault;
function journalPage() {
  $('main').innerHTML =
    heading('Personal Journal', 'Private on this device. No searches, uploads or model calls.') +
    '<div id="journal"></div>';
  vault.locked();
}
