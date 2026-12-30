import { mountOrderForm } from './order.js';
import { LANG, setAlerts, showQuote } from './ui.js';

const section = document.querySelector('#gallery-order');
const selection = new URLSearchParams(location.search);
const axes = ['x_mm', 'y_mm', 'z_mm'];
const independent = axes.some(axis => selection.has(axis));
const query = independent
  ? new URLSearchParams(axes.map(axis => [axis, selection.get(axis) ?? '']))
  : new URLSearchParams({ height_mm: selection.get('height_mm') ?? section.dataset.height });
const response = await fetch('/api/gallery/ninja-bust?' + query)
  .catch(() => null);
if (response?.ok) {
  const model = await response.json();
  showQuote(model.estimate, LANG, section.dataset.perPiece);
  document.querySelector('#q-size').textContent =
    model.estimate.size_mm.join(' × ') + (LANG === 'en' ? ' mm' : ' мм');
  window.STR_ORDER_ERR = section.dataset.orderError;
  const dimensions = independent ? { size_mm: model.estimate.size_mm } : { height_mm: model.height_mm };
  mountOrderForm(() => ({ kind: 'gallery', model: model.id, ...dimensions }));
  document.querySelector('#to-order').hidden = false;
} else {
  const error = await response?.json().catch(() => null);
  setAlerts('alerts', [{ kind: 'err', text: LANG === 'ru' && error?.error || section.dataset.error }]);
}
