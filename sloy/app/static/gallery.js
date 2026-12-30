const detail = document.querySelector('#gallery-detail');
const lightbox = document.querySelector('#gallery-lightbox');
const fullPhoto = lightbox.querySelector('img');

detail.addEventListener('click', () => {
  fullPhoto.src = detail.querySelector('img').src;
  lightbox.showModal();
});

const openSizing = document.querySelector('#gallery-size-open');
if (openSizing) openSizing.addEventListener('click', initSizing);

function initSizing() {
  const dialog = document.querySelector('#gallery-sizing');
  dialog.showModal();
  openSizing.removeEventListener('click', initSizing);
  openSizing.addEventListener('click', () => dialog.showModal());

  const controls = document.querySelector('#gallery-size-controls');
  const inputs = [...controls.querySelectorAll('input')];
  const status = document.querySelector('#gallery-size-status');
  const next = document.querySelector('#gallery-continue');
  const preview = document.querySelector('#gallery-model-status');
  let viewer;
  let height = Number(controls.dataset.height);

  const model = fetch('/api/gallery/ninja-bust?' + new URLSearchParams({ height_mm: height }))
    .then(response => {
      if (!response.ok) throw new Error('Gallery model is unavailable.');
      return response.json();
    });

  model.then(({ source_size_mm: sizes, max_height_mm: maximum }) => {
    function update(editing = null) {
      const scale = height / sizes[2];
      inputs.forEach((input, i) => {
        if (input !== editing) input.value = (sizes[i] * scale).toFixed(1);
      });
      viewer?.setScale(scale);
      next.href = '/gallery/ninja-bust?' + new URLSearchParams({ height_mm: height });
    }

    inputs.forEach((input, i) => {
      input.disabled = false;
      input.addEventListener('input', () => {
        const proposed = Math.round(input.valueAsNumber / sizes[i] * sizes[2] * 10) / 10;
        const valid = Number.isFinite(proposed) && proposed >= 0.1 && proposed <= maximum;
        next.hidden = !valid;
        status.textContent = valid ? '' : controls.dataset.invalid;
        if (valid) {
          height = proposed;
          update(input);
        }
      });
      input.addEventListener('blur', () => {
        status.textContent = '';
        next.hidden = false;
        update();
      });
    });
    update();
    next.hidden = false;
  }).catch(() => { status.textContent = controls.dataset.loadError; });

  Promise.all([model, import('./viewer.js?v=2')]).then(async ([info, { createViewer }]) => {
    viewer = createViewer(document.querySelector('#gallery-model'));
    await viewer.show([{ url: '/static/gallery-ninja-preview.stl', color: '#315b79' }],
      { force: true, scale: info.scale });
    viewer.setScale(height / info.source_size_mm[2]);
    preview.hidden = true;
  }).catch(() => { preview.textContent = preview.dataset.error; });
}
