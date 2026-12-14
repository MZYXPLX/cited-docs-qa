# The API. Built from the repository root, since it takes a few files from evals/:
#   docker build -f backend/Dockerfile .
# Dockerfile.dockerignore, beside this file, lists all that is sent to the build.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /bin/uv

# Laid out as the repository is, which is how the code finds evals/.
WORKDIR /srv/cited/backend
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=0

# Dependencies first, so this layer is reused when only the code changes.
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY backend/alembic.ini ./
COPY backend/migrations ./migrations
COPY backend/app ./app
# Then the application itself, which adds the `cited` command.
RUN uv sync --locked --no-dev

# What the screens read: the example questions, what they are about, and the eval reports. The
# sample documents themselves are not copied: they are other people's (evals/corpus/SOURCES.md).
COPY evals/questions.yaml ../evals/questions.yaml
COPY evals/corpus/sources.toml ../evals/corpus/sources.toml
COPY evals/reports ../evals/reports

# Not root, and the files stay root's, so the application cannot change them.
RUN useradd --system --uid 10001 app
USER app
ENV PATH="/srv/cited/backend/.venv/bin:$PATH" PYTHONUNBUFFERED=1

EXPOSE 8000
# The tables are brought up to date before any request is taken: Render's free plan has no
# separate pre-deploy step. PORT is the host's to choose.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
