const $ = id => document.getElementById(id);
const draft = $('draft');
const submit = document.querySelector('button[type=submit]');
function updateDraft() {
  $('clear').hidden = !draft.value;
  submit.disabled = !draft.value.trim();
}

function saveDraft() {
  updateDraft();
  try {
    if (draft.value) localStorage.setItem('draft', draft.value);
    else localStorage.removeItem('draft');
    $('saved').textContent = draft.value ? 'Сохранено локально' : 'Черновик стёрт';
  } catch {
    $('saved').textContent = 'Не удалось сохранить';
  }
}

draft.oninput = saveDraft;
$('clear').onclick = () => { draft.value = ''; saveDraft(); draft.focus(); };
document.querySelector('form').onsubmit = async event => {
  event.preventDefault();
  const query = draft.value.trim();
  if (!query) return;
  const url = new URL('https://yandex.ru/search/');
  url.searchParams.set('text', query);
  await chrome.tabs.create({url: url.href});

};

draft.value = localStorage.getItem('draft') || '';
updateDraft();
draft.setSelectionRange(draft.value.length, draft.value.length);
