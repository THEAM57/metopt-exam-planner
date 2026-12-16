from fractions import Fraction
from itertools import accumulate
from pathlib import Path

import matplotlib

matplotlib.use('Agg')

import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

from app.src.json_io import read_request
from app.src.run import run_request
from app.src.solvers import lipschitz_bound, maximize_lipschitz


ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / 'docs' / 'figures'
COLORS = ('#235a48', '#aa4b32')
TITLES = ('Математическое ожидание', 'Гарантированный результат')
CRITERIA = ('expected', 'worst_case')


def style(ax):
    ax.spines[['top', 'right']].set_visible(False)
    ax.spines[['bottom', 'left']].set_color('#9daea7')
    ax.tick_params(length=0, pad=5, colors='#31453d')
    ax.grid(axis='y', alpha=.26)
    ax.set_axisbelow(True)


def draw_week(request, result):
    fig, axes = plt.subplots(2, 1, figsize=(9, 5.2), sharex=True, layout='constrained')
    days = range(1, len(request.problem.daily_hours) + 1)
    calendars = [run['schedule'] for run in result['runs'] if run['method'] == 'bellman']
    for title, ax, schedule in zip(TITLES, axes, calendars):
        first, second = zip(*schedule)
        palette = dict(width=.64)
        ax.bar(days, first, color=COLORS[0], label=result['subjects'][0], **palette)
        ax.bar(days, second, bottom=first, color=COLORS[1], label=result['subjects'][1], **palette)
        ax.set(title=title, ylabel='Часы', ylim=(0, 3.55), xticks=days)
        ax.set_yticks(range(4))
        style(ax)
    axes[0].legend(loc='upper right', frameon=False, ncol=2, fontsize=9)
    axes[-1].set_xlabel('День подготовки')
    fig.suptitle('Календари подготовки на неделю', size=16, weight='bold')
    fig.savefig(FIGURES / 'week_daily_hours.png')
    plt.close(fig)


def draw_states(request, result):
    fig, ax = plt.subplots(figsize=(8, 4), layout='constrained')
    style(ax)
    capacities = request.problem.daily_hours
    early = request.problem.subjects[0].deadline_day
    reachable = tuple(accumulate((0, *capacities[:early], *(0 for _ in capacities[early:]))))
    for day, limit in enumerate(reachable):
        ax.scatter([day] * (limit + 1), range(limit + 1), s=18, color='#9aaea3', zorder=2)
        if day:
            for h in range(reachable[day-1] + 1):
                for q in range(limit - reachable[day-1] + 1):
                    ax.plot([day - 1, day], [h, h + q], color='#bdcac2', lw=.7, zorder=1)
    calendars = [run['schedule'] for run in result['runs'] if run['method'] == 'bellman']
    for i, (schedule, title, color) in enumerate(zip(calendars, TITLES, COLORS)):
        path = tuple(accumulate((0, *(pair[0] for pair in schedule))))
        ax.plot(range(len(path)), path, marker='o', ls='--' if i else '-', color=color, label=title, zorder=3+i)
    ax.set(title='Достижимые состояния Беллмана', xlabel='День', ylabel='Накопленные часы на предмет 1')
    ax.set_xticks(range(len(reachable)))
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.legend(loc='upper left', frameon=False, fontsize=9)
    fig.savefig(FIGURES / 'bellman_states.png')
    plt.close(fig)


def draw_search(request):
    fig, (shape, convergence) = plt.subplots(1, 2, figsize=(10.5, 4), layout='constrained')
    problem = request.problem
    end = Fraction(problem.early_hours)
    slope = lipschitz_bound(problem)
    grid = [end * i / 600 for i in range(601)]
    for criterion, title, color in zip(CRITERIA, TITLES, COLORS):
        points = {}
        history = []

        def trial(x):
            value = problem.scores(x, problem.total_hours - x).value(criterion)
            points[x] = value
            return value

        def step(n, lower, upper):
            history.append((n, float(upper - lower)))

        best, value, _, _, _ = maximize_lipschitz(trial, end, slope, request.tolerance, on_step=step)
        n, gap = zip(*history)
        convergence.semilogy(n, gap, color=color, label=title)
        if criterion == 'worst_case':
            shape.plot(grid, [problem.scores(x, problem.total_hours-x).worst_case for x in grid],
                       color='#235a48', label='Гарантированный критерий')
            early_points = sorted(list(points.items())[:8])
            knots = list(early_points)
            for (a, fa), (b, fb) in zip(early_points, early_points[1:]):
                vertex = (a+b)/2 + (fb-fa)/(2*slope)
                knots.append((vertex, fa + slope*(vertex-a)))
            xs, ys = zip(*sorted(knots))
            shape.plot(xs, ys, color='#aa4b32', label='Верхняя ломаная после 8 проб')
            shape.scatter(best, value, color='#235a48', marker='D', s=28, label='Лучшая найденная точка')
    convergence.axhline(float(request.tolerance), color='#596861', ls='--', lw=1, label='Точность 0,01')
    shape.set(title='Верхняя ломаная', xlabel='Часы на предмет 1', ylabel='Баллы')
    convergence.set(title='Сходимость метода', xlabel='Число вычислений критерия', ylabel='Разрыв оценок, баллы')
    for ax in (shape, convergence):
        style(ax)
        ax.legend(frameon=False, fontsize=8)
    fig.savefig(FIGURES / 'broken_lines_search.png')
    plt.close(fig)


if __name__ == '__main__':
    plt.rcParams.update({'figure.dpi': 165, 'font.family': 'DejaVu Sans'})
    week = read_request(ROOT / 'app/data/week_example.json')
    result = run_request(week)
    draw_week(week, result)
    draw_states(week, result)
    draw_search(read_request(ROOT / 'app/data/two_day_example.json'))
