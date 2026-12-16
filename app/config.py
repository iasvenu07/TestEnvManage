import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "rules.yml"


def database_url() -> str:
    load_dotenv(ROOT / ".env")
    return os.getenv("DATABASE_URL", "sqlite:///dashboard.db")
