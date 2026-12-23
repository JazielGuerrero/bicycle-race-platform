FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml .
COPY src src
COPY db db
RUN pip install --no-cache-dir .
CMD ["uvicorn", "bicycle_backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
