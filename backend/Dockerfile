FROM python:3.12-slim AS build
WORKDIR /build
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY pyproject.toml .
COPY app app
RUN pip install --no-cache-dir .

FROM python:3.12-slim
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libcairo2 fonts-dejavu-core && rm -rf /var/lib/apt/lists/*
RUN groupadd -r tirokors && useradd -r -g tirokors tirokors
COPY --from=build /opt/venv /opt/venv
COPY --chown=tirokors:tirokors app app
COPY --chown=tirokors:tirokors alembic.ini .
COPY --chown=tirokors:tirokors migrations migrations
USER tirokors
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
