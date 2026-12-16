import os

from app.config import database_url
from app.db import database
from app.web import create_app

app = create_app(
    database(database_url()),
    os.environ["DASHBOARD_PASSWORD"],
    secure=os.getenv("COOKIE_SECURE", "true").lower() != "false",
)
