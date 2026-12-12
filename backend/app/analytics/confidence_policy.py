"""Versioned engineering heuristics for evidence strength."""
from pydantic import ConfigDict, model_validator

from app.schemas.common import ConfidenceLevel as Level
from app.schemas.common import DomainModel, Percentage, Positive, Text


class Policy(DomainModel):
    model_config = ConfigDict(frozen=True)
    version: Text = "9.1"
    sample: tuple[Positive, Positive] = (15, 50)
    coverage: tuple[Percentage, Percentage] = (50, 80)
    salary: tuple[Percentage, Percentage] = (20, 50)
    finding: tuple[Positive, Positive] = (5, 15)
    extensive_truncation: Percentage = 50

    @model_validator(mode="after")
    def ordered(self):
        for medium, high in (self.sample, self.coverage, self.salary, self.finding):
            if not 0 < medium < high:
                raise ValueError("Expected positive, increasing thresholds")
        if not self.extensive_truncation:
            raise ValueError("Truncation threshold must be positive")
        return self


DEFAULT = Policy()
LEVELS = (Level.LOW, Level.MEDIUM, Level.HIGH)


def grade(count, thresholds):
    medium, high = thresholds
    return Level.HIGH if count >= high else Level.MEDIUM if count >= medium else Level.LOW


def weaker(*levels):
    return min(levels, key=LEVELS.index)
