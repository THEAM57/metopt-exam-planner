from dataclasses import asdict
from fractions import Fraction
from heapq import heappop, heappush
from time import perf_counter

from .three_subjects import bellman_three, tangent_search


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


def maximize_lipschitz(function, end, slope, tolerance, *, on_step=None, max_evaluations=None):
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
        if on_step is not None:
            on_step(evaluations, lower, upper)
        if upper - lower <= tolerance:
            return best_point, lower, upper, evaluations, 'tolerance'
        if max_evaluations is not None and evaluations >= max_evaluations:
            return best_point, lower, upper, evaluations, 'evaluation_limit'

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


def lipschitz_bound(problem):
    total, end = problem.total_hours, problem.early_hours
    w1, w2 = (subject.max_score for subject in problem.subjects)
    slopes = []
    for scenario in problem.scenarios:
        k1, k2 = scenario.effective_half_score_hours
        for u in (0, end):
            derivative = w1 * k1 / (u + k1)**2 - w2 * k2 / (total - u + k2)**2
            slopes.append(abs(derivative))
    return max(slopes)


def broken_lines(problem, criterion, tolerance, *, max_evaluations=None):
    total, end = problem.total_hours, Fraction(problem.early_hours)
    first_weight, second_weight = (subject.max_score for subject in problem.subjects)
    slope = lipschitz_bound(problem)

    def objective(first):
        return problem.scores(first, total - first).value(criterion)

    first, lower, upper, evaluations, termination = maximize_lipschitz(
        objective, end, slope, tolerance, max_evaluations=max_evaluations,
    )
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
    if termination in ('numerical_precision', 'evaluation_limit') and gap <= tolerance:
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


def solve(problem, method, criterion, tolerance=Fraction(1, 100), *, max_evaluations=None):
    if criterion not in ('expected', 'worst_case'):
        raise ValueError(f'Неизвестный критерий расчёта: {criterion}.')

    started = perf_counter()
    if method == 'bellman':
        method_solver = bellman_three if len(problem.subjects) == 3 else bellman
        result = method_solver(problem, criterion)
    elif method == 'broken_lines':
        if tolerance <= 0:
            raise ValueError('Точность должна быть положительной.')
        method_solver = tangent_search if len(problem.subjects) == 3 else broken_lines
        result = method_solver(problem, criterion, tolerance, max_evaluations=max_evaluations)
    else:
        raise ValueError(f'Неизвестный метод расчёта: {method}.')

    result['log']['elapsed_seconds'] = perf_counter() - started
    return {'method': method, 'criterion': criterion, **result}
