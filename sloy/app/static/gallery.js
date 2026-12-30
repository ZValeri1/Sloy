const detail = document.querySelector('#gallery-detail');
const lightbox = document.querySelector('#gallery-lightbox');
const fullPhoto = lightbox.querySelector('img');

detail.addEventListener('click', () => {
  fullPhoto.src = detail.querySelector('img').src;
  lightbox.showModal();
});

const openSizing = document.querySelector('#gallery-size-open');
if (openSizing) {
  const dialog = document.querySelector('#gallery-sizing');
  const preview = document.querySelector('#gallery-model-status');
  const loadingText = preview.textContent;
  let loading, viewer;

  openSizing.addEventListener('click', () => {
    dialog.showModal();
    if (loading) return;
    preview.textContent = loadingText;
    loading = initSizing(async () => {
      const { createViewer } = await import('./viewer.js?v=2');
      viewer ??= createViewer(document.querySelector('#gallery-model'));
      return viewer;
    }).then(() => { preview.hidden = true; }).catch(() => {
      preview.textContent = preview.dataset.error;
      loading = null;
    });
  });
}

async function initSizing(getViewer) {
  const controls = document.querySelector('#gallery-size-controls');
  const inputs = [...controls.querySelectorAll('input')];
  const status = document.querySelector('#gallery-size-status');
  const next = document.querySelector('#gallery-continue');
  let height = Number(controls.dataset.height);
  const response = await fetch('/api/gallery/ninja-bust?' + new URLSearchParams({ height_mm: height }));
  if (!response.ok) throw new Error('Gallery model is unavailable.');
  const { source_size_mm: sizes, max_height_mm: maximum, scale } = await response.json();
  const viewer = await getViewer();
  await viewer.show([{ url: '/static/gallery-ninja-preview.stl', color: '#315b79' }], { force: true, scale });

  function update(editing = null) {
    const ratio = height / sizes[2];
    inputs.forEach((input, i) => {
      if (input !== editing) input.value = (sizes[i] * ratio).toFixed(1);
    });
    viewer.setScale(ratio);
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
}
