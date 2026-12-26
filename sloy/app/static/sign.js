import { loadViewer, showQuote, setAlerts, LANG } from './ui.js';
import { mountOrderForm } from './order.js';

const S = window.STR;
const form = document.getElementById('sign-form');
const viewerP = loadViewer(document.getElementById('viewer'));   // 3D грузится параллельно, цена не ждёт
const msg = document.getElementById('viewer-msg');
let lastBodies = [];

function readParams() {
  const fd = new FormData(form);
  const v = (k) => fd.get(k);
  const colors = {};
  for (const part of ['base', 'text', 'text2', 'border']) colors[part] = v('c-' + part);
  return {
    params: {
      kind: v('kind'), line1: v('line1'), line2: v('line2'), font: v('font'),
      letter_mm: +v('letter_mm'), shape: v('shape'), style: v('style'), border_mm: +v('border_mm'),
      base_mm: v('kind') === 'keychain' ? 2.4 : 3.0, colors,
    },
    quantity: Math.max(1, Math.min(500, parseInt(v('quantity') || '1', 10) || 1)),
  };
}

function syncUi() {
  const p = readParams().params;
  document.getElementById('letter_mm_o').textContent = p.letter_mm;
  document.getElementById('border_mm_o').textContent = p.border_mm;
  document.querySelector('[data-color-row="text2"]').hidden = !p.line2.trim();
  document.querySelector('[data-color-row="border"]').hidden = !(p.border_mm > 0);
}

let timer = null, seq = 0;
async function update() {
  const my = ++seq;
  msg.textContent = S.updating; msg.hidden = false;
  try {
    const r = await fetch('/api/sign/preview', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(readParams()),
    });
    const j = await r.json();
    if (my !== seq) return;
    if (!r.ok) {
      setAlerts('alerts', [{ kind: 'err', text: j.error || r.statusText }]);
      return;
    }
    const warns = (j.warnings || []).map(w => ({ text: S['warn_' + w] || w }));
    setAlerts('alerts', warns);
    if (j.bodies) {
      showQuote(j.estimate, LANG, S.per_piece);
      const sameShape = lastBodies.length === j.bodies.length &&
        lastBodies.every((b, i) => b.url === j.bodies[i].url);
      lastBodies = j.bodies;
      viewerP.then(viewer => {
        if (my !== seq) return;
        if (sameShape) j.bodies.forEach((b, i) => viewer.setColor(i, b.color));
        else viewer.show(j.bodies);
      });
    }
  } catch (e) {
    setAlerts('alerts', [{ kind: 'err', text: String(e) }]);
  } finally {
    if (my === seq) msg.hidden = true;
  }
}

function schedule() {
  syncUi();
  clearTimeout(timer);
  timer = setTimeout(update, 250);
}

form.addEventListener('input', schedule);
form.addEventListener('change', schedule);
form.addEventListener('submit', (e) => e.preventDefault());
syncUi();
update();

mountOrderForm(() => ({ kind: 'sign', ...readParams() }));
