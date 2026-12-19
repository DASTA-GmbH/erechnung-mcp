FROM python:3.13-slim AS build
WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates
COPY scripts/install-kosit.sh .
RUN sh install-kosit.sh /opt/kosit
COPY docs/dasta.svg docs/dasta.svg
COPY README.de.md ./
COPY pyproject.toml README.md LICENSE NOTICE ./
COPY src ./src
RUN pip install --no-cache-dir --prefix=/install .

FROM python:3.13-slim
LABEL io.modelcontextprotocol.server.name="io.github.DASTA-GmbH/erechnung-mcp" org.opencontainers.image.source="https://github.com/DASTA-GmbH/erechnung-mcp" org.opencontainers.image.version="0.1.0" org.opencontainers.image.licenses="Apache-2.0"
RUN apt-get update && apt-get install -y --no-install-recommends default-jre-headless \
    && rm -rf /var/lib/apt/lists/* && mkdir /inbox
COPY --from=build /install/ /usr/local/
COPY --from=build /opt/kosit /opt/kosit
ENV ERECHNUNG_INBOX=/inbox KOSIT_HOME=/opt/kosit PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001:10001
ENTRYPOINT ["erechnung-mcp"]
