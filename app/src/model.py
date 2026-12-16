from dataclasses import dataclass
from fractions import Fraction


@dataclass(frozen=True)
class Subject:
    name: str
    deadline_day: int
    max_score: Fraction


@dataclass(frozen=True)
class Scenario:
    name: str
    probability: Fraction
    half_score_hours: tuple[Fraction, ...]
    focus_factor: Fraction = Fraction(1)

    @property
    def effective_half_score_hours(self):
        return tuple(hours / self.focus_factor for hours in self.half_score_hours)


@dataclass(frozen=True)
class Scores:
    by_scenario: dict[str, Fraction]
    expected: Fraction
    worst_case: Fraction

    def value(self, criterion):
        return getattr(self, criterion)


@dataclass(frozen=True)
class Problem:
    daily_hours: tuple[int, ...]
    subjects: tuple[Subject, ...]
    scenarios: tuple[Scenario, ...]

    @property
    def total_hours(self):
        return sum(self.daily_hours)

    @property
    def early_hours(self):
        return sum(self.daily_hours[:self.subjects[0].deadline_day])

    def scores(self, *allocation):
        weights = tuple(subject.max_score for subject in self.subjects)
        by_scenario = {}
        expected = Fraction(0)
        for scenario in self.scenarios:
            score = sum(
                weight * hours / (hours + half_score)
                for weight, hours, half_score in zip(weights, allocation, scenario.effective_half_score_hours)
            )
            by_scenario[scenario.name] = score
            expected += scenario.probability * score
        return Scores(by_scenario, expected, min(by_scenario.values()))

    def check_schedule(self, schedule):
        same_length = len(schedule) == len(self.daily_hours)
        return {
            'day_limits': same_length and all(
                sum(hours) <= limit for hours, limit in zip(schedule, self.daily_hours)
            ),
            'deadlines': all(
                hours == 0 or day <= subject.deadline_day
                for day, allocation in enumerate(schedule, 1)
                for hours, subject in zip(allocation, self.subjects)
            ),
            'integer_nonnegative_hours': all(
                len(allocation) == len(self.subjects)
                and all(type(hours) is int and hours >= 0 for hours in allocation)
                for allocation in schedule
            ),
        }
