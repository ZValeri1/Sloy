import { loadViewer, showQuote, setAlerts, LANG } from './ui.js';
import { mountOrderForm } from './order.js';

const S = window.STR;
const input = document.getElementById('photo');
const drop = document.getElementById('drop');
const startBtn = document.getElementById('start');
const pv = document.getElementById('photo-preview');
const opts = document.getElementById('opts');
const toOrder = document.getElementById('to-order');
let viewer = null;
let job = window.JOB || '';
let loaded = false;

function choose(file) {
  if (!file) return;
  const dt = new DataTransfer();
  dt.items.add(file);
  input.files = dt.files;
  pv.src = URL.createObjectURL(file);
  pv.hidden = false;
  startBtn.disabled = false;
}
input.addEventListener('change', () => choose(input.files[0]));
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('drag'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('drag'); }));
drop.addEventListener('drop', e => choose(e.dataTransfer.files[0]));

document.getElementById('photo-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  if (!input.files[0]) return;
  startBtn.disabled = true;
  const fd = new FormData();
  fd.append('photo', input.files[0]);
  const r = await fetch('/api/photo', { method: 'POST', body: fd });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) { setAlerts('alerts', [{ kind: 'err', text: j.error || r.statusText }]); startBtn.disabled = false; return; }
  job = j.token;
  history.replaceState(null, '', j.url);
  poll();
});

const color = () => document.querySelector('input[name=color]:checked');
const params = () => ({
  height_mm: +document.getElementById('height').value,
  quantity: Math.max(1, parseInt(document.getElementById('qty').value || '1', 10) || 1),
});

async function poll() {
  const q = new URLSearchParams(params());
  const r = await fetch(`/api/photo/${job}?${q}`);
  if (!r.ok) return;
  const j = await r.json();
  if (j.status === 'queued') {
    setAlerts('alerts', [{ text: S.photo_queued.replace('{n}', j.position) }]);
    return setTimeout(poll, 3000);
  }
  if (j.status === 'running') {
    setAlerts('alerts', [{ text: S.photo_running }]);
    return setTimeout(poll, 3000);
  }
  if (j.status === 'failed') {
    setAlerts('alerts', [{ kind: 'err', text: S.photo_failed.replace('{e}', j.error || '?') }]);
    startBtn.disabled = false;
    return;
  }
  // готово
  document.getElementById('photo-form').hidden = true;
  opts.hidden = false;
  toOrder.hidden = false;
  const share = document.getElementById('share');
  share.href = location.href; share.textContent = location.href;
  const alerts = [{ kind: 'ok', text: S.photo_done }];
  if (!j.estimate.fits_bed) alerts.push({ kind: 'err', text: S.upload_too_big });
  setAlerts('alerts', alerts);
  if (!viewer) { document.getElementById('empty')?.remove(); viewer = await loadViewer(document.getElementById('viewer')); }
  if (!loaded) { await viewer.show([{ url: j.model_url, color: color().dataset.hex }], { force: true }); loaded = true; }
  showQuote(j.estimate, LANG, S.per_piece);
}

for (const el of [document.getElementById('height'), document.getElementById('qty')]) {
  el.addEventListener('input', () => job && loaded && poll());
}
document.querySelectorAll('input[name=color]').forEach(el =>
  el.addEventListener('change', () => viewer && viewer.setColor(0, color().dataset.hex)));

if (job) poll();

mountOrderForm(() => ({ kind: 'figurine', job, color: color().value, ...params() }));
