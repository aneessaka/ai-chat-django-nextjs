FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Migrations run at boot so a fresh deploy needs no manual release step.
CMD ["sh", "-c", "python manage.py migrate --noinput && python -m uvicorn config.asgi:application --host 0.0.0.0 --port ${PORT:-8000}"]
