import json
import subprocess
import sys
import unittest
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory

from app.src.json_io import parse_request, read_request
from app.src.solvers import maximize_lipschitz, solve


ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / 'app' / 'data' / 'two_day_example.json'


class OptimizerTests(unittest.TestCase):
    def setUp(self):
        self.problem = read_request(EXAMPLE).problem

    def test_bellman_matches_manual_example(self):
        cases = (
            ('expected', [(2, 0), (0, 1)], Fraction(209, 24)),
            ('worst_case', [(1, 1), (0, 1)], Fraction(15, 2)),
        )
        for criterion, schedule, value in cases:
            with self.subTest(criterion=criterion):
                result = solve(self.problem, 'bellman', criterion)
                self.assertEqual(result['schedule'], schedule)
                self.assertEqual(result['objective'], value)
                self.assertTrue(all(result['log']['checks'].values()))

    def test_schedule_checker_reports_violations(self):
        self.assertFalse(self.problem.check_schedule([(2, 1), (0, 1)])['day_limits'])
        self.assertFalse(self.problem.check_schedule([(2, 0), (1, 0)])['deadlines'])
        checks = self.problem.check_schedule([(Fraction(1, 2), 1), (0, 1)])
        self.assertFalse(checks['integer_nonnegative_hours'])

    def test_continuous_bounds_at_known_maximum(self):
        data = json.loads(EXAMPLE.read_text(encoding='utf-8'))
        data['scenarios'] = [{'name': 'Одинаковая сложность', 'probability': 1, 'half_score_hours': [1, 1]}]
        problem = parse_request(data).problem
        result = solve(problem, 'broken_lines', 'expected')
        bounds = result['bounds']
        self.assertLessEqual(bounds['lower'], 12)
        self.assertGreaterEqual(bounds['upper'], 12)
        self.assertLessEqual(bounds['gap'], Fraction(1, 100))
        self.assertAlmostEqual(float(result['hours'][0]), 1.5, places=2)

    def test_method_of_broken_lines_handles_a_kink(self):
        peak = Fraction(3, 7)
        tolerance = Fraction(1, 1000)
        best, lower, upper, _, termination = maximize_lipschitz(
            lambda x: -abs(x - peak), Fraction(1), Fraction(1), tolerance,
        )
        self.assertLessEqual(lower, 0)
        self.assertGreaterEqual(upper, 0)
        self.assertLessEqual(upper - lower, tolerance)
        self.assertAlmostEqual(float(best), float(peak))
        self.assertEqual(termination, 'tolerance')

    def test_zero_early_hours(self):
        data = json.loads(EXAMPLE.read_text(encoding='utf-8'))
        data['daily_hours'] = [0, 1]
        problem = parse_request(data).problem
        integer = solve(problem, 'bellman', 'worst_case')
        continuous = solve(problem, 'broken_lines', 'worst_case')
        self.assertEqual(integer['schedule'], [(0, 0), (0, 1)])
        self.assertEqual(continuous['objective'], integer['objective'])
        self.assertEqual(continuous['bounds']['gap'], 0)
        self.assertEqual(continuous['log']['evaluations'], 1)

    def test_validation_reports_the_field(self):
        cases = (
            ('daily_hours', [True, 1], r'daily_hours\[0\]'),
            ('scenarios', [], 'scenarios'),
            ('scenarios', [{'name': 'Сценарий', 'probability': 0.9, 'half_score_hours': [1, 3]}], 'сумма вероятностей'),
            ('tolerance', 0, 'tolerance'),
        )
        for field, value, message in cases:
            with self.subTest(field=field, value=value):
                data = json.loads(EXAMPLE.read_text(encoding='utf-8'))
                data[field] = value
                with self.assertRaisesRegex(ValueError, message):
                    parse_request(data)

    def test_cli_writes_both_modes_and_preserves_output_on_invalid_input(self):
        with TemporaryDirectory() as directory:
            output = Path(directory) / 'result.json'
            command = [sys.executable, '-B', '-m', 'app']
            completed = subprocess.run(
                [*command, str(EXAMPLE), '-o', str(output)], cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            saved = output.read_text(encoding='utf-8')
            runs = json.loads(saved)['runs']
            self.assertEqual(len(runs), 4)
            for integer, continuous in (runs[:2], runs[2:]):
                self.assertEqual(integer['criterion'], continuous['criterion'])
                self.assertGreaterEqual(continuous['bounds']['upper'], integer['objective'])
                self.assertTrue(continuous['bounds']['tolerance_reached'])
                self.assertTrue(all(continuous['log']['checks'].values()))

            invalid = Path(directory) / 'invalid.json'
            invalid.write_text('{"daily_hours": [2,}', encoding='utf-8')
            failed = subprocess.run(
                [*command, str(invalid), '-o', str(output)], cwd=ROOT, capture_output=True, text=True,
            )
            self.assertEqual(failed.returncode, 2)
            self.assertIn('Некорректный JSON', failed.stderr)
            self.assertEqual(output.read_text(encoding='utf-8'), saved)


if __name__ == '__main__':
    unittest.main()
