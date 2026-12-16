const byId = id => document.getElementById(id);
const form = byId('planner');
const editor = byId('editor');
const number = new Intl.NumberFormat('ru', { maximumFractionDigits: 5 });
const score = new Intl.NumberFormat('ru', { maximumFractionDigits: 3 });
const comparisonScore = new Intl.NumberFormat('ru', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const shortHours = new Intl.NumberFormat('ru', { maximumFractionDigits: 2 });
const scorePlural = new Intl.PluralRules('ru', { maximumFractionDigits: 3 });
const plural = new Intl.PluralRules('ru');
const titles = {
  week: 'Пример на неделю',
  'two-day': 'Пример на два дня',
  'three-subjects': 'Пример на три предмета',
};
const subjectColors = ['first', 'second', 'third'];
let current;
let draftName;
let dayValues;
let priority = 'expected';
let pending = false;
let revision = 0;
const planStorageKey = 'daily-map-plan-v1';

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function quantity(value, forms) {
  return value + ' ' + forms[plural.select(value)];
}

function hoursText(hours) {
  return quantity(hours, { one: 'час', few: 'часа', many: 'часов' });
}

function scoreText(value) {
  const forms = { one: 'балл', few: 'балла', many: 'баллов', other: 'балла' };
  return score.format(value) + ' ' + forms[scorePlural.select(value)];
}

function field(title, name, value, type = 'number', step = 'any') {
  const label = el('label', title);
  const input = el('input');
  Object.assign(input, { name, value, type, step, required: true });
  label.append(input);
  return label;
}

function updateTotal() {
  const total = [...byId('hours').querySelectorAll('input')].reduce((sum, input) => sum + Number(input.value), 0);
  byId('total').textContent = 'Всего ' + total + ' ч';
}

function resizeCalendar(length) {
  const hours = byId('hours');
  hours.classList.toggle('long', length > 9);
  while (hours.children.length > length) hours.lastElementChild.remove();
  for (let i = hours.children.length; i < length; i++) {
    const label = field('День ' + (i + 1), 'day', dayValues[i] ?? 0, 'number', '1');
    const input = label.querySelector('input');
    input.setAttribute('aria-label', 'День ' + (i + 1));
    Object.assign(input, { min: 0, max: 24 });
    input.onfocus = () => input.select();
    input.oninput = () => {
      dayValues[i] = input.value;
      updateTotal();
    };
    hours.append(label);
  }
  updateTotal();
}

function subject(data, index) {
  const subjects = byId('subjects');
  const scores = byId('scores');
  const row = el('div', undefined, 'subject');
  const name = el('input');
  Object.assign(name, { name: 'name', value: data.name, required: true, maxLength: 80 });
  const deadline = el('select');
  deadline.name = 'deadline_day';
  deadline.setAttribute('aria-describedby', 'deadline-hint');
  for (let day = 1; day <= 31; day++) deadline.add(new Option('День ' + day, day));
  deadline.value = data.deadline_day;
  deadline.addEventListener('change', updateDeadlineOptions);
  const remove = el('button', undefined, 'close remove-subject');
  remove.type = 'button';
  remove.onclick = () => {
    const position = [...subjects.children].indexOf(row);
    row.remove();
    scores.children[position].remove();
    updateScenarioFields(position, false);
    updateSubjectControls();
    markChanged();
    byId('add-subject').focus();
  };
  row.append(name, deadline, remove);
  subjects.insertBefore(row, subjects.children[index] ?? null);
  scores.insertBefore(field('Предмет', 'max_score', data.max_score), scores.children[index] ?? null);
  return name;
}

function updateDeadlineOptions() {
  const deadlines = [...byId('subjects').querySelectorAll('select')];
  deadlines.forEach((select, index) => {
    const previous = Number(deadlines[index - 1]?.value ?? 0);
    const next = Number(deadlines[index + 1]?.value ?? 32);
    for (const option of select.options) {
      option.disabled = Number(option.value) <= previous || Number(option.value) >= next;
    }
  });
  resizeCalendar(Number(deadlines[deadlines.length - 1].value));
}

function updateSubjectControls() {
  const subjects = [...byId('subjects').children];
  const removable = subjects.length === 3;
  subjects.forEach((row, i) => {
    const title = 'Предмет ' + (i + 1);
    row.querySelector('input').setAttribute('aria-label', title);
    row.querySelector('select').setAttribute('aria-label', 'Последний день подготовки, ' + title.toLowerCase());
    const remove = row.querySelector('button');
    remove.hidden = !removable;
    remove.setAttribute('aria-label', 'Удалить предмет ' + (i + 1));
    byId('scores').children[i].firstChild.textContent = title;
  });
  byId('subjects').classList.toggle('three-subjects', removable);
  byId('add-subject').hidden = removable;
  byId('continuous-option').textContent = removable ? 'Касательные' : 'Ломаные';
  updateDeadlineOptions();
}

function scenarioFields(row, values) {
  const focus = row.querySelector('[name=focus_factor]')?.value ?? 1;
  row.replaceChildren(...values.map((hours, i) => field('Предмет ' + (i + 1) + ', ч', 'half_score_hours', hours)),
    field('Отдача', 'focus_factor', focus));
}

function updateScenarioFields(index, adding) {
  for (const row of byId('scenarios').querySelectorAll('.scenario-options')) {
    const values = [...row.querySelectorAll('[name=half_score_hours]')].map(input => input.value);
    values.splice(index, adding ? 0 : 1, ...(adding ? [2] : []));
    scenarioFields(row, values);
  }
}

function addThirdSubject() {
  const deadlines = [...byId('subjects').querySelectorAll('select')].map(input => Number(input.value));
  if (deadlines.length !== 2) return;
  let index = 2;
  let day = deadlines[1] + 1;
  if (day > 31) {
    index = deadlines[1] - deadlines[0] > 1 ? 1 : 0;
    day = deadlines[index] - 1;
  }
  const input = subject({ name: '', deadline_day: day, max_score: 10 }, index);
  updateScenarioFields(index, true);
  updateSubjectControls();
  markChanged();
  input.focus();
}

function scenario(data) {
  const box = el('fieldset');
  const top = el('div', undefined, 'scenario-bar');
  const remove = el('button', undefined, 'close');
  remove.type = 'button';
  remove.setAttribute('aria-label', 'Удалить сценарий');
  remove.onclick = () => {
    box.remove();
    numberScenarios();
    markChanged();
  };
  const probability = field('Вероятность', 'probability', data.probability);
  const input = probability.querySelector('input');
  input.max = 1;
  input.setAttribute('aria-describedby', 'probabilities');
  top.append(field('Название', 'name', data.name, 'text'), probability, remove);
  const row = el('div', undefined, 'options scenario-options');
  row.append(field('Отдача', 'focus_factor', data.focus_factor ?? 1));
  scenarioFields(row, data.half_score_hours);
  box.append(el('legend'), top, row);
  byId('scenarios').append(box);
}

function numberScenarios() {
  const boxes = [...byId('scenarios').children];
  boxes.forEach((box, i) => {
    box.querySelector('legend').textContent = 'Сценарий ' + (i + 1);
    box.querySelector('button').disabled = boxes.length === 1;
  });
  byId('add-scenario').disabled = boxes.length >= 10;
  updateProbabilities();
}

function updateProbabilities(rejected = false) {
  const inputs = [...form.querySelectorAll('[name=probability]')];
  const sum = inputs.reduce((total, input) => total + Number(input.value), 0);
  const entered = inputs.every(input => input.value !== '');
  const invalid = rejected || (entered && Math.abs(sum - 1) > 1e-12);
  for (const input of inputs) input.setAttribute('aria-invalid', String(invalid));
  const status = byId('probabilities');
  status.textContent = invalid
    ? 'Сумма вероятностей ' + number.format(sum) + '. Нужно ровно 1.'
    : 'Сумма вероятностей ' + number.format(sum) + ' из 1';
  status.classList.toggle('field-error', invalid);
  return invalid;
}

function showProbabilityError() {
  byId('settings').open = true;
  form.querySelector('[name=probability]').focus();
}

function fill(data, name) {
  draftName = name;
  dayValues = [...data.daily_hours];
  for (const id of ['hours', 'subjects', 'scores', 'scenarios']) byId(id).replaceChildren();
  data.subjects.forEach(subject);
  updateSubjectControls();
  data.scenarios.forEach(scenario);
  numberScenarios();
  for (const key of ['method', 'criterion', 'tolerance']) byId(key).value = data[key];
  byId('error').hidden = true;
  byId('settings').open = false;
  form.querySelector('.body').scrollTop = 0;
}

function readForm() {
  const subjects = Array.from(byId('subjects').children, (row, i) => ({
    name: row.querySelector('input').value.trim(),
    deadline_day: Number(row.querySelector('select').value),
    max_score: Number(byId('scores').children[i].querySelector('input').value),
  }));
  if (subjects.some(s => !s.name) || new Set(subjects.map(s => s.name)).size !== subjects.length) {
    throw Error('Названия предметов должны различаться.');
  }
  const scenarios = Array.from(byId('scenarios').children, row => {
    const values = Object.fromEntries([...row.querySelectorAll('input')].map(input => [input.name, input.value]));
    if (Number(values.probability) <= 0) {
      byId('settings').open = true;
      const input = row.querySelector('[name=probability]');
      input.setAttribute('aria-invalid', 'true');
      input.focus();
      throw Error('Вероятность сценария должна быть больше нуля.');
    }
    return {
      name: values.name.trim(),
      probability: Number(values.probability),
      half_score_hours: [...row.querySelectorAll('[name=half_score_hours]')].map(input => Number(input.value)),
      focus_factor: Number(values.focus_factor),
    };
  });
  return {
    daily_hours: [...byId('hours').querySelectorAll('input')].map(input => Number(input.value)),
    subjects, scenarios, method: byId('method').value, criterion: byId('criterion').value,
    tolerance: Number(byId('tolerance').value),
  };
}

function preferredRun(data, criterion) {
  const runs = data.runs.filter(run => run.criterion === criterion);
  return runs.find(run => run.schedule) ?? runs[0];
}

function signedDelta(value) {
  if (value === 0) return '0';
  if (Math.abs(value) < 0.0005) return '≈0';
  return (value > 0 ? '+' : '−') + score.format(Math.abs(value));
}

function drawSchedule(data, run, subjects) {
  const graph = el('div', undefined, 'schedule-graph');
  graph.append(el('p', 'Часы по дням · точки отмечают сроки', 'graph-unit'));
  const deadlines = new Map(subjects.map((subject, index) => [subject.deadline_day, index]));
  const maximum = Math.max(1, ...data.daily_hours);
  for (let start = 0; start < run.schedule.length; start += 7) {
    const plot = el('div', undefined, 'plot');
    plot.style.setProperty('--days', Math.min(7, run.schedule.length));
    const week = run.schedule.slice(start, start + 7);
    if (week.every(allocation => allocation.every(hours => hours === 0))) {
      const firstDay = start + 1;
      const lastDay = start + week.length;
      const period = firstDay === lastDay ? 'День ' + firstDay : 'Дни ' + firstDay + '–' + lastDay;
      const due = [...deadlines].filter(([day]) => day >= firstDay && day <= lastDay);
      const note = due.map(([day, index]) => 'срок «' + data.subjects[index] + '» в день ' + day);
      graph.append(el('p', [period, 'без занятий', ...note].join(' · '), 'rest-week'));
      continue;
    }
    const scale = el('div', undefined, 'chart-scale');
    scale.setAttribute('aria-hidden', 'true');
    for (const tick of [...new Set([0, Math.round(maximum / 2), maximum])]) {
      const mark = el('span', tick);
      mark.style.bottom = 100 * tick / maximum + '%';
      scale.append(mark);
    }
    plot.append(scale);
    week.forEach((hours, i) => {
      const ordinal = start + i + 1;
      const title = 'День ' + ordinal;
      const deadline = deadlines.get(ordinal);
      const day = el('button', undefined, 'day');
      const column = el('div', undefined, 'column');
      const text = [];
      const smallValues = el('div', undefined, 'small-values');
      hours.forEach((h, j) => {
        if (!h) return;
        const segment = el('div', h + ' ч', 'block ' + subjectColors[j]);
        segment.style.height = 100 * h / maximum + '%';
        if (h / maximum < .12) {
          segment.textContent = '';
          smallValues.append(el('span', h, subjectColors[j] + '-value'));
        }
        column.append(segment);
        text.push(data.subjects[j] + ' · ' + h + ' ч');
      });
      if (!text.length) {
        column.append(el('span', undefined, 'empty'));
        text.push('Без занятий');
      }
      day.type = 'button';
      if (deadline !== undefined) text.push('Срок: ' + data.subjects[deadline]);
      day.setAttribute('aria-label', title + '. ' + text.join(', '));
      const caption = el('div', String(ordinal), 'dayname');
      if (deadline !== undefined) {
        caption.append(el('span', '', 'deadline-dot ' + subjectColors[deadline] + '-dot'));
      }
      day.append(column, caption, smallValues, el('span', text.join('\n'), 'tooltip'));
      day.onclick = () => {
        day.removeAttribute('data-dismissed');
        day.toggleAttribute('data-show');
      };
      day.onkeydown = event => {
        if (event.key === 'Escape') {
          day.removeAttribute('data-show');
          day.setAttribute('data-dismissed', '');
        }
      };
      day.onblur = () => {
        day.removeAttribute('data-show');
        day.removeAttribute('data-dismissed');
      };
      day.onpointerleave = () => day.removeAttribute('data-dismissed');
      plot.append(day);
    });
    graph.append(plot);
  }
  return graph;
}

function continuousName(run, short = false) {
  if (run.log.algorithm === 'tangent_envelopes') return short ? 'Касательные' : 'Метод касательных';
  return short ? 'Ломаные' : 'Метод ломаных';
}

function scenarioTable(runs, request) {
  const table = el('table', undefined, 'scenario-results');
  table.append(el('caption', 'Баллы по сценариям'));
  const headings = table.createTHead().insertRow();
  for (const title of ['Сценарий', ...runs.map(run => run.schedule ? 'Беллман' : continuousName(run, true))]) {
    const heading = el('th', title);
    heading.scope = 'col';
    headings.append(heading);
  }

  const rows = table.createTBody();
  for (const { name } of request.scenarios) {
    const row = rows.insertRow();
    const label = el('th', name);
    label.scope = 'row';
    row.append(label);
    for (const run of runs) {
      const value = run.scores.by_scenario[name];
      const cell = el('td');
      const worst = request.scenarios.length > 1 && value === run.scores.worst_case;
      cell.append(el('span', comparisonScore.format(value), worst ? 'worst-score' : ''));
      if (worst) cell.append(el('span', ' — минимум по методу', 'visually-hidden'));
      row.append(cell);
    }
  }
  return table;
}

function renderMath(runs, request) {
  const box = byId('calculations');
  const goal = el('p', undefined, 'math-goal');
  goal.append(el('span', 'Цель'), el('strong', priority === 'expected' ? 'Выше средний балл' : 'Меньше риска'));
  const cards = el('div', undefined, 'method-cards');
  const details = el('details', undefined, 'method-details');
  details.append(el('summary', 'Подробнее о методах'));
  const technical = el('div', undefined, 'method-technical');
  details.append(technical);

  for (const run of runs) {
    const integer = Boolean(run.schedule);
    const method = integer ? 'Беллман' : continuousName(run);
    const card = el('section', undefined, 'method-card');
    const hours = el('dl', undefined, 'method-hours');
    run.hours.forEach((value, i) => {
      const row = el('div', undefined, subjectColors[i] + '-value');
      row.append(el('dt', request.subjects[i].name), el('dd', shortHours.format(value) + ' ч'));
      hours.append(row);
    });
    card.append(el('h3', method), el('p', integer ? 'План по дням' : 'Оценка с дробными часами'), hours);
    cards.append(card);

    const facts = el('section');
    facts.append(el('h3', method));
    if (integer) {
      facts.append(el('p', 'Число состояний по дням — ' + run.log.states_by_day.join(' → ') + '.'));
    } else {
      const { lower, upper, tolerance_reached: reached } = run.bounds;
      const allocations = run.hours.map((value, i) => request.subjects[i].name + ' — ' + number.format(value) + ' ч');
      facts.append(el('p', allocations.join(', ') + '.'));
      facts.append(el('p', 'Интервал максимума — от ' + number.format(lower) + ' до ' + number.format(upper) + ' балла.'));
      facts.append(el('p', 'Число вычислений — ' + run.log.evaluations + '. ' +
        (reached ? 'Точность достигнута.' : 'Точность не достигнута.')));
    }
    technical.append(facts);
  }

  box.replaceChildren(goal, cards, scenarioTable(runs, request));
  if (request.scenarios.length > 1) {
    box.append(el('p', 'Выделен минимальный балл в каждом столбце.', 'scenario-note'));
  }
  box.append(details);
}

function render() {
  const { data, request, name } = current;
  if (request.criterion !== 'both') priority = request.criterion;
  byId('priorities').hidden = request.criterion !== 'both';
  for (const button of document.querySelectorAll('[data-criterion]')) {
    button.setAttribute('aria-pressed', button.dataset.criterion === priority);
  }
  const runs = data.runs.filter(run => run.criterion === priority);
  const main = preferredRun(data, priority);
  const total = data.daily_hours.reduce((s, hours) => s + hours, 0);
  const days = quantity(data.daily_hours.length, { one: 'день', few: 'дня', many: 'дней' });
  const period = hoursText(total) + ' на ' + days;
  const mode = priority === 'expected' ? 'Выше средний балл' : 'Меньше риска';
  byId('period').textContent = request.criterion === 'both' ? period : period + ' · ' + mode;
  const legend = el('div', undefined, 'legend');
  data.subjects.forEach((subject, i) => {
    const key = el('div', subject, 'key ' + subjectColors[i]);
    key.append(el('b', number.format(main.hours[i]) + ' ч'), el('span', '· до дня ' + request.subjects[i].deadline_day, 'deadline-label'));
    legend.append(key);
  });
  const calendar = byId('calendar');
  calendar.replaceChildren(legend);
  if (main.schedule) calendar.append(drawSchedule(data, main, request.subjects));
  else calendar.append(el('p', 'Дробная оценка. Для календаря выберите Беллмана.', 'fractional'));
  const outcome = el('div', undefined, 'outcome');
  for (const [key, title] of [['expected', 'В среднем'], ['worst_case', 'В худшем случае']]) {
    const item = el('span', title + ' ', priority === key ? 'selected' : '');
    item.append(el('b', scoreText(main.scores[key])));
    outcome.append(item);
  }
  const summary = byId('result-summary');
  summary.replaceChildren(outcome);
  const average = preferredRun(data, 'expected');
  const robust = preferredRun(data, 'worst_case');
  if (average && robust) {
    const expectedDelta = robust.scores.expected - average.scores.expected;
    const worstDelta = robust.scores.worst_case - average.scores.worst_case;
    summary.append(el('p', expectedDelta === 0 && worstDelta === 0
      ? 'Обе стратегии дают одинаковые баллы.'
      : 'При выборе «Меньше риска» ' + signedDelta(expectedDelta) + ' балла в среднем, ' +
        signedDelta(worstDelta) + ' в худшем случае.', 'comparison'));
  }
  if (main.bounds && !main.bounds.tolerance_reached) calendar.append(el('p', 'Точность пока не достигнута.', 'hint'));
  renderMath(runs, request);
  byId('source').textContent = titles[name] ?? 'Ваш план';
  byId('loading').hidden = true;
  byId('plan').hidden = byId('math').hidden = byId('download').hidden = false;
  byId('reset-plan').hidden = name === 'week';
}

function markChanged() {
  revision++;
  draftName = null;
  byId('error').hidden = true;
}

function showError(error) {
  if (!editor.open) {
    byId('loading').hidden = false;
    byId('loading').textContent = 'Ошибка загрузки. Обновите страницу, чтобы повторить.';
    return;
  }
  byId('error').textContent = error.message;
  byId('error').hidden = false;
}

function setBusy(value) {
  pending = value;
  byId('submit').disabled = value;
  byId('reset-plan').disabled = value;
  byId('submit').textContent = value ? 'Считаем…' : 'Рассчитать план';
  for (const preset of document.querySelectorAll('[data-example]')) preset.disabled = value;
}

async function example(name) {
  const response = await fetch('/examples/' + name);
  if (!response.ok) throw Error('Пример не загрузился.');
  return response.json();
}

async function calculate(request, name) {
  const sentRevision = revision;
  setBusy(true);
  try {
    const response = await fetch('/solve', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(request),
    });
    const data = await response.json();
    if (revision !== sentRevision) return;
    if (!response.ok) {
      if (!editor.open) throw Object.assign(Error(data.error), { status: response.status });
      byId('settings').open = true;
      if (data.error === 'scenarios: сумма вероятностей должна равняться 1.') {
        updateProbabilities(true);
        showProbabilityError();
        return;
      }
      const message = data.error
        .replace(/^scenarios: (.)/, (_, initial) => initial.toUpperCase())
        .replace(/^scenarios\[(\d+)\]\.([a-z_]+)(?:\[(\d+)\])?: (.*)/, (_, index, key, subjectIndex, reason) => {
          const label = { probability: 'Вероятность', focus_factor: 'Отдача', name: 'Название',
            half_score_hours: 'Часы по предмету ' + (Number(subjectIndex) + 1) };
          return 'Сценарий ' + (Number(index) + 1) + '. ' + label[key] + ' — ' + reason;
        })
        .replace(/^subjects\[(\d+)\]\.max_score: /, (_, index) => 'Максимальный балл по предмету ' + (Number(index) + 1) + ' — ')
        .replace(/^tolerance: /, 'Точность — ');
      throw Error(message);
    }
    current = { request, data, name };
    render();
    savePlan();
    byId('edit').disabled = false;
    if (editor.open) editor.close();
  } finally {
    setBusy(false);
  }
}

const scenePicker = byId('scene-picker');
const sceneOptions = [...scenePicker.querySelectorAll('input[name=scene]')];
const sceneStorageKey = 'daily-map-scene';

function applyScene(value) {
  const option = sceneOptions.find(input => input.value === value) ?? sceneOptions[0];
  document.documentElement.dataset.scene = option.value;
  option.checked = true;
}

try {
  applyScene(localStorage.getItem(sceneStorageKey));
} catch {
  applyScene('mountains');
}

scenePicker.addEventListener('change', event => {
  applyScene(event.target.value);
  try {
    localStorage.setItem(sceneStorageKey, event.target.value);
  } catch {
    // The background still works if browser storage is unavailable.
  }
});

scenePicker.addEventListener('keydown', event => {
  if (event.key === 'Escape' && scenePicker.open) {
    scenePicker.open = false;
    scenePicker.querySelector('summary').focus();
  }
});

document.addEventListener('pointerdown', event => {
  if (!scenePicker.contains(event.target)) scenePicker.open = false;
});

byId('math').onclick = () => {
  byId('calculations').scrollTop = 0;
  byId('math-dialog').showModal();
};

byId('edit').onclick = () => {
  fill(current.request, current.name);
  editor.showModal();
};
byId('cancel').onclick = () => editor.close();
editor.onclose = () => { revision++; };
form.addEventListener('input', event => {
  markChanged();
  if (event.target.name === 'probability') updateProbabilities();
});
form.addEventListener('invalid', event => {
  if (byId('settings').contains(event.target)) byId('settings').open = true;
}, true);
form.onsubmit = async event => {
  event.preventDefault();
  if (pending) return;
  if (updateProbabilities()) {
    showProbabilityError();
    return;
  }
  try {
    await calculate(readForm(), draftName);
  } catch (error) {
    showError(error);
  }
};
for (const preset of document.querySelectorAll('[data-example]')) {
  preset.onclick = async () => {
    const sentRevision = revision;
    const name = preset.dataset.example;
    setBusy(true);
    try {
      const data = await example(name);
      if (revision === sentRevision) fill(data, name);
    } catch (error) {
      if (revision === sentRevision) showError(error);
    } finally {
      setBusy(false);
    }
  };
}
for (const button of document.querySelectorAll('[data-criterion]')) {
  button.onclick = () => {
    priority = button.dataset.criterion;
    render();
    savePlan();
  };
}
byId('add-subject').onclick = addThirdSubject;
byId('add-scenario').onclick = () => {
  scenario({ name: '', probability: '', half_score_hours: Array(byId('subjects').children.length).fill(1) });
  numberScenarios();
  byId('scenarios').lastElementChild.querySelector('input').focus();
  markChanged();
};
byId('download').onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(current.data, null, 2) + '\n'], { type: 'application/json' }));
  const link = el('a');
  link.href = url;
  link.download = 'daily-map-result.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
function savePlan() {
  const { request, name } = current;
  try {
    localStorage.setItem(planStorageKey, JSON.stringify({ request, name, priority }));
  } catch {
    // Restricting browser storage does not prevent working with the current plan.
  }
}

async function startPlanner() {
  let saved;
  try {
    saved = JSON.parse(localStorage.getItem(planStorageKey));
  } catch {
    // Invalid or unavailable storage falls back to the example.
  }

  if (saved?.request) {
    priority = saved.priority === 'worst_case' ? 'worst_case' : 'expected';
    try {
      await calculate(saved.request, saved.name);
      return;
    } catch (error) {
      if (error.status !== 400) throw error;
      priority = 'expected';
    }
  }
  await calculate(await example('week'), 'week');
}

byId('reset-plan').onclick = async () => {
  if (pending) return;
  setBusy(true);
  try {
    const request = await example('week');
    priority = 'expected';
    await calculate(request, 'week');
  } catch (error) {
    showError(error);
  } finally {
    setBusy(false);
  }
};

startPlanner().catch(showError);
