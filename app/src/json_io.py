import json
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction
from math import isfinite
from tempfile import NamedTemporaryFile
from pathlib import Path

from .model import Problem, Scenario, Subject


@dataclass(frozen=True)
class Request:
    problem: Problem
    methods: tuple[str, ...]
    criteria: tuple[str, ...]
    tolerance: Fraction


def fields(data, path, required, optional=()):
    if not isinstance(data, dict):
        raise ValueError(f'{path}: ожидается объект JSON.')
    missing = set(required) - data.keys()
    if missing:
        raise ValueError(f'{path}: отсутствует поле {min(missing)}.')
    extra = data.keys() - set(required) - set(optional)
    if extra:
        raise ValueError(f'{path}: неизвестное поле {min(extra)}.')


def name(value, path):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f'{path}: ожидается непустая строка.')
    return value.strip()


def integer(value, path, minimum):
    if type(value) is not int or value < minimum:
        raise ValueError(f'{path}: ожидается целое число не меньше {minimum}.')
    return value


def positive(value, path):
    if type(value) not in (int, float, Decimal, Fraction) or not finite(value) or value <= 0:
        raise ValueError(f'{path}: ожидается положительное конечное число.')
    if float(value) == 0:
        raise ValueError(f'{path}: число слишком мало для численного расчёта.')
    if type(value) is float:
        value = Decimal(str(value))
    return Fraction(value)


def finite(value):
    try:
        return isfinite(float(value))
    except OverflowError:
        return False


def options(value, path, choices):
    if value == 'both':
        return choices
    if value not in choices:
        raise ValueError(f'{path}: допустимые значения {", ".join(choices)}, both.')
    return (value,)


def parse_request(data):
    fields(data, 'Входные данные', ('daily_hours', 'subjects', 'scenarios'), ('method', 'criterion', 'tolerance'))
    daily_hours = data['daily_hours']
    if not isinstance(daily_hours, list) or len(daily_hours) < 2:
        raise ValueError('daily_hours: ожидается массив минимум из двух дневных лимитов.')
    daily_hours = tuple(integer(hours, f'daily_hours[{index}]', 0) for index, hours in enumerate(daily_hours))
    for index, hours in enumerate(daily_hours):
        if hours > 24:
            raise ValueError(f'daily_hours[{index}]: в сутках не может быть больше 24 часов подготовки.')

    if not isinstance(data['subjects'], list) or len(data['subjects']) not in (2, 3):
        raise ValueError('subjects: требуется два или три предмета.')
    subjects = []
    for index, subject in enumerate(data['subjects']):
        path = f'subjects[{index}]'
        fields(subject, path, ('name', 'deadline_day', 'max_score'))
        subjects.append(Subject(
            name(subject['name'], f'{path}.name'),
            integer(subject['deadline_day'], f'{path}.deadline_day', 1),
            positive(subject['max_score'], f'{path}.max_score'),
        ))
    if len({subject.name for subject in subjects}) != len(subjects):
        raise ValueError('subjects: названия предметов должны различаться.')
    deadlines = [subject.deadline_day for subject in subjects]
    if any(left >= right for left, right in zip(deadlines, deadlines[1:])):
        raise ValueError('subjects: первый срок должен быть раньше второго, сроки должны строго возрастать.')
    if deadlines[-1] != len(daily_hours):
        raise ValueError('subjects: последний срок должен совпадать с последним днём.')
    if not finite(sum(subject.max_score for subject in subjects)):
        raise ValueError('subjects: суммарная шкала баллов слишком велика для численного расчёта.')

    if not isinstance(data['scenarios'], list) or not data['scenarios']:
        raise ValueError('scenarios: нужен хотя бы один сценарий.')
    scenarios = []
    for index, scenario in enumerate(data['scenarios']):
        path = f'scenarios[{index}]'
        fields(scenario, path, ('name', 'probability', 'half_score_hours'), ('focus_factor',))
        parameters = scenario['half_score_hours']
        if not isinstance(parameters, list) or len(parameters) != len(subjects):
            raise ValueError(f'{path}.half_score_hours: ожидается по одному числу на предмет.')
        focus = positive(scenario.get('focus_factor', 1), f'{path}.focus_factor')
        if focus > 1:
            raise ValueError(f'{path}.focus_factor: коэффициент должен быть не больше 1.')
        scenarios.append(Scenario(
            name(scenario['name'], f'{path}.name'),
            positive(scenario['probability'], f'{path}.probability'),
            tuple(positive(hours, f'{path}.half_score_hours[{i}]') for i, hours in enumerate(parameters)),
            focus,
        ))
    if len({scenario.name for scenario in scenarios}) != len(scenarios):
        raise ValueError('scenarios: названия сценариев должны различаться.')
    if sum(scenario.probability for scenario in scenarios) != 1:
        raise ValueError('scenarios: сумма вероятностей должна равняться 1.')

    methods = options(data.get('method', 'both'), 'method', ('bellman', 'broken_lines'))
    criteria = options(data.get('criterion', 'both'), 'criterion', ('expected', 'worst_case'))
    tolerance = positive(data.get('tolerance', Fraction(1, 100)), 'tolerance')
    return Request(Problem(daily_hours, tuple(subjects), tuple(scenarios)), methods, criteria, tolerance)


def invalid_constant(token):
    raise ValueError(f'Число {token} недопустимо в JSON.')


def decode_request(source):
    try:
        data = json.loads(source, parse_float=Decimal, parse_constant=invalid_constant)
    except json.JSONDecodeError as error:
        raise ValueError(f'Некорректный JSON, строка {error.lineno}, столбец {error.colno}.') from error
    return parse_request(data)


def read_request(path):
    return decode_request(path.read_text(encoding='utf-8-sig'))


def json_number(value):
    if isinstance(value, Fraction):
        return float(value)
    raise TypeError(f'Нельзя сохранить в JSON значение типа {type(value).__name__}.')


def render_result(result):
    return json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False, default=json_number) + '\n'


def write_result(path, content):
    temporary_path = None
    try:
        with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as temporary:
            temporary_path = Path(temporary.name)
            temporary.write(content)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)
