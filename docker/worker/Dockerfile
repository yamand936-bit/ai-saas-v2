FROM python:3.11-slim

WORKDIR /code

ENV PYTHONPATH=/code

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["celery", "-A", "app.worker.celery_app", "worker", "--loglevel=info"]
