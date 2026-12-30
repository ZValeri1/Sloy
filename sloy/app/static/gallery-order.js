import { mountOrderForm } from './order.js';
import { LANG, setAlerts, showQuote } from './ui.js';

const section = document.querySelector('#gallery-order');
const height = new URLSearchParams(location.search).get('height_mm') ?? section.dataset.height;
const response = await fetch('/api/gallery/ninja-bust?' + new URLSearchParams({ height_mm: height }))
  .catch(() => null);
if (response?.ok) {
  const model = await response.json();
  showQuote(model.estimate, LANG, section.dataset.perPiece);
  document.querySelector('#q-size').textContent =
    model.estimate.size_mm.join(' × ') + (LANG === 'en' ? ' mm' : ' мм');
  window.STR_ORDER_ERR = section.dataset.orderError;
  mountOrderForm(() => ({ kind: 'gallery', model: model.id, height_mm: model.height_mm }));
  document.querySelector('#to-order').hidden = false;
} else {
  setAlerts('alerts', [{ kind: 'err', text: section.dataset.error }]);
}
