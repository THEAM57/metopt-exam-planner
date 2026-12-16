import json
import unittest
from fractions import Fraction
from itertools import product
from pathlib import Path

from app.src.json_io import parse_request
from app.src.run import run_request


EXAMPLE = Path(__file__).resolve().parents[1] / 'data' / 'three_subject_example.json'


class ThreeSubjectTests(unittest.TestCase):
    def setUp(self):
        self.source = json.loads(EXAMPLE.read_text(encoding='utf-8'), parse_float=Fraction)

    def test_calendar_matches_independent_enumeration(self):
        choices = []
        for day, limit in enumerate(self.source['daily_hours'], 1):
            hours = [range(limit + 1) if day <= subject['deadline_day'] else (0,)
                     for subject in self.source['subjects']]
            choices.append([row for row in product(*hours) if sum(row) <= limit])
        best_expected = best_worst = 0
        scores_by_total = {}
        for calendar in product(*choices):
            total = tuple(map(sum, zip(*calendar)))
            if total not in scores_by_total:
                scores = []
                for scenario in self.source['scenarios']:
                    focus = scenario.get('focus_factor', 1)
                    scores.append(sum(
                        Fraction(subject['max_score']) * (focus * h) / (focus * h + k)
                        for subject, h, k in zip(self.source['subjects'], total, scenario['half_score_hours'])
                    ))
                scores_by_total[total] = (
                    sum(s['probability'] * value for s, value in zip(self.source['scenarios'], scores)),
                    min(scores),
                )
            expected, worst = scores_by_total[total]
            best_expected, best_worst = max(best_expected, expected), max(best_worst, worst)

        result = run_request(parse_request(self.source))
        for exact, continuous, optimum in ((result['runs'][0], result['runs'][1], best_expected),
                                            (result['runs'][2], result['runs'][3], best_worst)):
            self.assertEqual(exact['objective'], optimum)
            for row, allowed in zip(exact['schedule'], choices):
                self.assertIn(tuple(row), allowed)
            self.assertTrue(all(exact['log']['checks'].values()))
            self.assertTrue(all(continuous['log']['checks'].values()))
            self.assertTrue(continuous['bounds']['tolerance_reached'])

    def test_tangent_bounds_cover_known_maximum(self):
        self.source['daily_hours'] = [2, 0, 1]
        for day, subject in enumerate(self.source['subjects'], 1):
            subject['deadline_day'] = day
        self.source['scenarios'] = [{'name': 'Одинаковые', 'probability': 1, 'half_score_hours': [1, 1, 1]}]
        self.source['method'] = 'broken_lines'
        request = parse_request(self.source)
        for budget in (1, None):
            for run in run_request(request, max_evaluations=budget)['runs']:
                bounds = run['bounds']
                self.assertLessEqual(bounds['lower'], 15)
                self.assertGreaterEqual(bounds['upper'], 15)
                self.assertEqual(bounds['tolerance_reached'], budget is None)

    def test_first_two_subjects_can_have_no_time_before_their_deadlines(self):
        self.source['daily_hours'] = [0, 0, 0, 0, 0, 0, 1]
        for run in run_request(parse_request(self.source))['runs']:
            self.assertEqual(run['hours'], (0, 0, 1))
            self.assertTrue(all(run['log']['checks'].values()))

    def test_third_subject_requires_its_own_scenario_parameter(self):
        self.source['scenarios'][0]['half_score_hours'].pop()
        with self.assertRaisesRegex(ValueError, 'half_score_hours'):
            parse_request(self.source)

    def test_third_subject_must_have_a_distinct_deadline(self):
        self.source['subjects'][-2]['deadline_day'] = self.source['subjects'][-1]['deadline_day']
        with self.assertRaisesRegex(ValueError, 'срок'):
            parse_request(self.source)
