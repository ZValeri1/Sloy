import { loadViewer, showQuote, setAlerts, LANG } from './ui.js';
import { mountOrderForm } from './order.js';

const S = window.STR;
const input = document.getElementById('model');
const drop = document.getElementById('drop');
let token = window.UPLOAD || '';
let viewer = null, loaded = false;

const color = () => document.querySelector('input[name=color]:checked');
const params = () => ({
  scale: +document.getElementById('scale').value || 100,
  quantity: Math.max(1, parseInt(document.getElementById('qty').value || '1', 10) || 1),
});

async function send(file) {
  if (!file) return;
  document.getElementById('fname').textContent = file.name;
  const fd = new FormData();
  fd.append('model', file);
  const r = await fetch('/api/upload', { method: 'POST', body: fd });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) {
    setAlerts('alerts', [{ kind: 'err', text: j.error === 'not_stl' ? 'STL?' : (j.error || r.statusText) }]);
    return;
  }
  token = j.token; loaded = false;
  history.replaceState(null, '', j.url);
  refresh();
}

input.addEventListener('change', () => send(input.files[0]));
['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.add('drag'); }));
['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, e => { e.preventDefault(); drop.classList.remove('drag'); }));
drop.addEventListener('drop', e => send(e.dataTransfer.files[0]));

async function refresh() {
  if (!token) return;
  const r = await fetch(`/api/upload/${token}?${new URLSearchParams(params())}`);
  if (!r.ok) return;
  const j = await r.json();
  document.getElementById('opts').hidden = false;
  document.getElementById('to-order').hidden = false;
  document.getElementById('fname').textContent = j.filename;
  const alerts = [];
  if (!j.watertight) alerts.push({ text: S.upload_not_watertight });
  if (!j.estimate.fits_bed) alerts.push({ kind: 'err', text: S.upload_too_big });
  setAlerts('alerts', alerts);
  if (!viewer) { document.getElementById('empty')?.remove(); viewer = await loadViewer(document.getElementById('viewer')); }
  if (!loaded) { await viewer.show([{ url: j.model_url, color: color().dataset.hex }], { force: true }); loaded = true; }
  showQuote(j.estimate, LANG, S.per_piece);
}

for (const id of ['scale', 'qty']) document.getElementById(id).addEventListener('input', refresh);
document.querySelectorAll('input[name=color]').forEach(el =>
  el.addEventListener('change', () => viewer && viewer.setColor(0, color().dataset.hex)));

refresh();
mountOrderForm(() => ({ kind: 'upload', upload: token, color: color().value, ...params() }));
