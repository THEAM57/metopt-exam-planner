from dataclasses import asdict
from fractions import Fraction
from heapq import heappop, heappush
from itertools import accumulate


def deadline_capacities(problem):
    cumulative = (0, *accumulate(problem.daily_hours))
    first, second, _ = problem.subjects
    return cumulative, first.deadline_day, second.deadline_day


def leftmost_peak(function, end):
    """Find the smallest maximizer of a concave function on the integer interval."""
    left, right = 0, end
    while left < right:
        middle = (left + right) // 2
        if function(middle) < function(middle + 1):
            left = middle + 1
        else:
            right = middle
    return left


def bellman_three(problem, criterion):
    cumulative, first_deadline, second_deadline = deadline_capacities(problem)
    first_limit, second_limit = cumulative[first_deadline], cumulative[second_deadline]
    total = cumulative[-1]
    # The reachable states at day t are described by their two prefix capacities.
    # This represents the Bellman layers without storing every predecessor.
    states = []
    for day in range(len(cumulative)):
        first_capacity = cumulative[min(day, first_deadline)]
        second_capacity = cumulative[min(day, second_deadline)]
        states.append((first_capacity + 1) * (second_capacity + 1)
                      - first_capacity * (first_capacity + 1) // 2)

    best_value = None
    evaluations = 0
    for first in range(first_limit + 1):
        values = {}

        def objective(second):
            nonlocal evaluations
            if second not in values:
                values[second] = problem.scores(first, second, total - first - second).value(criterion)
                evaluations += 1
            return values[second]

        second = leftmost_peak(objective, second_limit - first)
        value = objective(second)
        if best_value is None or value > best_value:
            best_value = value
            allocation = (first, second, total - first - second)

    remaining = list(problem.daily_hours)
    schedule = [[0] * len(allocation) for _ in remaining]
    for index, (hours, subject) in enumerate(zip(allocation, problem.subjects)):
        for day in range(subject.deadline_day):
            assigned = min(hours, remaining[day])
            schedule[day][index] = assigned
            remaining[day] -= assigned
            hours -= assigned
            if hours == 0:
                break

    scores = problem.scores(*allocation)
    checks = problem.check_schedule(schedule)
    checks['matches_final_state'] = tuple(map(sum, zip(*schedule))) == allocation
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
            'states_by_day': states,
            'evaluations': evaluations,
            'algorithm': 'prefix_states',
        },
    }


def region_vertices(bounds, limit):
    left, bottom, right, top = bounds
    vertices = {(x, y) for x in (left, right) for y in (bottom, top) if x + y <= limit}
    vertices.update((x, limit - x) for x in (left, right) if bottom <= limit - x <= top)
    vertices.update((limit - y, y) for y in (bottom, top) if left <= limit - y <= right)
    return vertices


def tangent_search(problem, criterion, tolerance, *, max_evaluations=None):
    """Bound the continuous maximum by subdividing the feasible region into smaller regions."""
    cumulative, first_deadline, second_deadline = deadline_capacities(problem)
    first_limit, second_limit = cumulative[first_deadline], cumulative[second_deadline]
    total = cumulative[-1]
    weights = tuple(subject.max_score for subject in problem.subjects)
    scenarios = [(scenario.probability, scenario.effective_half_score_hours) for scenario in problem.scenarios]
    queue = []
    evaluations = 0
    iterations = 0
    lower = None

    def add_region(bounds):
        nonlocal evaluations, lower, allocation
        vertices = region_vertices(bounds, second_limit)
        if not vertices:
            return

        x, y = (sum(coords) / len(vertices) for coords in zip(*vertices))
        hours = (x, y, total - x - y)
        values = []
        planes = []
        for probability, parameters in scenarios:
            value = sum(weight * h / (h + k) for weight, h, k in zip(weights, hours, parameters))
            derivatives = [weight * k / (h + k)**2 for weight, h, k in zip(weights, hours, parameters)]
            dx, dy = derivatives[0] - derivatives[2], derivatives[1] - derivatives[2]
            values.append(value)
            planes.append((probability, value, dx, dy))

        if criterion == 'expected':
            value, dx, dy = (sum(plane[0] * plane[i] for plane in planes) for i in (1, 2, 3))
            upper = max(value + dx * (vx - x) + dy * (vy - y) for vx, vy in vertices)
        else:
            value = min(values)
            upper = min(max(f + dx * (vx - x) + dy * (vy - y) for vx, vy in vertices)
                        for _, f, dx, dy in planes)

        evaluations += 1
        if lower is None or value > lower:
            lower, allocation = value, hours
        if upper >= lower:
            heappush(queue, (-min(upper, sum(weights)), bounds))

    allocation = None
    add_region((Fraction(0), Fraction(0), Fraction(first_limit), Fraction(second_limit)))
    termination = 'single_point' if second_limit == 0 else 'tolerance'
    while queue and -queue[0][0] - lower > tolerance:
        if max_evaluations is not None and evaluations + 2 > max_evaluations:
            termination = 'evaluation_limit'
            break
        _, (left, bottom, right, top) = heappop(queue)
        if right - left >= top - bottom:
            middle = (left + right) / 2
            add_region((left, bottom, middle, top))
            add_region((middle, bottom, right, top))
        else:
            middle = (bottom + top) / 2
            add_region((left, bottom, right, middle))
            add_region((left, middle, right, top))
        iterations += 1

    upper = max(lower, -queue[0][0]) if queue else lower
    gap = upper - lower
    scores = problem.scores(*allocation)
    checks = {
        'early_capacity': 0 <= allocation[0] <= first_limit and sum(allocation[:2]) <= second_limit,
        'total_hours': all(h >= 0 for h in allocation) and sum(allocation) == total,
        'objective_matches_lower_bound': scores.value(criterion) == lower,
        'bounds_ordered': lower <= upper,
    }
    if not all(checks.values()):
        raise ArithmeticError('Дробный расчёт для трёх предметов не прошёл итоговую проверку.')
    return {
        'hours': allocation,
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
            'iterations': iterations,
            'evaluations': evaluations,
            'termination': termination,
            'algorithm': 'tangent_envelopes',
        },
    }
