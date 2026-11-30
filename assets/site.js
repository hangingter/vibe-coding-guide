const progressKey = 'vibe-coding-guide:video-progress';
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
  if (!/^#lesson-[1-7]$/.test(hash)) return;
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

const queueLab = document.querySelector('#queue-lab');
const queueSummary = document.querySelector('#queue-summary');
const queueItems = document.querySelector('#queue-items');
const taskStates = { queued: '等待', running: '运行', succeeded: '完成', failed: '失败' };
const jobs = [];
let nextJobId = 1;

function renderQueue() {
  const counts = { queued: 0, running: 0, succeeded: 0, failed: 0 };
  const rows = jobs.map((job) => {
    counts[job.status]++;
    const row = document.createElement('li');
    row.textContent = `任务 ${job.id} · ${taskStates[job.status]}`;
    if (job.status === 'failed') row.textContent += ' · 模拟生成接口超时';
    return row;
  });
  queueItems.replaceChildren(...rows);
  queueSummary.textContent = Object.entries(taskStates)
    .map(([state, label]) => `${label} ${counts[state]}`).join(' · ');
}

function startAvailableJobs() {
  const slots = 2 - jobs.filter((job) => job.status === 'running').length;
  for (const job of jobs.filter((job) => job.status === 'queued').slice(0, slots)) {
    job.status = 'running';
    job.timer = setTimeout(() => {
      job.status = job.shouldFail ? 'failed' : 'succeeded';
      startAvailableJobs();
    }, 2500);
  }
  renderQueue();
}

for (const button of queueLab.querySelectorAll('[data-enqueue]')) {
  button.addEventListener('click', () => {
    const shouldFail = button.dataset.enqueue === 'fail';
    const count = shouldFail ? 1 : 3;
    for (let index = 0; index < count; index++) {
      jobs.push({ id: nextJobId++, shouldFail, status: 'queued' });
    }
    startAvailableJobs();
  });
}
document.querySelector('#reset-queue').addEventListener('click', () => {
  for (const job of jobs) clearTimeout(job.timer);
  jobs.length = 0;
  nextJobId = 1;
  renderQueue();
});

const toolLab = document.querySelector('#tool-lab');
const chatAnswer = document.querySelector('#chat-answer');
const chatTrace = document.querySelector('#chat-trace');
const exampleShots = { 1: '雨中的纸船 · 低机位跟拍 · 5 秒' };

for (const button of toolLab.querySelectorAll('[data-chat-request]')) {
  button.addEventListener('click', () => {
    const request = button.dataset.chatRequest;
    if (request === 'greet') {
      chatAnswer.textContent = '你好！你可以问我分镜内容。';
      chatTrace.replaceChildren();
      chatTrace.hidden = true;
      return;
    }

    const id = Number(request);
    const result = exampleShots[id];
    const trace = [
      `模拟模型提出 get_shot({ id: ${id} })`,
      'Harness 校验 ID 后调用只读工具',
      result ? '工具返回实际分镜，交给模型组织回复' : '工具返回未找到，交给模型说明结果',
    ];
    chatTrace.replaceChildren(...trace.map((message) => {
      const step = document.createElement('li');
      step.textContent = message;
      return step;
    }));
    chatTrace.hidden = false;
    chatAnswer.textContent = result ? `分镜 ${id}：${result}` : `找不到分镜 ${id}。`;
  });
}
toolLab.hidden = false;
