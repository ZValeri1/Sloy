const picker = document.querySelector('.material-picker');

if (picker) {
  try {
    const selected = sessionStorage.getItem('sloy-material');
    const input = [...picker.querySelectorAll('input[name=material]')].find(item => item.value === selected);
    if (input) input.checked = true;
  } catch {
    // The radio group also works without storage.
  }

  picker.addEventListener('change', event => {
    if (event.target.name !== 'material') return;
    try {
      sessionStorage.setItem('sloy-material', event.target.value);
    } catch {
      // The order form still submits the current selection.
    }
  });
}
