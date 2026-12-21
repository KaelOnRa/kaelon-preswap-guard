FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md LICENSE kaelon_guard.py ./
RUN pip install --no-cache-dir .
ENTRYPOINT ["python3", "/app/kaelon_guard.py", "--mcp-stdio"]
