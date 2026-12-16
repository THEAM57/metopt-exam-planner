from dataclasses import asdict
from fractions import Fraction
from heapq import heappop, heappush
from time import perf_counter


def bellman(problem, criterion):
    parents = [{0: None}]
    transitions = 0
    deadline = problem.subjects[0].deadline_day
    for day, capacity in enumerate(problem.daily_hours, 1):
        options = range(capacity + 1) if day <= deadline else (0,)
        next_states = {}
        for hours in sorted(parents[-1]):
            for first in options:
                next_states.setdefault(hours + first, (hours, first))
        transitions += len(parents[-1]) * len(options)
        parents.append(next_states)

    total = problem.total_hours
    best_hours, best_value = max(
        ((hours, problem.scores(hours, total - hours).value(criterion)) for hours in parents[-1]),
        key=lambda state: (state[1], -state[0]),
    )

    hours = best_hours
    schedule = []
    for capacity, states in zip(reversed(problem.daily_hours), reversed(parents[1:])):
        hours, first = states[hours]
        schedule.append((first, capacity - first))
    schedule.reverse()

    allocation = tuple(map(sum, zip(*schedule)))
    scores = problem.scores(*allocation)
    checks = problem.check_schedule(schedule)
    checks['matches_final_state'] = hours == 0 and allocation == (best_hours, total - best_hours)
    checks['objective_matches_state'] = scores.value(criterion) == best_value
    if not all(checks.values()):
        raise ArithmeticError('Календарь Беллмана не прошёл итоговую проверку.')

    return {
        'hours': allocation,
        'schedule': schedule,
        'scores': asdict(scores),
        'objective': best_value,
        'log': {
            'checks': checks,
            'iterations': len(schedule),
            'transitions': transitions,
            'states_by_day': [len(states) for states in parents],
        },
    }


def maximize_lipschitz(function, end, slope, tolerance):
    best_point = Fraction(0)
    left_value = lower = function(best_point)
    evaluations = 1
    if end == 0:
        return best_point, lower, lower, evaluations, 'single_point'

    right_value = function(end)
    evaluations += 1
    if right_value > lower:
        best_point, lower = end, right_value

    intervals = []

    def add_interval(left, right, left_value, right_value):
        height = (left_value + right_value + slope * (right - left)) / 2
        heappush(intervals, (-height, left, right, left_value, right_value))

    add_interval(Fraction(0), end, left_value, right_value)
    while True:
        negative_height, left, right, left_value, right_value = heappop(intervals)
        upper = -negative_height
        if upper - lower <= tolerance:
            return best_point, lower, upper, evaluations, 'tolerance'

        vertex = (left + right) / 2 + (right_value - left_value) / (2 * slope)
        point = Fraction(float(vertex))
        if not left < point < right:
            return best_point, lower, upper, evaluations, 'numerical_precision'

        value = function(point)
        evaluations += 1
        if (value, -point) > (lower, -best_point):
            best_point, lower = point, value
        add_interval(left, point, left_value, value)
        add_interval(point, right, value, right_value)


def broken_lines(problem, criterion, tolerance):
    total, end = problem.total_hours, Fraction(problem.early_hours)
    first_weight, second_weight = (subject.max_score for subject in problem.subjects)
    scenario_parameters = (scenario.half_score_hours for scenario in problem.scenarios)
    slope = max(first_weight / k1 + second_weight / k2 for k1, k2 in scenario_parameters)

    def objective(first):
        return problem.scores(first, total - first).value(criterion)

    first, lower, upper, evaluations, termination = maximize_lipschitz(objective, end, slope, tolerance)
    second = total - first
    scores = problem.scores(first, second)
    checks = {
        'early_capacity': 0 <= first <= end,
        'total_hours': second >= 0 and first + second == total,
        'objective_matches_lower_bound': scores.value(criterion) == lower,
        'bounds_ordered': lower <= upper,
    }
    if not all(checks.values()):
        raise ArithmeticError('Результат метода ломаных не прошёл итоговую проверку.')

    upper = min(upper, first_weight + second_weight)
    gap = upper - lower
    if termination == 'numerical_precision' and gap <= tolerance:
        termination = 'tolerance'
    return {
        'hours': (first, second),
        'scores': asdict(scores),
        'objective': lower,
        'bounds': {
            'lower': lower,
            'upper': upper,
            'gap': gap,
            'tolerance': tolerance,
            'tolerance_reached': gap <= tolerance,
        },
        'log': {
            'checks': checks,
            'iterations': max(0, evaluations - 2),
            'evaluations': evaluations,
            'termination': termination,
        },
    }


def solve(problem, method, criterion, tolerance=Fraction(1, 100)):
    if criterion not in ('expected', 'worst_case'):
        raise ValueError(f'Неизвестный критерий расчёта: {criterion}.')

    started = perf_counter()
    if method == 'bellman':
        result = bellman(problem, criterion)
    elif method == 'broken_lines':
        if tolerance <= 0:
            raise ValueError('Точность должна быть положительной.')
        result = broken_lines(problem, criterion, tolerance)
    else:
        raise ValueError(f'Неизвестный метод расчёта: {method}.')

    result['log']['elapsed_seconds'] = perf_counter() - started
    return {'method': method, 'criterion': criterion, **result}
