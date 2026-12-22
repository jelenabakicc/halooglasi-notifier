FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml main.py ./
COPY halooglasi_notifier ./halooglasi_notifier
COPY migrations ./migrations
RUN pip install --no-cache-dir .

RUN useradd --no-create-home notifier
USER notifier

CMD ["sh", "-c", "alembic upgrade head && exec python -u main.py"]
