const demoForm = document.querySelector('#demo-form');
const demoInput = document.querySelector('#demo-input');
const demoList = document.querySelector('#demo-list');
const demoFeedback = document.querySelector('#demo-feedback');

demoForm.addEventListener('submit', (event) => {
  event.preventDefault();
  const task = demoInput.value.trim();
  if (!task) {
    demoFeedback.textContent = '请输入待办内容。';
    return;
  }

  const item = document.createElement('li');
  const label = document.createElement('label');
  const checkbox = document.createElement('input');
  checkbox.type = 'checkbox';
  label.append(checkbox, document.createTextNode(task));
  item.append(label);
  demoList.prepend(item);
  demoList.scrollTop = 0;
  demoForm.reset();
  demoInput.focus();
  demoFeedback.textContent = '已添加待办。';
});

const progressKey = 'vibe-coding-guide:progress';
const completionInputs = [...document.querySelectorAll('[data-complete]')];
const progress = document.querySelector('#course-progress');
const progressText = document.querySelector('#progress-text');

function readProgress() {
  try {
    const saved = JSON.parse(localStorage.getItem(progressKey) ?? '[]');
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

function updateProgress() {
  const completed = completionInputs.filter((input) => input.checked);
  progress.value = completed.length;
  progressText.textContent = `已完成 ${completed.length} / ${completionInputs.length}`;
  return completed.map((input) => input.dataset.complete);
}

const savedProgress = readProgress();
for (const input of completionInputs) {
  input.checked = savedProgress.includes(input.dataset.complete);
  input.closest('label').hidden = false;
  input.addEventListener('change', () => {
    const completed = updateProgress();
    try {
      localStorage.setItem(progressKey, JSON.stringify(completed));
    } catch {
      progressText.textContent += '（仅当前页面）';
    }
  });
}
updateProgress();
document.querySelector('#progress-box').hidden = false;

function openLesson(hash) {
  if (!/^#lesson-[1-6]$/.test(hash)) return;
  document.getElementById(hash.slice(1)).open = true;
}

for (const link of document.querySelectorAll('a[href^="#lesson-"]')) {
  link.addEventListener('click', () => openLesson(link.hash));
}
window.addEventListener('hashchange', () => openLesson(location.hash));
openLesson(location.hash);

if (navigator.clipboard?.writeText) {
  for (const prompt of document.querySelectorAll('.prompt')) {
    const code = prompt.querySelector('pre');
    const copy = document.createElement('button');
    copy.type = 'button';
    copy.textContent = '复制提示词';
    let resetLabel;
    copy.addEventListener('click', async () => {
      clearTimeout(resetLabel);
      try {
        await navigator.clipboard.writeText(code.textContent);
        copy.textContent = '已复制';
      } catch {
        copy.textContent = '请手动复制';
      }
      resetLabel = setTimeout(() => {
        copy.textContent = '复制提示词';
      }, 2000);
    });
    prompt.querySelector('figcaption').append(copy);
  }
}
