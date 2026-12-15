FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY services/worker/pyproject.toml .
COPY services/worker/app ./app
RUN pip install --no-cache-dir .
USER 10001:10001
EXPOSE 8001
CMD ["python", "-m", "app.consumer.job_consumer"]
