const form = document.querySelector('#request');
const mode = document.querySelector('#mode');
const modeHelp = document.querySelector('#mode-help');
const photo = document.querySelector('#photo');
const photoPreview = document.querySelector('#photo-preview');
const start = document.querySelector('#start');
const example = document.querySelector('#example');
const status = document.querySelector('#status');
const progress = document.querySelector('#progress');
const download = document.querySelector('#download');
const print = document.querySelector('#print');
const printStatus = document.querySelector('#print-status');
const previewActions = document.querySelector('#preview-actions');
const reset = document.querySelector('#reset');
const orbitHelp = document.querySelector('#orbit-help');
const placeholder = document.querySelector('#placeholder');
const viewport = document.querySelector('#viewport');
const previewColors = document.querySelector('#preview-colors');
const colorButtons = [...previewColors.querySelectorAll('button[data-color]')];
let busy = false;
let photoUrl;
let viewer;

const stages = {
  PENDING: 'В очереди',
  IN_PROGRESS: 'Построение модели',
  SAVING: 'Сохранение файлов',
  SUCCEEDED: 'Модель готова'
};

async function request(url, options) {
  const response = await fetch(url, { ...options, signal: AbortSignal.timeout(35_000) });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.message || body?.error || `Ошибка сервера (HTTP ${response.status}).`);
  }
  return response.json();
}

request('/api/config').then(({ liveEnabled }) => {
  mode.disabled = !liveEnabled || busy;
  mode.options[1].disabled = !liveEnabled;
  mode.options[1].textContent = liveEnabled ? 'Генерация через Meshy' : 'Генерация через Meshy недоступна';
}).catch(() => {
  showStatus('Не удалось загрузить настройки сервера.', true);
});

function showStatus(message, error = false) {
  status.textContent = message;
  status.dataset.error = error;
}

function controls() {
  mode.disabled = busy || mode.options[1].disabled;
  photo.disabled = busy;
  example.hidden = mode.value === 'live';
  example.disabled = busy;
  start.disabled = busy || photo.files.length === 0;
  start.textContent = mode.value === 'live' ? 'Построить модель' : 'Загрузить фото';
}

mode.addEventListener('change', () => {
  modeHelp.textContent = mode.value === 'demo'
    ? 'В деморежиме используется готовая модель. Фото остаётся на компьютере.'
    : 'Фото будет отправлено в Meshy. Генерация расходует кредиты владельца ключа.';
  controls();
});

photo.addEventListener('change', () => {
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  const file = photo.files[0];
  photoUrl = file ? URL.createObjectURL(file) : null;
  photoPreview.hidden = !photoUrl;
  if (photoUrl) photoPreview.src = photoUrl;
  controls();
});

form.addEventListener('submit', event => {
  event.preventDefault();
  if (photo.files[0]) run(mode.value === 'demo', photo.files[0]);
});
example.addEventListener('click', () => run(true));
reset.addEventListener('click', () => viewer?.reset());
for (const button of colorButtons) {
  button.addEventListener('click', () => {
    viewer?.setColor(button.dataset.color);
    for (const option of colorButtons) {
      option.setAttribute('aria-pressed', String(option === button));
    }
  });
}

print.addEventListener('click', async () => {
  busy = true;
  controls();
  print.disabled = true;
  printStatus.hidden = false;
  printStatus.textContent = 'Готовим модель для заказа…';
  try {
    const response = await fetch(download.href, { signal: AbortSignal.timeout(35_000) });
    if (!response.ok) throw new Error('Файл модели недоступен.');
    const model = await response.blob();
    if (model.size > 50 * 1024 * 1024) throw new Error('Для заказа нужен STL до 50 МБ.');
    const body = new FormData();
    body.append('model', model, 'sloy-model.stl');
    const { url } = await request('/api/upload', { method: 'POST', body });
    location.assign(url);
  } catch (error) {
    printStatus.textContent = error.name === 'TimeoutError' ? 'Сервис заказов не ответил вовремя.' : error.message;
    busy = false;
    print.disabled = false;
    controls();
  }
});

async function run(demo, file) {
  if (busy) return;
  if (file?.size > 8 * 1024 * 1024) {
    showStatus('Лимит файла — 8 МБ.', true);
    return;
  }
  busy = true;
  controls();
  viewer?.dispose();
  viewer = null;
  previewColors.hidden = true;
  previewActions.hidden = true;
  printStatus.hidden = true;
  print.disabled = false;
  reset.hidden = true;
  orbitHelp.hidden = true;
  placeholder.hidden = false;
  placeholder.textContent = 'Готовим модель';
  showStatus(file ? 'Загрузка фото…' : 'Запуск примера…');
  try {
    const data = new FormData();
    data.append('demo', demo);
    if (file) data.append('photo', file);
    let task = await request('/api/models', {
      method: 'POST',
      headers: { 'X-Sloy-Client': 'photo' },
      body: data
    });
    progress.hidden = false;
    while (['PENDING', 'IN_PROGRESS', 'SAVING'].includes(task.status)) {
      showStatus(task.message || `${stages[task.status]} · ${task.progress}%`);
      progress.value = task.progress;
      await new Promise(resolve => setTimeout(resolve, demo ? 700 : 2500));
      task = await request(`/api/models/${task.id}`);
    }
    if (task.status !== 'SUCCEEDED') throw new Error(task.message || 'Не удалось построить модель.');

    showStatus(demo ? 'Готовая модель из демопримера' : stages.SUCCEEDED);
    download.href = task.stlUrl;
    previewActions.hidden = false;
    placeholder.textContent = 'Открываем GLB…';
    try {
      const { showModel } = await import('./preview.js?v=2');
      viewer = await showModel(viewport, task.glbUrl);
      placeholder.hidden = true;
      for (const option of colorButtons) {
        option.setAttribute('aria-pressed', String(option.dataset.color === ''));
      }
      previewColors.hidden = false;
      reset.hidden = false;
      orbitHelp.hidden = false;
    } catch (error) {
      console.error(error);
      placeholder.textContent = 'Не удалось открыть 3D-превью. STL доступен для скачивания.';
    }
  } catch (error) {
    showStatus(error.name === 'TimeoutError' ? 'Сервер не ответил вовремя.' : error.message, true);
    placeholder.textContent = 'Загрузите фото или запустите пример';
  } finally {
    progress.hidden = true;
    busy = false;
    controls();
  }
}
