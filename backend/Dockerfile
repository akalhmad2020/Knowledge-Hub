FROM python:3.12-slim

WORKDIR /app

COPY backend/pyproject.toml .

# CPU-only PyTorch
RUN pip install --no-cache-dir \
    --index-url https://download.pytorch.org/whl/cpu \
    torch==2.8.0

# Application dependencies
RUN pip install --no-cache-dir .

COPY backend/app ./app
COPY backend/alembic.ini .
COPY backend/migrations ./migrations

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]