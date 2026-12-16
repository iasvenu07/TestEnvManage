FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
COPY requirements.txt .
RUN --mount=type=secret,id=ca_bundle if [ -f /run/secrets/ca_bundle ]; then export PIP_CERT=/run/secrets/ca_bundle; fi; \
    python -m pip install --no-cache-dir -r requirements.txt && useradd --system --uid 10001 pulse
COPY alembic.ini rules.yml ./
COPY app app
COPY migrations migrations
COPY scripts scripts
RUN chmod -R a+rX /srv
USER pulse
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--no-access-log"]
