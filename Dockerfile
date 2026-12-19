# Optional native test environment only. No project files or user configuration.
# Defaults build the 0.23.6 baseline. For another tested release pass both build arguments;
# the build fails unless the tag resolves to exactly that upstream commit.
FROM python:3.14-slim
ARG HERMES_TAG=v0.23.6
ARG HERMES_COMMIT=a6d60eda2aa6d0bf59189a79647ca8e35600a141
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates build-essential
WORKDIR /opt/hermes
ENV HERMES_RUNTIME_DIR=/opt/hermes/tools
RUN git clone --branch "$HERMES_TAG" --depth=1 https://github.com/NousResearch/hermes-agent.git . \
 && test "$(git rev-parse HEAD)" = "$HERMES_COMMIT" \
 && python -m pm.build_env --source /opt/hermes --cache /opt/cache --export-requirements /opt/locked.txt \
 && python -m pm.build_env --source /opt/hermes --cache /opt/cache --requirements /opt/locked.txt \
      --lock /opt/hermes/uv.lock --out /opt/runtime \
 && ln -s /opt/runtime .venv && chown -R 65532:65532 /opt/hermes
ENV PYTHONPATH=/opt/hermes PATH="/opt/runtime/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 \
    HOME=/scratch TMPDIR=/scratch XDG_CACHE_HOME=/scratch/cache HERMES_HOME=/scratch/hermes
USER 65532:65532
WORKDIR /source
