const byId = id => document.getElementById(id);
const form = byId('planner');
const outputs = byId('output');
const format = new Intl.NumberFormat('ru', { maximumFractionDigits: 5 });
let result = null;
let revision = 0;
let working = false;

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function field(title, name, value, type = 'number', step = 'any') {
  const label = el('label', title);
  const input = el('input');
  Object.assign(input, { name, value, type, step, required: true });
  label.append(input);
  return label;
}

function subject(data) {
  const row = el('div', undefined, 'triplet subject');
  row.append(
    field('Название', 'name', data.name, 'text'),
    field('Срок, день', 'deadline_day', data.deadline_day, 'number', '1'),
    field('Макс. балл', 'max_score', data.max_score),
  );
  byId('subjects').append(row);
}

function scenario(data) {
  const box = el('fieldset', undefined, 'scenario');
  const top = el('div', undefined, 'scenario-bar');
  const remove = el('button', '×', 'secondary');
  remove.type = 'button';
  remove.setAttribute('aria-label', 'Удалить сценарий');
  remove.onclick = () => {
    box.remove();
    numberScenarios();
    markChanged();
  };
  top.append(field('Название', 'name', data.name, 'text'), field('Вероятность', 'probability', data.probability), remove);
  const row = el('div', undefined, 'triplet');
  row.append(
    field('Предмет 1, ч', 'first', data.half_score_hours[0]),
    field('Предмет 2, ч', 'second', data.half_score_hours[1]),
    field('Отдача', 'focus_factor', data.focus_factor ?? 1),
  );
  box.append(el('legend'), top, row);
  byId('scenarios').append(box);
  numberScenarios();
}

function numberScenarios() {
  const boxes = Array.from(byId('scenarios').children);
  boxes.forEach((box, i) => {
    box.querySelector('legend').textContent = 'Сценарий ' + (i + 1);
    box.querySelector('button').disabled = boxes.length === 1;
  });
  byId('add-scenario').disabled = boxes.length >= 10;
}

function readForm() {
  const daily_hours = byId('hours').value.split(',').map(part => {
    if (!/^\d+$/.test(part.trim())) throw Error('Укажите целые дневные лимиты через запятую.');
    return Number(part);
  });
  const readRows = (id, transform) => Array.from(byId(id).children, row =>
    transform(Object.fromEntries(Array.from(row.querySelectorAll('input'), input => [input.name, input.value]))));
  return {
    daily_hours,
    subjects: readRows('subjects', ({ name, deadline_day, max_score }) =>
      ({ name, deadline_day: Number(deadline_day), max_score: Number(max_score) })),
    scenarios: readRows('scenarios', ({ name, probability, first, second, focus_factor }) =>
      ({ name, probability: Number(probability), half_score_hours: [Number(first), Number(second)],
        focus_factor: Number(focus_factor) })),
    method: byId('method').value,
    criterion: byId('criterion').value,
    tolerance: Number(byId('tolerance').value),
  };
}

function markChanged() {
  revision++;
  if (result) byId('previous').hidden = false;
  result = null;
  byId('download').disabled = true;
  byId('error').hidden = true;
  byId('status').textContent = 'Данные изменились. Пересчитайте план.';
}

function chart(data, run) {
  const panel = el('div');
  const graph = el('div', undefined, 'chart');
  const max = Math.max(1, ...data.daily_hours);
  run.schedule.forEach((hours, i) => {
    const row = el('div', undefined, 'chart-row');
    const bar = el('div', undefined, 'track');
    const label = data.subjects.map((subject, j) => subject + ' — ' + hours[j] + ' ч').join(', ');
    bar.setAttribute('role', 'img');
    bar.setAttribute('aria-label', label);
    bar.title = label;
    hours.forEach((h, j) => {
      const segment = el('span', undefined, j ? 'second' : 'first');
      segment.style.width = 100 * h / max + '%';
      bar.append(segment);
    });
    row.append(el('span', 'День ' + (i + 1)), bar, el('span', hours[0] + hours[1] + ' ч'));
    graph.append(row);
  });
  const keys = el('div', undefined, 'keys');
  data.subjects.forEach((subject, i) => {
    const key = el('span');
    key.append(el('i', undefined, i ? 'second' : 'first'), document.createTextNode(subject));
    keys.append(key);
  });
  panel.append(graph, keys);
  return panel;
}

function render(data) {
  const cards = [];
  for (const run of data.runs) {
    const card = el('article', undefined, 'card');
    const criterion = run.criterion === 'expected' ? 'Математическое ожидание' : 'Гарантированный результат';
    const method = run.schedule ? 'Беллман' : 'Метод ломаных';
    const metrics = el('div', undefined, 'metrics');
    for (const [label, value] of [
      ['Баллы по критерию', run.objective],
      ...data.subjects.map((subject, i) => [subject + ', ч', run.hours[i]]),
    ]) {
      const item = el('div', label, 'metric');
      item.append(el('strong', format.format(value)));
      metrics.append(item);
    }
    card.append(el('h3', criterion + ' · ' + method), metrics);
    if (run.schedule) card.append(chart(data, run));
    if (run.bounds) {
      const { lower, upper, gap, tolerance_reached: reached } = run.bounds;
      const interval = format.format(lower) + '–' + format.format(upper);
      card.append(el('p', 'Интервал максимума ' + interval + ' балла. Разрыв ' + format.format(gap) +
        ' балла. ' + (reached ? 'Точность достигнута.' : 'Точность не достигнута.'), 'hint'));
    }
    const details = el('details');
    const table = el('table');
    for (const [name, score] of Object.entries(run.scores.by_scenario)) {
      const row = table.insertRow();
      const label = el('th', name);
      label.scope = 'row';
      row.append(label, el('td', format.format(score)));
    }
    details.append(el('summary', 'Баллы по сценариям'), table);
    card.append(details);
    cards.push(card);
  }
  outputs.replaceChildren(...cards);
}

function showError(error) {
  byId('status').textContent = '';
  byId('error').textContent = error.message;
  byId('error').hidden = false;
}

function setBusy(value) {
  working = value;
  byId('submit').disabled = value;
  for (const preset of document.querySelectorAll('[data-example]')) preset.disabled = value;
}

async function calculate() {
  if (working) return;
  setBusy(true);
  const sentRevision = revision;
  byId('error').hidden = true;
  byId('status').textContent = 'Считаем…';
  result = null;
  byId('download').disabled = true;
  try {
    const response = await fetch('/solve', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(readForm()),
    });
    const data = await response.json();
    if (sentRevision !== revision) return;
    if (!response.ok) throw Error(data.error);
    render(data);
    byId('previous').hidden = true;
    result = data;
    byId('download').disabled = false;
    byId('status').textContent = 'Расчёт готов.';
  } catch (error) {
    if (sentRevision === revision) showError(error);
  } finally {
    setBusy(false);
  }
}

async function loadExample(name) {
  setBusy(true);
  try {
    const response = await fetch('/examples/' + name);
    if (!response.ok) throw Error('Пример не загрузился.');
    const data = await response.json();
    byId('hours').value = data.daily_hours.join(', ');
    byId('method').value = data.method;
    byId('criterion').value = data.criterion;
    byId('tolerance').value = data.tolerance;
    byId('subjects').replaceChildren();
    byId('scenarios').replaceChildren();
    data.subjects.forEach(subject);
    data.scenarios.forEach(scenario);
    setBusy(false);
    await calculate();
  } catch (error) {
    showError(error);
    setBusy(false);
  }
}

form.addEventListener('submit', event => { event.preventDefault(); calculate(); });
form.addEventListener('input', markChanged);
for (const preset of document.querySelectorAll('[data-example]')) {
  preset.onclick = () => loadExample(preset.dataset.example);
}
byId('add-scenario').onclick = () => {
  scenario({ name: '', probability: '', half_score_hours: [1, 1] });
  byId('scenarios').lastElementChild.querySelector('input').focus();
  markChanged();
};
byId('download').onclick = () => {
  if (!result) return;
  const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2) + '\n'], { type: 'application/json' }));
  const link = el('a');
  link.href = url;
  link.download = 'metopt-result.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
loadExample('week');
