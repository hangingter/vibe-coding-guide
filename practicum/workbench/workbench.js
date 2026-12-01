const studio = document.querySelector('#studio');
const form = document.querySelector('#create-job');
const approval = document.querySelector('#approval');
const quote = document.querySelector('#quote');
const submit = document.querySelector('#submit');
const review = document.querySelector('#review');
const refresh = document.querySelector('#refresh');
const account = document.querySelector('#account');
const task = document.querySelector('#task');
const preview = document.querySelector('#preview');

const formats = {queued: '排队中', running: '生成中', succeeded: '已完成',
  failed: '失败，已释放预留额度', review: '待核对，暂时保留预留额度'};
const errorMessages = {INSUFFICIENT_CREDITS: '练习额度不足。',
  IDEMPOTENCY_CONFLICT: '该请求编号已经绑定了另一份内容。'};
let state = null;
let previewUrl = '';
let timer;
let scope = 0;

function key() {
  return `rainlane-job:${studio.value}`;
}

function resetPreview() {
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = '';
  preview.removeAttribute('src');
  preview.hidden = true;
}

function save() {
  try {
    if (state) sessionStorage.setItem(key(), JSON.stringify(state));
    else sessionStorage.removeItem(key());
  } catch {
    // The current tab can still finish its in-memory task.
  }
}

function load() {
  try {
    return JSON.parse(sessionStorage.getItem(key()) || 'null');
  } catch {
    return null;
  }
}

async function api(path, signalStudio, options) {
  return fetch(path, {
    signal: AbortSignal.timeout(5000),
    ...options,
    headers: {'Authorization': `Bearer local-${signalStudio}`, ...options?.headers},
  });
}

async function showBalance(version, owner) {
  try {
    const response = await api('/v1/account', owner);
    if (!response.ok) throw Error('account unavailable');
    const data = await response.json();
    if (version === scope) account.textContent = `可用练习额度 ${data.available_units}`;
  } catch {
    if (version === scope) account.textContent = '暂时无法读取额度。';
  }
}

function clearPoll() {
  clearTimeout(timer);
  refresh.hidden = true;
}

async function follow(version, owner) {
  if (version !== scope) return;
  clearPoll();
  const path = state?.path;
  if (!path) return;
  try {
    const response = await api(path, owner);
    if (!response.ok) throw Error('job unavailable');
    const data = await response.json();
    if (version !== scope) return;
    task.textContent = `${formats[data.status] || '未知状态'} · 尝试 ${data.attempt} · ${data.id}`;
    if (data.status === 'queued' || data.status === 'running') {
      timer = setTimeout(() => follow(version, owner), 550);
      return;
    }
    showBalance(version, owner);
    if (data.status === 'succeeded') {
      const video = await api(data.media_url, owner);
      if (!video.ok) throw Error('media unavailable');
      const blob = await video.blob();
      if (version !== scope) return;
      resetPreview();
      previewUrl = URL.createObjectURL(blob);
      preview.src = previewUrl;
      preview.hidden = false;
    }
  } catch {
    if (version !== scope) return;
    task.textContent = '查询或读取样片失败，保留原任务。';
    refresh.hidden = false;
  }
}

function renderApproval() {
  approval.hidden = !state || Boolean(state.path);
  submit.disabled = false;
  if (approval.hidden) return;
  const {subject, camera, duration_seconds: seconds} = state.payload;
  quote.textContent = `${subject} · ${camera} · ${seconds} 秒 · 预留 ${Math.floor(seconds / 2) + 1} 个练习单位`;
}

function selectStudio() {
  try { sessionStorage.setItem('rainlane-studio', studio.value); } catch {}
  scope++;
  clearPoll();
  resetPreview();
  state = load();
  task.textContent = '暂无任务。';
  account.textContent = '正在读取额度…';
  renderApproval();
  showBalance(scope, studio.value);
  if (state?.path) follow(scope, studio.value);
}

form.addEventListener('submit', (event) => {
  event.preventDefault();
  if (submit.disabled) return;
  const fields = new FormData(form);
  const subject = fields.get('subject').trim();
  if (!subject) {
    task.textContent = '请输入画面主体。';
    form.elements.subject.focus();
    return;
  }
  if (state && !state.path && state.unknown) {
    task.textContent = '上一笔提交结果未知，请先用原请求重试。';
    return;
  }
  scope++;
  clearPoll();
  resetPreview();
  task.textContent = '正在确认新分镜。';
  state = {intent: crypto.randomUUID(), payload: {subject, camera: fields.get('camera'),
    duration_seconds: Number(fields.get('seconds'))}};
  save();
  renderApproval();
  showBalance(scope, studio.value);
});

submit.addEventListener('click', async () => {
  if (!state || state.path) return;
  const version = scope;
  const owner = studio.value;
  state.unknown = true;
  save();
  studio.disabled = true;
  submit.disabled = true;
  review.disabled = true;
  task.textContent = '正在提交…';
  try {
    const response = await api('/v1/jobs', owner, {method:'POST',
      headers: {'Content-Type': 'application/json', 'Idempotency-Key': state.intent},
      body: JSON.stringify(state.payload)});
    const data = await response.json();
    if (version !== scope) return;
    if (response.status === 202) {
      state.path = data.status_url;
      delete state.unknown;
      save();
      renderApproval();
      follow(version, owner);
      showBalance(version, owner);
    } else if (response.status >= 400 && response.status < 500) {
      delete state.unknown;
      save();
      task.textContent = errorMessages[data.code] || '请求被拒绝，请核对参数。';
    } else {
      throw Error('unknown acceptance');
    }
  } catch {
    if (version === scope) task.textContent = '提交结果未知。请点「确认并提交」使用原编号重试。';
  } finally {
    studio.disabled = false;
    submit.disabled = false;
    review.disabled = false;
  }
});

studio.addEventListener('change', selectStudio);
refresh.addEventListener('click', () => follow(scope, studio.value));
try {
  if (sessionStorage.getItem('rainlane-studio') === 'b') studio.value = 'b';
} catch {}
selectStudio();
