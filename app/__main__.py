import argparse
from pathlib import Path
import sys

from .src.json_io import read_request, render_result, write_result
from .src.solvers import solve


def main(argv=None):
    parser = argparse.ArgumentParser(description='Распределение часов подготовки к двум экзаменам.')
    parser.add_argument('input', type=Path, help='входной файл JSON')
    parser.add_argument('-o', '--output', type=Path, help='файл результата JSON, по умолчанию вывод в терминал')
    args = parser.parse_args(argv)

    try:
        if args.output is not None and args.input.resolve() == args.output.resolve():
            raise ValueError('Входной файл и файл результата должны различаться.')
        request = read_request(args.input)
        problem = request.problem
        result = {
            'subjects': [subject.name for subject in problem.subjects],
            'daily_hours': problem.daily_hours,
            'runs': [],
        }
        for criterion in request.criteria:
            runs = {
                method: solve(problem, method, criterion, request.tolerance)
                for method in request.methods
            }
            if 'bellman' in runs and 'broken_lines' in runs:
                bellman_value = runs['bellman']['objective']
                continuous = runs['broken_lines']
                gap_upper = continuous['bounds']['upper'] - bellman_value
                if gap_upper < 0:
                    raise ArithmeticError('Верхняя граница метода ломаных ниже результата Беллмана.')
                continuous['bounds']['gain_over_bellman_at_most'] = gap_upper
                continuous['log']['checks']['covers_bellman'] = True
            result['runs'].extend(runs.values())
        content = render_result(result)
        if args.output is None:
            sys.stdout.write(content)
        else:
            write_result(args.output, content)
    except (OSError, ValueError, ArithmeticError) as error:
        print(f'Ошибка: {error}', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
