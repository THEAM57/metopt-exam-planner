import copy
import itertools
import json
import unittest
from fractions import Fraction
from pathlib import Path

from app.src.json_io import parse_request, read_request
from app.src.run import run_request
from app.src.solvers import lipschitz_bound, solve


DATA = Path(__file__).resolve().parents[1] / 'data'


class ExtendedTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((DATA / 'two_day_example.json').read_text(encoding='utf-8'))

    def test_day_capacity_cannot_exceed_24(self):
        self.data['daily_hours'] = [25, 1]
        with self.assertRaisesRegex(ValueError, r'daily_hours\[0\].*24'):
            parse_request(self.data)

    def test_24_hour_limit_is_accepted(self):
        self.data['daily_hours'] = [24, 1]
        self.assertEqual(parse_request(self.data).problem.daily_hours, (24, 1))

    def test_first_deadline_must_precede_second(self):
        self.data['subjects'][0]['deadline_day'] = 2
        with self.assertRaisesRegex(ValueError, 'первый срок'):
            parse_request(self.data)

    def test_focus_affects_scores_but_not_actual_hours(self):
        base = parse_request(self.data).problem
        self.data['scenarios'][0]['focus_factor'] = 0.8
        actual = parse_request(self.data).problem
        self.assertEqual(actual.scores(2, 1).by_scenario['Сценарий 1'], Fraction(80, 13) + Fraction(40, 19))
        self.assertLess(actual.scores(2, 1).expected, base.scores(2, 1).expected)
        result = solve(actual, 'bellman', 'expected')
        self.assertEqual(sum(result['hours']), 3)

    def test_invalid_focus_factor_is_rejected(self):
        for factor in (0, 1.1, True):
            with self.subTest(factor=factor):
                self.data['scenarios'][0]['focus_factor'] = factor
                with self.assertRaisesRegex(ValueError, 'focus_factor'):
                    parse_request(self.data)

    def test_zero_budget_for_all_days(self):
        self.data['daily_hours'] = [0, 0]
        result = run_request(parse_request(self.data))
        for run in result['runs']:
            self.assertEqual(run['hours'], (0, 0))
            self.assertEqual(run['objective'], 0)
            self.assertTrue(all(run['log']['checks'].values()))

    def test_bellman_breaks_ties_by_choosing_fewer_hours_for_first_subject(self):
        self.data['daily_hours'] = [1, 0]
        self.data['scenarios'] = [{'name': 'Одинаковые', 'probability': 1, 'half_score_hours': [1, 1]}]
        problem = parse_request(self.data).problem
        self.assertEqual(solve(problem, 'bellman', 'expected')['hours'], (0, 1))

    def test_tighter_lipschitz_bound_preserves_accuracy(self):
        request = parse_request(self.data)
        self.assertEqual(lipschitz_bound(request.problem), Fraction(55, 6))
        for criterion, before in [('expected', 289), ('worst_case', 325)]:
            run = solve(request.problem, 'broken_lines', criterion, request.tolerance)
            self.assertLess(run['log']['evaluations'], before)
            self.assertLessEqual(run['bounds']['gap'], request.tolerance)

    def test_trial_budget_returns_valid_bounds(self):
        request = parse_request(self.data)
        run = solve(request.problem, 'broken_lines', 'expected', max_evaluations=3)
        self.assertEqual(run['log']['evaluations'], 3)
        self.assertEqual(run['log']['termination'], 'evaluation_limit')
        self.assertFalse(run['bounds']['tolerance_reached'])
        self.assertLess(run['bounds']['lower'], Fraction(8906, 1000))
        self.assertGreater(run['bounds']['upper'], Fraction(8906, 1000))

    def test_probability_changes_only_the_expected_criterion(self):
        changed = copy.deepcopy(self.data)
        changed['scenarios'][0]['probability'], changed['scenarios'][1]['probability'] = 0.25, 0.75
        base = parse_request(self.data).problem
        tuned = parse_request(changed).problem
        self.assertNotEqual(solve(base, 'bellman', 'expected')['hours'], solve(tuned, 'bellman', 'expected')['hours'])
        self.assertEqual(solve(base, 'bellman', 'worst_case')['objective'],
                         solve(tuned, 'bellman', 'worst_case')['objective'])

    def test_week_against_independent_enumeration(self):
        request = read_request(DATA / 'week_example.json')
        source = json.loads((DATA / 'week_example.json').read_text(encoding='utf-8'), parse_float=Fraction)
        choices = [
            [(a, b) for a in range(limit+1) for b in range(limit-a+1) if day <= 4 or a == 0]
            for day, limit in enumerate(source['daily_hours'], 1)
        ]
        calendars = list(itertools.product(*choices))
        self.assertEqual(len(calendars), 4320)
        values = []
        for schedule in calendars:
            totals = tuple(map(sum, zip(*schedule)))
            scores = []
            for scenario in source['scenarios']:
                focus = Fraction(scenario.get('focus_factor', 1))
                score = sum(10 * (focus*h) / (focus*h+k) for h, k in zip(totals, scenario['half_score_hours']))
                scores.append(score)
            scores_expected = sum(s*p['probability'] for s, p in zip(scores, source['scenarios']))
            values.append((scores_expected, min(scores)))
        for index, criterion in enumerate(('expected', 'worst_case')):
            result = solve(request.problem, 'bellman', criterion)
            self.assertEqual(result['objective'], max(v[index] for v in values))
            self.assertIn(tuple(result['schedule']), calendars)


if __name__ == '__main__':
    unittest.main()
