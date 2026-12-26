// Форма заказа: одна на все страницы. getPayload() возвращает часть заказа
// про изделие (kind, params, quantity...), форма добавляет контакты.
import { setAlerts } from './ui.js';

export function mountOrderForm(getPayload) {
  const form = document.getElementById('order-form');
  const openBtn = document.getElementById('to-order');
  const delivery = document.getElementById('o-delivery');
  const addr = document.getElementById('o-addr');

  const syncAddr = () => { addr.hidden = delivery.value === 'pickup'; };
  delivery.addEventListener('change', syncAddr);
  syncAddr();

  openBtn?.addEventListener('click', () => {
    form.hidden = false;
    form.scrollIntoView({ behavior: 'smooth', block: 'start' });
    setTimeout(() => document.getElementById('o-name').focus({ preventScroll: true }), 400);
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    const fd = new FormData(form);
    const material = fd.get('material') || 'PLA';
    fd.delete('material');
    const contact = Object.fromEntries(fd.entries());
    contact.consent = document.getElementById('o-consent').checked;
    const btn = document.getElementById('o-submit');
    btn.disabled = true;
    try {
      const payload = { ...getPayload(), material, contact };
      const r = await fetch('/api/order', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload),
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) {
        setAlerts('order-alerts', [{ kind: 'err', text: j.error || window.STR_ORDER_ERR || 'Error' }]);
        btn.disabled = false;
        return;
      }
      location.href = j.url;
    } catch (err) {
      setAlerts('order-alerts', [{ kind: 'err', text: String(err) }]);
      btn.disabled = false;
    }
  });
}
