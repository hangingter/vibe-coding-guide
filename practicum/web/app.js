const form = document.querySelector('#shot-form');
const result = document.querySelector('#shot-result');

form.addEventListener('submit', (event) => {
  event.preventDefault();
  const fields = new FormData(form);
  const subject = fields.get('subject').trim();
  if (!subject) {
    result.textContent = '请输入画面主体。';
    form.elements.subject.focus();
    return;
  }

  const camera = form.elements.camera.selectedOptions[0].textContent;
  result.textContent = `${subject} · ${camera} · ${fields.get('seconds')} 秒`;
});
