from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.config import RULES


class Rule(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category: str = Field(min_length=1, max_length=80)
    terms: list[Annotated[str, Field(min_length=1, max_length=200)]] = Field(min_length=1)


def load_rules(path: Path = RULES) -> list[Rule]:
    return TypeAdapter(list[Rule]).validate_python(yaml.safe_load(path.read_text(encoding="utf8")))


def classify(rules: list[Rule], message: str, exception_type: str) -> str:
    fields = message.casefold(), exception_type.casefold()
    for rule in rules:
        if any(term.casefold() in field for term in rule.terms for field in fields):
            return rule.category
    return "Unknown"
