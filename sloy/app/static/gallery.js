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
      const { createViewer } = await import('./viewer.js?v=3');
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
  const inputs = [...controls.querySelectorAll('input[type="number"]')];
  const status = document.querySelector('#gallery-size-status');
  const next = document.querySelector('#gallery-continue');
  const linked = document.querySelector('#gallery-proportions');
  const reset = document.querySelector('#gallery-size-reset');
  const height = Number(controls.dataset.height);
  const response = await fetch('/api/gallery/ninja-bust?' + new URLSearchParams({ height_mm: height }));
  if (!response.ok) throw new Error('Gallery model is unavailable.');
  const { source_size_mm: sizes, bed_mm: bed, estimate, scale } = await response.json();
  const viewer = await getViewer();
  await viewer.show([{ url: '/static/gallery-ninja-preview.stl', color: '#315b79' }], { force: true, scale });

  const original = sizes.map(size => size * scale);
  const originalDimensions = estimate.size_mm;
  const floor = bed.slice(0, 2).sort((a, b) => a - b);
  let dimensions = [...originalDimensions];
  let proportions = [...original];
  linked.checked = true;
  linked.disabled = false;
  reset.disabled = false;

  function update(editing = null) {
    inputs.forEach((input, i) => {
      if (input !== editing) input.value = dimensions[i].toFixed(1);
      input.removeAttribute('aria-invalid');
    });
    viewer.setScale(...dimensions.map((dimension, i) => dimension / sizes[i]));
    const [x_mm, y_mm, z_mm] = dimensions;
    next.href = '/gallery/ninja-bust?' + new URLSearchParams({ x_mm, y_mm, z_mm });
    next.hidden = false;
    status.textContent = '';
  }

  linked.addEventListener('change', () => {
    if (linked.checked) proportions = [...dimensions];
  });
  reset.addEventListener('click', () => {
    dimensions = [...originalDimensions];
    proportions = [...original];
    linked.checked = true;
    update();
  });
  inputs.forEach((input, i) => {
    input.disabled = false;
    input.addEventListener('input', () => {
      const value = input.valueAsNumber;
      const candidate = (linked.checked
        ? proportions.map(size => size * value / proportions[i])
        : dimensions.map((size, axis) => axis === i ? value : size)
      ).map(size => Math.round(size * 10) / 10);
      const valid = Number.isFinite(value) && value >= 0.1 && candidate.every(size => size >= 0.1);
      const fits = candidate[2] <= bed[2] && candidate.slice(0, 2).sort((a, b) => a - b)
        .every((axis, j) => axis <= floor[j]);
      if (!valid || !fits) {
        input.setAttribute('aria-invalid', 'true');
        next.hidden = true;
        status.textContent = valid ? controls.dataset.tooLarge : controls.dataset.invalid;
        return;
      }
      dimensions = candidate;
      update(input);
    });
    input.addEventListener('blur', () => {
      if (!input.hasAttribute('aria-invalid')) input.value = dimensions[i].toFixed(1);
    });
  });
  update();
}
