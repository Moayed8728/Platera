FROM python:3.12-slim
WORKDIR /app
ENV UV_NO_DEV=1 UV_PYTHON_DOWNLOADS=never PYTHONDONTWRITEBYTECODE=1 PATH="/app/.venv/bin:$PATH"
RUN pip install --no-cache-dir uv==0.12.10
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project
COPY app/ app/
USER 10001:10001
EXPOSE 8000
CMD ["uvicorn", "app.main:create_app", "--factory", "--host", "0.0.0.0"]
