# docker/execute.Dockerfile
FROM python:3.12-slim
RUN pip install poetry
COPY pyproject.toml poetry.lock /opt/app/
WORKDIR /opt/app
RUN poetry install --no-root
COPY src /opt/app/src
COPY gm /opt/app/gm
ENTRYPOINT ["poetry", "run", "gm", "arb", "--forever"]