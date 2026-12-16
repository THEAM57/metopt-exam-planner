from .solvers import solve


def run_request(request, *, max_evaluations=None):
    problem = request.problem
    result = {
        'subjects': [subject.name for subject in problem.subjects],
        'daily_hours': problem.daily_hours,
        'runs': [],
    }
    for criterion in request.criteria:
        runs = {
            method: solve(problem, method, criterion, request.tolerance, max_evaluations=max_evaluations)
            for method in request.methods
        }
        if 'bellman' in runs and 'broken_lines' in runs:
            bellman_value = runs['bellman']['objective']
            continuous = runs['broken_lines']
            gap_upper = continuous['bounds']['upper'] - bellman_value
            if gap_upper < 0:
                raise ArithmeticError('Верхняя граница непрерывного расчёта ниже результата Беллмана.')
            continuous['bounds']['gain_over_bellman_at_most'] = gap_upper
            continuous['log']['checks']['covers_bellman'] = True
        result['runs'].extend(runs.values())
    return result
