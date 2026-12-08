# SPDX-License-Identifier: AGPL-3.0-only
# SPDX-FileCopyrightText: 2026 Fred de Borst and contributors
# See NOTICE.md for additional terms.
# Build from the python/ folder:  docker build -f deploy/docker/Dockerfile -t energy-adapters .
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir ".[discovery]" && useradd --system --no-create-home energy \
    && mkdir /data && chown energy /data
USER energy

# Config is mounted at /config/adapter.yaml; settings from the page go to /data.
EXPOSE 8080
ENTRYPOINT ["energy-adapter", "--config", "/config/adapter.yaml"]
