import argparse
from pathlib import Path
import sys

from .src.json_io import read_request, render_result, write_result
from .src.run import run_request


def main(argv=None):
    parser = argparse.ArgumentParser(description='Распределение часов подготовки к двум или трём экзаменам.')
    parser.add_argument('input', type=Path, help='входной файл JSON')
    parser.add_argument('-o', '--output', type=Path, help='файл результата JSON, по умолчанию вывод в терминал')
    args = parser.parse_args(argv)

    try:
        if args.output is not None and args.input.resolve() == args.output.resolve():
            raise ValueError('Входной файл и файл результата должны различаться.')
        request = read_request(args.input)
        content = render_result(run_request(request))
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
