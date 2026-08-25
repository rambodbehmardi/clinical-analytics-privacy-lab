FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /workspace

COPY pyproject.toml README.md LICENSE ./
COPY src ./src
COPY dbt ./dbt
COPY optional_stack ./optional_stack

RUN python -m pip install --upgrade pip \
    && python -m pip install -e '.[orchestration]'

EXPOSE 3000
