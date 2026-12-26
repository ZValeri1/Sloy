// Помощники страниц без 3D: цена, предупреждения, загрузка просмотрщика.
export function fmtSize(s) { return s.map(v => Math.round(v)).join(' × ') + ' мм'; }

export function fmtHours(h, lang) {
  const m = Math.max(1, Math.round(h * 60));
  if (m < 60) return lang === 'en' ? `${m} min` : `${m} мин`;
  const hh = Math.floor(m / 60), mm = m % 60;
  return lang === 'en' ? `${hh} h ${mm} min` : `${hh} ч ${mm} мин`;
}

export function showQuote(est, lang, perPiece) {
  const q = document.getElementById('quote');
  q.hidden = false;
  const cur = lang === 'en' ? ' RUB' : ' ₽';
  document.getElementById('q-size').textContent =
    lang === 'en' ? fmtSize(est.size_mm).replace('мм', 'mm') : fmtSize(est.size_mm);
  document.getElementById('q-grams').textContent = (lang === 'en' ? '' : '') +
    `${est.grams} ${lang === 'en' ? 'g' : 'г'}${est.quantity > 1 ? (lang === 'en' ? ' each' : ' / шт.') : ''}`;
  document.getElementById('q-hours').textContent = fmtHours(est.hours, lang);
  document.getElementById('q-total').textContent = Math.round(est.total).toLocaleString('ru-RU') + cur;
  document.getElementById('q-unit').textContent = est.quantity > 1
    ? `${Math.round(est.unit_price)}${cur} ${perPiece}` : '';
}

export function setAlerts(id, list) {
  const box = document.getElementById(id);
  box.innerHTML = '';
  for (const a of list) {
    const d = document.createElement('div');
    d.className = 'alert' + (a.kind ? ' ' + a.kind : '');
    d.textContent = a.text;
    box.appendChild(d);
  }
}

export const LANG = document.documentElement.lang || 'ru';

// three.js грузится с CDN; если он недоступен, цена и заказ всё равно работают.
export async function loadViewer(el) {
  try {
    const timeout = new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), 20000));
    const { createViewer } = await Promise.race([import('./viewer.js'), timeout]);
    return createViewer(el);
  } catch (e) {
    const d = document.createElement('div');
    d.className = 'empty';
    d.textContent = LANG === 'en' ? '3D preview failed to load. The price is still correct.'
      : 'Не удалось загрузить 3D-просмотр. Цена считается как обычно.';
    el.querySelector('.empty')?.remove();
    el.appendChild(d);
    return { show: async () => {}, setColor: () => {} };
  }
}
