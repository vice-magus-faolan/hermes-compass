# Optional native test environment only. No project files or user configuration.
# Get both build arguments from `bash verify.sh --build-args`, which reads hermes-pins.txt.
# The build fails without them or if the tag does not resolve to exactly that commit.
FROM python:3.14-slim
ARG HERMES_TAG
ARG HERMES_COMMIT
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
